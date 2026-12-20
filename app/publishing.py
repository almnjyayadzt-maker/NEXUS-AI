from pathlib import Path
from datetime import date
from threading import RLock
import json

SETTINGS_FILE = Path("data/publishing_settings.json")
LOCK = RLock()

DEFAULTS = {
    "daily_limit": 3,
    "max_daily_limit": 25,
    "weekly_limit": 21,
    "mode": "scheduled",
    "approval_required": True,
    "enabled": False,
    "days": [0, 1, 2, 3, 4, 5, 6],
    "times": ["10:00", "16:00", "20:00"],
    "prevent_duplicates": True,
    "retry_failed": True
}

ALLOWED = {
    "daily_limit", "weekly_limit", "mode",
    "approval_required", "enabled", "days",
    "times", "prevent_duplicates", "retry_failed"
}


def _accounts():
    from app.accounts import list_accounts
    return list_accounts()


def _read_store():
    SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)

    if not SETTINGS_FILE.exists():
        return {"accounts": {}}

    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        raise ValueError("ملف إعدادات النشر غير صالح")

    if isinstance(data, dict) and isinstance(data.get("accounts"), dict):
        return data

    # تحويل الإعدادات القديمة إلى إعدادات مستقلة لكل حساب
    legacy = {**DEFAULTS, **data} if isinstance(data, dict) else DEFAULTS.copy()
    accounts = _accounts()

    return {
        "accounts": {
            account["id"]: legacy.copy()
            for account in accounts
        }
    }


def _save_store(store):
    temp = SETTINGS_FILE.with_suffix(".tmp")
    temp.write_text(
        json.dumps(store, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    temp.replace(SETTINGS_FILE)


def _validate(settings):
    daily = settings["daily_limit"]
    weekly = settings["weekly_limit"]

    if not isinstance(daily, int) or isinstance(daily, bool) or not 1 <= daily <= 25:
        raise ValueError("الحد اليومي يجب أن يكون من 1 إلى 25")

    if not isinstance(weekly, int) or isinstance(weekly, bool) or not daily <= weekly <= 175:
        raise ValueError("الحد الأسبوعي يجب أن يكون من الحد اليومي إلى 175")

    if settings["mode"] not in ("scheduled", "manual"):
        raise ValueError("طريقة النشر غير صحيحة")

    for key in ("enabled", "approval_required", "prevent_duplicates", "retry_failed"):
        if not isinstance(settings[key], bool):
            raise ValueError(f"قيمة {key} يجب أن تكون true أو false")

    if not isinstance(settings["days"], list) or any(
        not isinstance(day, int) or isinstance(day, bool) or not 0 <= day <= 6
        for day in settings["days"]
    ):
        raise ValueError("أيام النشر غير صحيحة")

    if not isinstance(settings["times"], list) or any(
        not isinstance(t, str) or len(t) != 5 or t[2] != ":"
        or not t[:2].isdigit() or not t[3:].isdigit()
        or not 0 <= int(t[:2]) <= 23 or not 0 <= int(t[3:]) <= 59
        for t in settings["times"]
    ):
        raise ValueError("مواعيد النشر غير صحيحة")


def load_settings(account_id):
    if not account_id:
        raise ValueError("يجب تحديد الحساب")

    with LOCK:
        store = _read_store()
        settings = store["accounts"].get(account_id)

        if settings is None:
            settings = DEFAULTS.copy()
            store["accounts"][account_id] = settings
            _save_store(store)

        return {**DEFAULTS, **settings}


def update_settings(changes, account_id):
    if not account_id:
        raise ValueError("يجب تحديد الحساب")

    if not isinstance(changes, dict) or not set(changes).issubset(ALLOWED):
        raise ValueError("إعدادات غير صحيحة")

    with LOCK:
        store = _read_store()
        current = store["accounts"].get(account_id, DEFAULTS.copy())
        updated = {**DEFAULTS, **current, **changes}

        _validate(updated)

        store["accounts"][account_id] = updated
        _save_store(store)
        return updated


def daily_progress(jobs, account_id):
    if not account_id:
        raise ValueError("يجب تحديد الحساب")

    today = date.today().isoformat()

    published = [
        job for job in jobs
        if job.get("status") == "published"
        and str(job.get("published_at", "")).startswith(today)
        and job.get("account_id") == account_id
    ]

    settings = load_settings(account_id)
    limit = settings["daily_limit"]

    return {
        "account_id": account_id,
        "published": len(published),
        "limit": limit,
        "remaining": max(0, limit - len(published)),
        "reached_limit": len(published) >= limit
    }
def publishing_status(job, account_id):
    settings = load_settings(account_id)

    if not settings["enabled"]:
        return "disabled"

    if settings["approval_required"] and not job.get("approved", False):
        return "pending_approval"

    if job.get("status") != "scheduled":
        return "not_scheduled"

    if job.get("platform") not in ("YouTube", "TikTok", "Instagram", "Facebook"):
        return "unsupported_platform"

    return "ready"
def build_publishing_queue(jobs, account_id):
    settings = load_settings(account_id)

    queue = []
    waiting = []

    for job in jobs:
        status = publishing_status(job, account_id)

        if status == "ready":
            queue.append({
                "job_id": job.get("id"),
                "platform": job.get("platform"),
                "title": job.get("title", ""),
                "scheduled_for": job.get("scheduled_for", ""),
                "status": "ready"
            })
        else:
            waiting.append({
                "job_id": job.get("id"),
                "status": status
            })

    queue.sort(key=lambda item: item["scheduled_for"])

    return {
        "account_id": account_id,
        "enabled": settings["enabled"],
        "approval_required": settings["approval_required"],
        "ready_count": len(queue),
        "waiting_count": len(waiting),
        "queue": queue,
        "waiting": waiting
    }


EVENTS_FILE = Path("data/publishing_events.json")


def log_publishing_event(job_id, account_id, action, details=None):
    EVENTS_FILE.parent.mkdir(parents=True, exist_ok=True)

    with LOCK:
        try:
            events = json.loads(EVENTS_FILE.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            events = []

        events.append({
            "job_id": job_id,
            "account_id": account_id,
            "action": action,
            "details": details or {},
            "created_at": date.today().isoformat()
        })

        EVENTS_FILE.write_text(
            json.dumps(events, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )

    return events[-1]


import json
from datetime import date
