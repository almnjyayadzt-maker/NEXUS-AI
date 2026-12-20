from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
import json
import os

DATA_DIR = Path("data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

STATE_FILE = DATA_DIR / "system_state.json"
EVENTS_FILE = DATA_DIR / "system_events.json"

LOCK = RLock()


def now():
    return datetime.now(timezone.utc).isoformat()


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def write_json(path, data):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    os.replace(temp, path)


def get_state():
    with LOCK:
        state = read_json(STATE_FILE, None)

        if state is None:
            state = {
                "mode": "running",
                "created_at": now(),
                "updated_at": now(),
                "version": "1.0"
            }
            write_json(STATE_FILE, state)

        return state


def log_event(event, details=None):
    with LOCK:
        events = read_json(EVENTS_FILE, [])
        events.append({
            "event": event,
            "details": details or {},
            "timestamp": now()
        })
        write_json(EVENTS_FILE, events[-500:])


def set_mode(mode):
    if mode not in ("running", "paused"):
        raise ValueError("Invalid system mode")

    with LOCK:
        state = get_state()
        previous = state["mode"]

        state["mode"] = mode
        state["updated_at"] = now()

        write_json(STATE_FILE, state)

        if previous != mode:
            log_event("system_mode_changed", {
                "from": previous,
                "to": mode
            })

        return state


def can_start_tasks():
    return get_state()["mode"] == "running"


def get_events(limit=50):
    events = read_json(EVENTS_FILE, [])
    limit = max(1, min(int(limit), 200))
    return list(reversed(events[-limit:]))
