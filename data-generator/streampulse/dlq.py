"""Dead-letter record format shared by Spark (producer side) and the DLQ consumer."""
from __future__ import annotations

import json


def decode_dlq_record(value: bytes | None, offset_key: str) -> tuple[str | None, str | None, str, str]:
    """DLQ message -> (source_topic, raw_payload, errors, dlq_offset). Never raises."""
    try:
        doc = json.loads(value or b"")
        errors = doc.get("errors") or ["unspecified"]
        return doc.get("topic"), doc.get("original"), "; ".join(map(str, errors)), offset_key
    except (ValueError, AttributeError):
        return None, (value or b"").decode(errors="replace"), "dlq record not valid json", offset_key
