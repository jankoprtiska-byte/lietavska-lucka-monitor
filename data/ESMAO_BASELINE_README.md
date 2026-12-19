# eSMAO baseline – 2026-12-17

The canonical noticeboard baseline is `esmao_noticeboard_baseline_2026-12-17.json`.

- 197 unique noticeboard entries.
- Every entry has a canonical detail URL, title, publication date, update date and attachment references.
- The file is validated by `monitor_esmao.py --check-baselines` before the daily monitor runs.
- The daily monitor uses this snapshot only for deduplication; it does not download the historical attachments again.
- Current eSMAO news items are covered by `esmao_news_archive_inventory_2026.json` (113 entries).

## Data format

The JSON contains an object with an `items` array. Each item is an object with a non-empty `url` field. The duplicate gzip+Base64 representation was retired because its row shape did not satisfy the monitor's schema validator; the readable JSON is the single source of truth.

To inspect counts and URL validity:

```bash
python monitor_esmao.py --check-baselines
```
