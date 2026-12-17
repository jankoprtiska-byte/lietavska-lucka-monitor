# eSMAO baseline 2026-12-17

The file `esmao_noticeboard_baseline_2026-12-17.json.gz.b64` stores a gzip-compressed, Base64-encoded JSON snapshot of the 197 noticeboard entries returned by the complete eSMAO discovery run on 2026-12-17.

## Decode in Python

```python
import base64
import gzip
import json
from pathlib import Path

encoded = Path("data/esmao_noticeboard_baseline_2026-12-17.json.gz.b64").read_text(encoding="ascii")
baseline = json.loads(gzip.decompress(base64.b64decode(encoded)).decode("utf-8"))
assert baseline["status"] == "complete"
assert baseline["item_count"] == 197
```

Each row in `items` is an array in this order: `url`, `title`, `published_date`, `updated_date`.

The baseline is for deduplication only. It intentionally excludes attachment URLs and document text; newly discovered noticeboard entries should have their attachments fetched and processed separately. Current eSMAO news items are covered by `esmao_news_archive_inventory_2026.json`.
