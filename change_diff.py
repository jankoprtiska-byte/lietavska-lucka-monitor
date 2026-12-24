"""Deterministické textové porovnávanie pre obec, ŽSK a eSMAO."""
import difflib
import re
import unicodedata


def normalize_text(value):
    value = unicodedata.normalize("NFC", value or "")
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"\s+", " ", line).strip() for line in value.split("\n")]
    return "\n".join(line for line in lines if line)


def compare_texts(before, after, *, context=2, max_diff_chars=16000):
    """Return exact additions/removals and unified diff; never invent semantics."""
    old = normalize_text(before)
    new = normalize_text(after)
    if old == new:
        return {"changed": False, "added": [], "removed": [], "diff": "", "before_chars": len(old), "after_chars": len(new)}
    diff = list(difflib.unified_diff(
        old.splitlines(), new.splitlines(), fromfile="predtym", tofile="teraz",
        lineterm="", n=context
    ))
    added = [line[1:] for line in diff if line.startswith("+") and not line.startswith("+++")]
    removed = [line[1:] for line in diff if line.startswith("-") and not line.startswith("---")]
    rendered = "\n".join(diff)
    truncated = len(rendered) > max_diff_chars
    if truncated:
        rendered = rendered[:max_diff_chars] + "\n... DIFF SKRATENY; úplné texty sú uložené v archíve."
    return {
        "changed": True, "added": added[:250], "removed": removed[:250],
        "diff": rendered, "diff_truncated": truncated,
        "before_chars": len(old), "after_chars": len(new),
    }


def analysis_record(*, source, item_id, title, url, category, before, after, changed_at):
    result = compare_texts(before, after)
    return {
        "source": source, "item_id": item_id, "title": title, "url": url,
        "category": category, "changed_at": changed_at,
        "change_type": "content_changed" if result["changed"] else "unchanged",
        "before_text": normalize_text(before), "after_text": normalize_text(after),
        **result,
        "interpretation_status": "pending_chatgpt" if result["changed"] else "not_required",
    }
