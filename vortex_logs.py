"""Local rotating diagnostic logs. Never record prompts, API bodies or credentials."""
import functools
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import sys
import threading
import traceback

ROOT = Path(__file__).resolve().parent
LOG_DIR = ROOT / "logs"
CATEGORIES = ("app", "api", "media", "render", "plugins", "errors")
_secrets = set()
_lock = threading.RLock()
_ready = False
KEY_PATTERN = re.compile(r"(?i)\b(?:sk-[\w-]{8,}|gh[pousr]_[\w-]{8,}|github_pat_[\w-]{8,}|Bearer\s+[^\s,;]+)")
AUTH_PATTERN = re.compile(r"(?i)(\b(?:authorization|api[_-]?key|access[_-]?token|password|secret)\b[\"']?\s*[:=]\s*)(?:\"[^\"]*\"|'[^']*'|[^\s,;]+)")

def remember_secret(value):
    if isinstance(value, str) and value.strip():
        with _lock:
            _secrets.add(value.strip())

def redact(value):
    text = str(value)
    with _lock:
        for secret in sorted(_secrets, key=len, reverse=True):
            text = text.replace(secret, "[REDACTED]")
    text = KEY_PATTERN.sub("[REDACTED]", text)
    return AUTH_PATTERN.sub(r"\1[REDACTED]", text)

class SafeFormatter(logging.Formatter):
    def format(self, record):
        return redact(super().format(record))

class Category(logging.Filter):
    def __init__(self, category):
        super().__init__()
        self.category = category
    def filter(self, record):
        return record.name == "vortex." + self.category or (self.category == "errors" and record.levelno >= logging.ERROR)

def setup():
    global _ready, LOG_DIR
    with _lock:
        if _ready:
            return LOG_DIR
        for name in ("OPENAI_API_KEY", "OPENROUTER_API_KEY"):
            remember_secret(os.environ.get(name, ""))
        try:
            LOG_DIR.mkdir(parents=True, exist_ok=True)
            with (LOG_DIR / ".write_test").open("a", encoding="utf-8"):
                pass
            (LOG_DIR / ".write_test").unlink(missing_ok=True)
        except OSError:
            LOG_DIR = Path.home() / "VortexStudio_logs"
            LOG_DIR.mkdir(parents=True, exist_ok=True)
        root = logging.getLogger("vortex")
        root.setLevel(logging.INFO)
        root.propagate = False
        fmt = SafeFormatter("%(asctime)s | %(levelname)-8s | %(name)s | %(threadName)s | %(message)s")
        for category in ("studio",) + CATEGORIES:
            handler = RotatingFileHandler(LOG_DIR / (category + ".log"), maxBytes=2*1024*1024, backupCount=3, encoding="utf-8")
            handler.setFormatter(fmt)
            if category != "studio":
                handler.addFilter(Category(category))
            root.addHandler(handler)
        _ready = True
        return LOG_DIR

def event(category, message, *args, level=logging.INFO):
    try:
        setup()
        logging.getLogger("vortex." + category).log(level, message, *args)
    except Exception:
        # Diagnostic failure should not stop an edit or render.
        pass

def failure(category, operation, exc, tb=None):
    # Log exception type and source locations, not arbitrary exception strings
    # (which can include API responses, prompts or user data).
    frames = traceback.extract_tb(tb if tb is not None else exc.__traceback__)
    locations = " > ".join(f"{Path(x.filename).name}:{x.lineno}:{x.name}" for x in frames[-12:])
    event(category, "%s failed: %s | %s", operation, type(exc).__name__, locations, level=logging.ERROR)

def track(category, operation):
    def decorator(fn):
        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            event(category, "%s started", operation)
            try:
                result = fn(*args, **kwargs)
            except Exception as exc:
                failure(category, operation, exc)
                raise
            event(category, "%s finished", operation)
            return result
        return wrapped
    return decorator

def install_hooks():
    def handle(typ, exc, tb):
        failure("errors", "Unhandled Python exception", exc, tb)
        # Keep terminal output useful without exposing exception contents.
        sys.stderr.write("VORTEX: " + typ.__name__ + "; see logs/errors.log\n")
    sys.excepthook = handle
    def thread_hook(args):
        if args.exc_type is not SystemExit:
            failure("errors", "Unhandled thread exception", args.exc_value, args.exc_traceback)
    threading.excepthook = thread_hook
