"""One JSON object per log line, with the request and the workspace it belongs to (NFR-38)."""
import json
import logging
from datetime import datetime, timezone

from app.core.context import request_context


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        ctx = request_context.get()
        line = {
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"), "level": record.levelname, "logger": record.name,
            "request_id": ctx.request_id, "tenant_id": ctx.facts.get("tenant_id"),
        }
        line.update(record.msg if isinstance(record.msg, dict) else {"message": record.getMessage()})
        if record.exc_info:
            line["error"] = self.formatException(record.exc_info)
        return json.dumps(line, ensure_ascii=False, default=str)


def configure() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
    for noisy in ("httpx", "httpcore"):  # they log full addresses
        logging.getLogger(noisy).setLevel(logging.WARNING)
