"""One JSON object per log line, with the request and the workspace it belongs to (NFR-38)."""
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import get_settings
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


class DailyFile(logging.Handler):
    """One file per UTC day. Every line is a single append, so the API processes can share the file."""

    def __init__(self, folder: str) -> None:
        super().__init__()
        self.folder = Path(folder)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            line = (self.format(record) + "\n").encode()
            day = datetime.fromtimestamp(record.created, timezone.utc).date()
            with open(self.folder / f"api-{day}.jsonl", "ab", buffering=0) as f:
                f.write(line)
        except Exception:  # noqa: BLE001  a full disk must not stop the API; the console still has the line
            self.handleError(record)


def configure() -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if folder := get_settings().LOG_DIR:
        handlers.append(DailyFile(folder))
    for handler in handlers:
        handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=handlers, force=True)
    for noisy in ("httpx", "httpcore"):  # they log full addresses
        logging.getLogger(noisy).setLevel(logging.WARNING)
