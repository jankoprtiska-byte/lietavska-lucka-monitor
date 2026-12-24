"""Denný prírastkový monitor eSMAO: hlási len položky, ktoré ešte nepozná."""
# Baselines are canonical readable JSON; validate them before any network request.
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from change_diff import analysis_record

DATA = Path("data")
OUT = DATA / "monitor"
BASELINES = [
    # Canonical, human-readable snapshot. The former gzip+Base64 duplicate
    # used a different row shape and failed the URL validator.
    DATA / "esmao_noticeboard_baseline_2026-12-17.json",
    DATA / "esmao_news_archive_inventory_2026.json",
]
SECTIONS = ("aktuality", "uradna_tabula")


def key(url):
    """Stabilný identifikátor podľa čísla záznamu, nezávislý od zmeny názvu v URL."""
    m = re.search(r"/(news|notice)/(\d+)", url)
    return f"{m.group(1)}:{m.group(2)}" if m else url


def load(path, default=None):
    if not path.exists():
        if default is None:
            raise SystemExit(f"Chýba povinný súbor: {path}")
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def load_baseline(path):
    """Načíta kanonický čitateľný JSON baseline."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        raise SystemExit(f"Nepodarilo sa načítať baseline {path}: {exc}") from exc

    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise SystemExit(f"Baseline {path} nemá očakávanú štruktúru objektu s poľom 'items'.")
    invalid = [
        item for item in data["items"]
        if not isinstance(item, dict) or not isinstance(item.get("url"), str) or not item["url"].strip()
    ]
    if invalid:
        raise SystemExit(f"Baseline {path} obsahuje {len(invalid)} položiek bez platnej URL.")
    return data


def load_baselines():
    """Načíta a overí všetky východiskové inventáre bez zmeny stavových súborov."""
    loaded = []
    for path in BASELINES:
        if not path.exists():
            raise SystemExit(f"Chýba povinný baseline súbor: {path}")
        loaded.append((path, load_baseline(path)))
    return loaded


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Denný prírastkový monitor eSMAO.")
    parser.add_argument(
        "--check-baselines",
        action="store_true",
        help="Overí všetky baseline súbory a vypíše počty položiek bez spustenia monitoringu.",
    )
    args = parser.parse_args()

    baselines = load_baselines()
    if args.check_baselines:
        print(json.dumps({
            "baselines": [
                {"path": str(path), "items": len(data["items"])}
                for path, data in baselines
            ],
            "valid": True,
        }, ensure_ascii=False, indent=2))
        return

    OUT.mkdir(parents=True, exist_ok=True)
    known = set(load(OUT / "known.json", default=[]))
    baseline_mode = not bool(known)
    if not known:
        for _, data in baselines:
            known.update(key(i["url"]) for i in data["items"])

    from municipality_crawl import LISTINGS, crawl_listing, crawl_detail
    from playwright.sync_api import sync_playwright

    now = datetime.now(timezone.utc).isoformat()
    new_items, changed_items, errors, counts = [], [], [], {}
    snapshot_path = OUT / "item_snapshots.json"
    snapshots = load(snapshot_path, default={})

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        for listing in (x for x in LISTINGS if x["name"] in SECTIONS):
            name = listing["name"]
            found, _, page_errors = crawl_listing(browser, listing)
            counts[name] = len(found)
            errors += [{"section": name, **e} for e in page_errors]
            if not found:
                errors.append({"section": name, "error": "Zoznam je prázdny (možné blokovanie alebo zmena stránky)."})
            for item in found:
                item_key = key(item["url"])
                d = crawl_detail(browser, item)
                if not d["success"]:
                    errors.append({"section": name, "url": item["url"], "error": "; ".join(d["errors"]) or "Prázdny detail"})
                    continue
                current_text = d.get("body_text") or ""
                previous = snapshots.get(item_key, {})
                if item_key in known:
                    old_text = previous.get("text", "")
                    if old_text and old_text != current_text:
                        changed_items.append(analysis_record(
                            source="esmao", item_id=item_key, title=d.get("title") or item.get("list_title"),
                            url=d.get("url"), category=name, before=old_text,
                            after=current_text, changed_at=now
                        ))
                else:
                    new_items.append({k: d[k] for k in ("section", "url", "title", "published_date", "updated_date", "attachments")})
                snapshots[item_key] = {
                    "title": d.get("title"), "text": current_text,
                    "published_date": d.get("published_date"),
                    "updated_date": d.get("updated_date"), "checked_at_utc": now
                }
        browser.close()

    complete = not errors
    save(OUT / "latest.json", {
        "checked_at_utc": now,
        "complete": complete,
        "listed_counts": counts,
        "new_count": len(new_items),
        "changed_count": len(changed_items),
        "changed_items": changed_items,
        "new_items": new_items,
        "errors": errors,
    })

    # Fronta obsahuje len nové alebo obsahovo zmenené položky; samotnú interpretáciu vykoná ChatGPT.
    if complete and not baseline_mode:
        queue = []
        for item in new_items:
            queue.append(analysis_record(
                source="esmao", item_id=key(item["url"]), title=item.get("title"),
                url=item.get("url"), category=item.get("section"),
                before="", after=snapshots.get(key(item["url"]), {}).get("text", ""),
                changed_at=now
            ))
        queue.extend(changed_items)
        if queue:
            pending_path = Path("state/change_analysis_pending.json")
            pending_path.parent.mkdir(parents=True, exist_ok=True)
            pending = load(pending_path, {"schema_version":"1.0","records":[]})
            pending["records"] = (pending.get("records", []) + queue)[-200:]
            pending["generated_at"] = now
            save(pending_path, pending)

    # Pri neúplnom behu sa register známych položiek neposúva.
    if complete:
        save(snapshot_path, snapshots)
        known.update(key(i["url"]) for i in new_items)
        save(OUT / "known.json", sorted(known))
        history = load(OUT / "history.json", default=[])
        history += [{"found_at_utc": now, **i} for i in new_items]
        save(OUT / "history.json", history)

    print(json.dumps({"complete": complete, "counts": counts, "new": len(new_items), "errors": errors}, ensure_ascii=False, indent=2))
    if not complete:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
