# NEXUS AI — Cloud starter

A safe starter architecture for a cloud-hosted social-content assistant.

## What this starter does
- Runs a FastAPI dashboard/API in the cloud.
- Stores content ideas and scheduled jobs in SQLite (easy to replace with PostgreSQL).
- Runs a daily report job while your phone is off.
- Provides a scheduler worker and clear integration points for approved platform APIs.
- Uses OAuth-token placeholders; it never asks for social-media passwords.

## Important
This is a starter scaffold, not a finished autopublisher. TikTok, Instagram, and YouTube each have their own API access, review, account-type, and publishing restrictions. Implement each adapter only after obtaining official API access and user authorization. Do not automate likes, follows, comments, or DMs at scale. The included interaction workflow only queues draft replies for review.

## Run locally in Termux
Install Python and Docker (or run Python directly):
```bash
pkg update && pkg upgrade
pkg install python
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
Open `http://127.0.0.1:8000`.

## Cloud deployment
A VPS with Docker is recommended. An adult/guardian should help with paid hosting and developer-account setup if required.
```bash
cp .env.example .env
# Edit .env on the server. Never send secrets in chat or commit .env.
docker compose up -d --build
```

## Next implementation stages
1. Choose hosting and configure HTTPS + a domain.
2. Add PostgreSQL and encrypted OAuth-token storage.
3. Register official developer apps and implement OAuth callbacks.
4. Implement one platform adapter at a time, respecting each platform's publishing limits.
5. Connect an AI provider for scripts, captions, and hashtags.
6. Add a video-rendering worker (FFmpeg) and cloud object storage.
7. Configure daily report delivery.

The daily report currently appears at `/api/reports/latest`. Email/push delivery is intentionally not configured until you choose a provider.

## تحديث 0.2 — إدارة المهام
- إضافة أزرار لتغيير حالة المسودة إلى مجدولة أو تحديدها كمنشورة يدويًا.
- إضافة حذف المهام.
- واجهات API: `PATCH /api/jobs/{job_id}` و`DELETE /api/jobs/{job_id}`.
- كلمة «منشورة» هنا تعني تغيير الحالة يدويًا فقط؛ لا يحدث نشر فعلي على أي منصة.
- مولّد الأفكار الحالي قوالب محلية وليس نموذج ذكاء اصطناعي متصلًا.
