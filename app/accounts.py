from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4
import json

DATA_FILE = Path("data/accounts.json")
LOCK = RLock()

SUPPORTED_PLATFORMS = {
    "youtube",
    "instagram",
    "tiktok",
    "facebook"
}


def now():
    return datetime.now(timezone.utc).isoformat()


def read_accounts():
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)

    if not DATA_FILE.exists():
        return []

    try:
        data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def save_accounts(accounts):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)

    temp = DATA_FILE.with_suffix(".tmp")
    temp.write_text(
        json.dumps(accounts, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    temp.replace(DATA_FILE)


def list_accounts():
    with LOCK:
        return read_accounts()


def add_account(platform, name):
    platform = platform.strip().lower()
    name = name.strip()

    if platform not in SUPPORTED_PLATFORMS:
        raise ValueError("Unsupported platform")

    if not name:
        raise ValueError("Account name is required")

    with LOCK:
        accounts = read_accounts()

        account = {
            "id": str(uuid4()),
            "platform": platform,
            "name": name,
            "status": "not_connected",
            "enabled": True,
            "created_at": now(),
            "updated_at": now()
        }

        accounts.append(account)
        save_accounts(accounts)

        return account


def update_account(account_id, changes):
    allowed = {"name", "enabled"}

    if not changes or not set(changes).issubset(allowed):
        raise ValueError("Invalid account fields")

    if "name" in changes:
        if not isinstance(changes["name"], str) or not changes["name"].strip():
            raise ValueError("Invalid account name")
        changes["name"] = changes["name"].strip()

    if "enabled" in changes and not isinstance(changes["enabled"], bool):
        raise ValueError("Enabled must be true or false")

    with LOCK:
        accounts = read_accounts()

        for account in accounts:
            if account["id"] == account_id:
                account.update(changes)
                account["updated_at"] = now()
                save_accounts(accounts)
                return account

        return None


def delete_account(account_id):
    with LOCK:
        accounts = read_accounts()
        updated = [a for a in accounts if a["id"] != account_id]

        if len(updated) == len(accounts):
            return False

        from app.token_store import delete_tokens
        delete_tokens(account_id)

        save_accounts(updated)
        return True



def set_account_status(account_id, status):
    if status not in {"not_connected", "connected", "error"}:
        raise ValueError("Invalid account status")

    with LOCK:
        accounts = read_accounts()
        for account in accounts:
            if account["id"] == account_id:
                account["status"] = status
                account["updated_at"] = now()
                save_accounts(accounts)
                return account
        return None
