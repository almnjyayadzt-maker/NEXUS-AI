import json
from pathlib import Path
from threading import RLock
from cryptography.fernet import Fernet, InvalidToken

DATA_FILE = Path("data/tokens.enc")
KEY_FILE = Path("data/.token_key")
LOCK = RLock()


def _fernet():
    if not KEY_FILE.exists():
        raise RuntimeError("مفتاح التشفير غير موجود")
    return Fernet(KEY_FILE.read_bytes())


def _read():
    if not DATA_FILE.exists():
        return {}
    try:
        decrypted = _fernet().decrypt(DATA_FILE.read_bytes())
        data = json.loads(decrypted.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except (InvalidToken, ValueError, json.JSONDecodeError):
        raise RuntimeError("تعذر قراءة مخزن الرموز المشفر")


def _write(data):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    encrypted = _fernet().encrypt(
        json.dumps(data, ensure_ascii=False).encode("utf-8")
    )
    temp = DATA_FILE.with_suffix(".tmp")
    temp.write_bytes(encrypted)
    temp.chmod(0o600)
    temp.replace(DATA_FILE)
    DATA_FILE.chmod(0o600)


def save_tokens(account_id, tokens):
    if not account_id or not isinstance(tokens, dict):
        raise ValueError("بيانات الحساب غير صحيحة")
    with LOCK:
        data = _read()
        data[account_id] = tokens
        _write(data)


def get_tokens(account_id):
    with LOCK:
        return _read().get(account_id)


def delete_tokens(account_id):
    with LOCK:
        data = _read()
        existed = account_id in data
        data.pop(account_id, None)
        if existed:
            _write(data)
        return existed
