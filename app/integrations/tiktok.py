import os
from urllib.parse import urlencode

import requests

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
API_URL = "https://open.tiktokapis.com/v2"


def get_authorization_url(redirect_uri, state):
    client_key = os.getenv("TIKTOK_CLIENT_KEY")

    if not client_key:
        raise ValueError("TIKTOK_CLIENT_KEY غير مضبوط")

    if not redirect_uri.startswith("https://"):
        raise ValueError("يجب استخدام عنوان HTTPS")

    params = {
        "client_key": client_key,
        "response_type": "code",
        "scope": "user.info.basic,video.publish",
        "redirect_uri": redirect_uri,
        "state": state,
    }

    return AUTH_URL + "?" + urlencode(params)


def exchange_code(code, redirect_uri):
    data = {
        "client_key": os.getenv("TIKTOK_CLIENT_KEY"),
        "client_secret": os.getenv("TIKTOK_CLIENT_SECRET"),
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": redirect_uri,
    }

    if not data["client_key"] or not data["client_secret"]:
        raise ValueError("إعدادات TikTok غير مكتملة")

    response = requests.post(
        TOKEN_URL, data=data, timeout=20
    )
    response.raise_for_status()
    result = response.json()

    if not result.get("access_token") or not result.get("refresh_token"):
        raise ValueError("TikTok لم يُرجع رموز الدخول المطلوبة")

    return result


def refresh_access_token(refresh_token):
    data = {
        "client_key": os.getenv("TIKTOK_CLIENT_KEY"),
        "client_secret": os.getenv("TIKTOK_CLIENT_SECRET"),
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    }

    response = requests.post(
        TOKEN_URL, data=data, timeout=20
    )
    response.raise_for_status()
    result = response.json()

    if not result.get("access_token") or not result.get("refresh_token"):
        raise ValueError("تعذر تجديد رموز TikTok")

    return result


def get_user_info(access_token):
    response = requests.get(
        f"{API_URL}/user/info/",
        params={"fields": "open_id,display_name,avatar_url"},
        headers={"Authorization": f"Bearer {access_token}"},
        timeout=20,
    )
    response.raise_for_status()
    return response.json()


def initialize_video_upload(access_token, video_size, chunk_size):
    if not access_token:
        raise ValueError("رمز الوصول مطلوب")

    if video_size <= 0 or chunk_size <= 0:
        raise ValueError("حجم الفيديو غير صالح")

    response = requests.post(
        f"{API_URL}/post/publish/video/init/",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        json={
            "post_info": {
                "title": "محتوى جديد",
                "privacy_level": "SELF_ONLY",
                "disable_duet": True,
                "disable_comment": False,
                "disable_stitch": True,
                "video_cover_timestamp_ms": 1000,
            },
            "source_info": {
                "source": "FILE_UPLOAD",
                "video_size": video_size,
                "chunk_size": chunk_size,
                "total_chunk_count": (video_size + chunk_size - 1) // chunk_size,
            },
        },
        timeout=30,
    )

    response.raise_for_status()
    return response.json()


def upload_video_file(upload_url, video_path, chunk_size=10 * 1024 * 1024):
    from pathlib import Path

    path = Path(video_path)

    if not path.is_file():
        raise ValueError("ملف الفيديو غير موجود")

    total = path.stat().st_size
    if total < 1:
        raise ValueError("ملف الفيديو فارغ")

    if chunk_size < 5 * 1024 * 1024 or chunk_size > 64 * 1024 * 1024:
        raise ValueError("حجم الجزء يجب أن يكون بين 5 و64 ميجابايت")

    uploaded = 0

    with path.open("rb") as video:
        while uploaded < total:
            chunk = video.read(min(chunk_size, total - uploaded))
            end = uploaded + len(chunk) - 1

            response = requests.put(
                upload_url,
                headers={
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {uploaded}-{end}/{total}",
                },
                data=chunk,
                timeout=120,
            )
            response.raise_for_status()
            uploaded = end + 1

    return {"uploaded_bytes": uploaded, "total_bytes": total}


def fetch_publish_status(access_token, publish_id):
    if not access_token or not publish_id:
        raise ValueError("بيانات متابعة النشر ناقصة")

    response = requests.post(
        f"{API_URL}/post/publish/status/fetch/",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        json={"publish_id": publish_id},
        timeout=30,
    )

    response.raise_for_status()
    return response.json()


def get_creator_info(access_token):
    response = requests.post(
        f"{API_URL}/post/publish/creator_info/query/",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
        },
        timeout=30,
    )
    response.raise_for_status()
    result = response.json()

    if result.get("error", {}).get("code") != "ok":
        raise ValueError("تعذر جلب صلاحيات حساب TikTok")

    return result.get("data", {})
