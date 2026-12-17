"""Denný prírastkový monitor eSMAO: hlási len položky, ktoré ešte nepozná."""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

from municipality_crawl import LISTINGS, crawl_listing, crawl_detail

DATA = Path("data")
OUT = DATA / "monitor"
BASELINES = [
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


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    known = set(load(OUT / "known.json", default=[]))
    if not known:
        for path in BASELINES:
            known.update(key(i["url"]) for i in load(path)["items"])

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
