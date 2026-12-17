"""Structured JSON logs (NFR-OPS-11)."""
import json
import logging
import sys
from datetime import datetime, timezone

_STANDARD = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "color_message", "taskName"}


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str) -> None:
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        body = {"time": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), "level": record.levelname.lower(), "service": self.service,
                "logger": record.name, "message": record.getMessage()}
        body.update({k: v for k, v in vars(record).items() if k not in _STANDARD})
        if record.exc_info:
            body["error"] = self.formatException(record.exc_info)
        return json.dumps(body, ensure_ascii=False, default=str)


def setup_logging(service: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    root = logging.getLogger()
    root.handlers, root.level = [handler], logging.INFO
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "arq", "arq.worker"):
        logger = logging.getLogger(name)
        logger.handlers, logger.propagate = [], True
    # httpx logs full addresses, and the Telegram address contains the bot token
    for name in ("httpx", "httpcore", "uvicorn.access", "mqtt"):
        logging.getLogger(name).setLevel(logging.WARNING)
