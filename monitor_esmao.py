"""Denný prírastkový monitor eSMAO: hlási len položky, ktoré ešte nepozná."""
import base64
import gzip
import json
import re
import zlib
from datetime import datetime, timezone
from pathlib import Path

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
    """Načíta obyčajný JSON alebo gzip komprimovaný JSON uložený ako Base64."""
    try:
        raw = path.read_bytes()
        if path.name.endswith(".gz.b64"):
            raw = gzip.decompress(base64.b64decode(raw, validate=True))
        data = json.loads(raw.decode("utf-8"))
    except (OSError, ValueError, UnicodeDecodeError, EOFError, zlib.error) as exc:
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
    if not known:
        for _, data in baselines:
            known.update(key(i["url"]) for i in data["items"])

    from municipality_crawl import LISTINGS, crawl_listing, crawl_detail
    from playwright.sync_api import sync_playwright

    now = datetime.now(timezone.utc).isoformat()
    new_items, errors, counts = [], [], {}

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
                if key(item["url"]) in known:
                    continue
                d = crawl_detail(browser, item)
                if not d["success"]:
                    errors.append({"section": name, "url": item["url"], "error": "; ".join(d["errors"]) or "Prázdny detail"})
                    continue
                new_items.append({k: d[k] for k in ("section", "url", "title", "published_date", "updated_date", "attachments")})
        browser.close()

    complete = not errors
    save(OUT / "latest.json", {
        "checked_at_utc": now,
        "complete": complete,
        "listed_counts": counts,
        "new_count": len(new_items),
        "new_items": new_items,
        "errors": errors,
    })

    # Pri neúplnom behu sa register známych položiek neposúva.
    if complete:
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
