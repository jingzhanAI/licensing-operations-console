"""Runs the JavaScript rules in backend/scripts inside an embedded V8 engine.

Each file defines one function named after the file. It receives a plain JSON object
and returns one; it has no access to the database, files, or network.

One engine is shared behind a lock. Creating one engine per request looks simpler, but
concurrent engines crashed the process in testing (segmentation fault in mini-racer).
"""

import atexit
import json
import threading
from pathlib import Path
from typing import Any

from py_mini_racer import MiniRacer

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
TIMEOUT_SECONDS = 2.0

_lock = threading.Lock()
_engine: MiniRacer | None = None


def _load() -> MiniRacer:
    global _engine
    if _engine is None:
        engine = MiniRacer()
        for path in sorted(SCRIPTS_DIR.glob("*.js")):
            engine.eval(path.read_text(encoding="utf-8"))
        engine.eval("function __run(name, ctx) { return JSON.stringify(globalThis[name](ctx)); }")
        atexit.register(engine.close)
        _engine = engine
    return _engine


def run_script(name: str, context: dict[str, Any]) -> dict[str, Any]:
    """Call the script function `name`. Errors propagate, so the change rolls back."""
    with _lock:
        result = _load().call("__run", name, context, timeout_sec=TIMEOUT_SECONDS)
    return json.loads(result)
