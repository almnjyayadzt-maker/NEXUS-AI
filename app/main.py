from dotenv import load_dotenv
load_dotenv()

from datetime import datetime, timezone
from pathlib import Path
import json
import os

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from app.accounts import list_accounts, add_account, update_account, delete_account, set_account_status
from app.publishing import load_settings, update_settings, daily_progress, publishing_status, build_publishing_queue, log_publishing_event
from app.core import get_state, set_mode, can_start_tasks, get_events, log_event
from app.free_engine import generate as free_generate

APP_NAME = os.getenv("APP_NAME", "NEXUS AI")
DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
REPORT_FILE = DATA_DIR / "latest_report.json"
JOBS_FILE = DATA_DIR / "jobs.json"

app = FastAPI(title=APP_NAME, version="0.1.0")
app.mount("/static", StaticFiles(directory="app/static"), name="static")
scheduler = BackgroundScheduler(timezone=os.getenv("TIMEZONE", "Africa/Cairo"))


class ContentJob(BaseModel):
    platform: str
    title: str
    content_type: str = "فيديو قصير"
    caption: str = ""
    script: str = ""
    hashtags: list[str] = Field(default_factory=list)
    scheduled_for: str = ""
    status: str = "draft"
    engine: str = ""
    notice: str = ""
    category: str = ""
    source_idea: str = ""
    tone: str = "حماسي"


class ContentRequest(BaseModel):
    topic: str
    platform: str = "YouTube"
    content_type: str = "فيديو قصير"
    tone: str = "حماسي"


def read_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def write_json(path: Path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def build_daily_report():
    jobs = read_json(JOBS_FILE, [])
    today = datetime.now().astimezone().date().isoformat()
    report = {
        "date": today,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "jobs_total": len(jobs),
        "drafts": sum(1 for j in jobs if j.get("status") == "draft"),
        "scheduled": sum(1 for j in jobs if j.get("status") == "scheduled"),
        "published": sum(1 for j in jobs if j.get("status") == "published"),
        "note": "Starter report. Platform analytics become available after official API integrations."
    }
    write_json(REPORT_FILE, report)
    return report


def daily_report_job():
    build_daily_report()


@app.on_event("startup")
def startup():
    hour = int(os.getenv("REPORT_HOUR", "20"))
    minute = int(os.getenv("REPORT_MINUTE", "0"))
    scheduler.add_job(
        daily_report_job,
        CronTrigger(hour=hour, minute=minute, timezone=os.getenv("TIMEZONE", "Africa/Cairo")),
        id="daily-report",
        replace_existing=True,
    )
    scheduler.start()


@app.on_event("shutdown")
def shutdown():
    if scheduler.running:
        scheduler.shutdown(wait=False)


@app.get("/", response_class=HTMLResponse)
def dashboard():
    jobs = read_json(JOBS_FILE, [])
    report = read_json(REPORT_FILE, {})
    state = get_state()
    return f'''
    <!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>{APP_NAME}</title>
    <style>
    body{{margin:0;background:#0b1220;color:#eef2ff;font-family:Arial,sans-serif}}
    main{{max-width:900px;margin:35px auto;padding:20px}}
    .card{{background:#17243a;border:1px solid #2b3b58;border-radius:16px;padding:18px;margin:14px 0}}
    h1{{color:#b9a7ff}} .muted{{color:#e5eaff}} a{{color:#c5b8ff}}
    .grid{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}}
    .stat-card,.report-card{{position:relative;isolation:isolate;overflow:hidden;background-size:cover;background-position:center;border:1px solid #526080;border-radius:20px;text-shadow:0 2px 8px #000;box-shadow:inset 0 0 0 1000px rgba(4,10,25,.48)}}
    .stat-card{{min-height:220px;display:flex;flex-direction:column;justify-content:center;padding:22px}}
    .stat-card h2,.stat-card span,.report-card h3,.report-card p{{position:relative;z-index:1;color:#fff}}
    .stat-card h2{{font-size:38px;margin:0 0 18px}}
    .stat-card span{{font-size:20px;font-weight:bold}}
    .report-card{{min-height:190px;padding:24px;background-position:center 42%}}
    .report-card h3{{font-size:26px}}
    .report-card p{{font-size:18px;line-height:1.8}}
    .studio textarea,.studio input,.studio select{{width:100%;box-sizing:border-box;background:#0d1729;color:#fff;border:1px solid #405171;border-radius:10px;padding:12px;margin:7px 0 14px;font-size:16px}}
    .studio button{{background:#8b75ef;color:white;border:0;border-radius:12px;padding:13px 18px;font-size:16px;font-weight:bold;width:100%;cursor:pointer}}
    .result{{white-space:pre-wrap;line-height:1.9;color:#edf0ff;background:#0d1729;border-radius:12px;padding:14px;margin-top:14px;display:none}}
    .job{{border-bottom:1px solid #34435d;padding:10px 0}}
    @media(max-width:380px){{.stat-card{{min-height:175px;padding:14px}}}}

    .account-form input,.account-form select {{
      width:100%;box-sizing:border-box;background:#0d1729;
      color:#fff;border:1px solid #405171;border-radius:10px;
      padding:12px;margin:8px 0;font-size:16px
    }}
    .account-form button,.account-actions button {{
      background:#6955c9;color:white;border:0;border-radius:9px;
      padding:10px 14px;margin:4px;cursor:pointer
    }}
    .account-item {{
      background:#0d1729;border:1px solid #34435d;
      border-radius:12px;padding:14px;margin:12px 0
    }}
    .account-item button:disabled {{opacity:.5}}
    .account-status {{color:#b9a7ff;font-size:13px}}
    </style></head><body><main>
    <h1>✦ NEXUS AI</h1><p class="muted">مركز إدارة المحتوى الذكي</p>
    <div class="card">
      <h3>مركز التحكم المركزي</h3>
      <p>حالة النظام: <strong id="systemStatus">{'يعمل' if state.get("mode") == "running" else 'متوقف مؤقتًا'}</strong></p>
      <button id="pauseButton" onclick="controlSystem('pause')">إيقاف مؤقت</button>
      <button id="resumeButton" onclick="controlSystem('resume')">استئناف التشغيل</button>
      <h4>آخر العمليات</h4>
      <div id="systemEvents">جاري تحميل السجل...</div>
    </div>

    <div class="card account-form">
      <h3>إدارة الحسابات والمنصات</h3>
      <p class="muted">أضف حساباتك وأدر حالة كل حساب بشكل مستقل.</p>
      <label>المنصة</label>
      <select id="accountPlatform">
        <option value="youtube">YouTube</option>
        <option value="instagram">Instagram</option>
        <option value="tiktok">TikTok</option>
        <option value="facebook">Facebook</option>
      </select>
      <label>اسم الحساب</label>
      <input id="accountName" placeholder="اكتب اسم الحساب">
      <button onclick="createAccount()">إضافة حساب</button>
      <h4>الحسابات المسجلة</h4>
      <div id="accountsList">جاري تحميل الحسابات...</div>
      <p class="muted">الحسابات غير المربوطة لا يمكنها النشر حتى إتمام التفويض الرسمي.</p>
    </div>
    <div class="grid">
      <div class="stat-card" style="background-image:linear-gradient(rgba(4,10,25,.35),rgba(4,10,25,.62)),url('/static/images/photo-1.webp')"><h2>{len(jobs)}</h2><span>مهام المحتوى</span></div>
      <div class="stat-card" style="background-image:linear-gradient(rgba(4,10,25,.35),rgba(4,10,25,.62)),url('/static/images/photo-2.webp')"><h2>{sum(j.get("status")=="scheduled" for j in jobs)}</h2><span>مجدولة</span></div>
      <div class="stat-card" style="background-image:linear-gradient(rgba(4,10,25,.35),rgba(4,10,25,.62)),url('/static/images/photo-3.webp')"><h2>{sum(j.get("status")=="published" for j in jobs)}</h2><span>منشورة</span></div>
    </div>
    <div class="report-card" style="background-image:linear-gradient(rgba(4,10,25,.38),rgba(4,10,25,.72)),url('/static/images/photo-4.webp')"><h3>التقرير اليومي</h3>
      <p>{"سيظهر التقرير بعد تشغيل أول مهمة يومية." if not report else "تم إنشاء التقرير اليومي. افتح التفاصيل من واجهة API."}</p>
    </div>
    <div class="card studio"><h3>✦ استوديو صناعة المحتوى</h3>
      <p class="muted">اكتب موضوعك، وسيجهّز لك النظام فكرة وسيناريو مبدئيًا دون الحاجة إلى مفتاح API.</p>
      <label>مجال الأفكار</label>
      <select id="libraryCategory"><option value="">جاري تحميل التصنيفات...</option></select>
      <label>اختر فكرة من المكتبة</label>
      <select id="libraryIdea"><option value="">اختر المجال أولاً</option></select>
      <label>موضوع المحتوى</label><input id="topic" placeholder="اختر فكرة أو اكتب موضوعك">
      <label>المنصة</label><select id="platform"><option>YouTube</option><option>TikTok</option><option>Instagram</option><option>Facebook</option></select>
      <label>نوع المحتوى</label><select id="ctype"><option>فيديو قصير</option><option>فيديو طويل</option><option>منشور</option></select>
      <label>أسلوب الكتابة</label><select id="tone"><option>حماسي</option><option>تعليمي</option><option>كوميدي خفيف</option><option>رسمي</option></select>
      <button onclick="generateContent()">إنشاء الفكرة والسيناريو</button>
      <div id="result" class="result"></div>
      <button id="saveBtn" style="display:none;margin-top:10px;background:#256d58" onclick="saveContent()">حفظ كمسودة</button>
    </div>
    <div class="card"><h3>مهام المحتوى</h3>
      {''.join(f'<div class="job"><b>{j.get("title", "بدون عنوان")}</b><br><span class="muted">{j.get("platform", "")} · {j.get("status", "draft")}</span><br><small class="muted">التصنيف: {j.get("category", "غير محدد")} · الفكرة: {j.get("source_idea", "غير محددة")} · الأسلوب: {j.get("tone", "غير محدد")}</small><br><button onclick="changeStatus(\'{j.get("id","")}\',\'scheduled\')">جدولة</button> <button onclick="changeStatus(\'{j.get("id","")}\',\'published\')">تحديد كمنشور</button> <button onclick="deleteJob(\'{j.get("id","")}\')">حذف</button></div>' for j in jobs[-12:]) if jobs else '<p class="muted">لا توجد مسودات حتى الآن.</p>'}
    </div>
    <div class="card"><h3>الخطوات التالية</h3>
      <p>ربط المنصات عبر OAuth الرسمي، ثم إضافة محرك إنتاج الفيديو وجدولة النشر.</p>
      <p class="muted">لا تدخل كلمة مرور حساباتك الاجتماعية في هذا الموقع.</p>
    </div>
    <p><a href="/docs">فتح واجهة API التجريبية</a></p>
    <script>
    async function controlSystem(action) {{
      const button = document.getElementById(action + 'Button');
      button.disabled = true;
      try {{
        const response = await fetch('/api/system/' + action, {{method:'POST'}});
        if (!response.ok) throw new Error('تعذر تغيير الحالة');
        const data = await response.json();
        document.getElementById('systemStatus').textContent =
          data.mode === 'running' ? 'يعمل' : 'متوقف مؤقتًا';
        await loadSystemEvents();
      }} catch (error) {{
        alert(error.message);
      }} finally {{
        button.disabled = false;
      }}
    }}

    async function loadSystemEvents() {{
      const box = document.getElementById('systemEvents');
      try {{
        const response = await fetch('/api/system/events?limit=8');
        if (!response.ok) throw new Error();
        const data = await response.json();
        box.replaceChildren();
        if (!data.events.length) {{
          box.textContent = 'لا توجد عمليات مسجلة.';
          return;
        }}
        data.events.forEach(event => {{
          const line = document.createElement('p');
          line.textContent = event.event + ' — ' + event.timestamp;
          box.appendChild(line);
        }});
      }} catch (error) {{
        box.textContent = 'تعذر تحميل السجل.';
      }}
    }}

    loadSystemEvents();


    async function loadAccounts() {{
      const box = document.getElementById('accountsList');
      try {{
        const response = await fetch('/api/accounts');
        if (!response.ok) throw new Error();
        const data = await response.json();
        box.replaceChildren();

        if (!data.accounts.length) {{
          box.textContent = 'لا توجد حسابات مضافة.';
          return;
        }}

        data.accounts.forEach(account => {{
          const item = document.createElement('div');
          item.className = 'account-item';

          const name = document.createElement('strong');
          name.textContent = account.name + ' — ' + account.platform;

          const status = document.createElement('p');
          status.className = 'account-status';
          status.textContent =
            (account.status === 'connected' ? 'متصل' : 'غير مربوط') +
            ' · ' + (account.enabled ? 'مفعّل' : 'متوقف');

          const actions = document.createElement('div');
          actions.className = 'account-actions';

          const toggle = document.createElement('button');
          toggle.textContent = account.enabled ? 'إيقاف الحساب' : 'تشغيل الحساب';
          toggle.onclick = () => toggleAccount(account.id, !account.enabled);

          const remove = document.createElement('button');
          remove.textContent = 'حذف الحساب';
          remove.onclick = () => removeAccount(account.id);

          actions.append(toggle, remove);
          item.append(name, status, actions);
          box.appendChild(item);
        }});
      }} catch (error) {{
        box.textContent = 'تعذر تحميل الحسابات.';
      }}
    }}

    async function createAccount() {{
      const name = document.getElementById('accountName').value.trim();
      const platform = document.getElementById('accountPlatform').value;

      if (!name) {{
        alert('اكتب اسم الحساب أولاً');
        return;
      }}

      try {{
        const response = await fetch('/api/accounts', {{
          method:'POST',
          headers:{{'Content-Type':'application/json'}},
          body:JSON.stringify({{name, platform}})
        }});

        if (!response.ok) throw new Error('تعذرت إضافة الحساب');

        document.getElementById('accountName').value = '';
        await loadAccounts();
      }} catch (error) {{
        alert(error.message);
      }}
    }}

    async function toggleAccount(id, enabled) {{
      try {{
        const response = await fetch('/api/accounts/' + id, {{
          method:'PATCH',
          headers:{{'Content-Type':'application/json'}},
          body:JSON.stringify({{enabled}})
        }});
        if (!response.ok) throw new Error('تعذر تغيير حالة الحساب');
        await loadAccounts();
      }} catch (error) {{
        alert(error.message);
      }}
    }}

    async function removeAccount(id) {{
      if (!confirm('هل تريد حذف هذا الحساب؟')) return;

      try {{
        const response = await fetch('/api/accounts/' + id, {{
          method:'DELETE'
        }});
        if (!response.ok) throw new Error('تعذر حذف الحساب');
        await loadAccounts();
      }} catch (error) {{
        alert(error.message);
      }}
    }}

    loadAccounts();

    let generated = null;

    async function loadLibraryCategories() {{
      const select = document.getElementById('libraryCategory');
      try {{
        const response = await fetch('/api/content/categories');
        if (!response.ok) throw new Error();
        const data = await response.json();
        select.innerHTML = '<option value="">اختر المجال</option>';
        data.categories.forEach(category => {{
          select.add(new Option(category, category));
        }});
      }} catch (e) {{
        select.innerHTML = '<option value="">تعذر تحميل التصنيفات</option>';
      }}
    }}

    async function loadLibraryIdeas(category) {{
      const select = document.getElementById('libraryIdea');
      select.innerHTML = '<option value="">جاري تحميل الأفكار...</option>';
      if (!category) {{
        select.innerHTML = '<option value="">اختر المجال أولاً</option>';
        return;
      }}
      try {{
        const response = await fetch('/api/content/ideas?category=' + encodeURIComponent(category));
        if (!response.ok) throw new Error();
        const data = await response.json();
        select.innerHTML = '<option value="">اختر فكرة</option>';
        data.ideas.forEach(item => {{
          select.add(new Option(item.idea, item.idea));
        }});
      }} catch (e) {{
        select.innerHTML = '<option value="">تعذر تحميل الأفكار</option>';
      }}
    }}

    document.getElementById('libraryCategory').addEventListener('change', function() {{
      loadLibraryIdeas(this.value);
    }});

    document.getElementById('libraryIdea').addEventListener('change', function() {{
      if (this.value) document.getElementById('topic').value = this.value;
    }});

    loadLibraryCategories();
    async function generateContent() {{
      const topic = document.getElementById('topic').value.trim();
      if (!topic) {{ alert('اكتب موضوع المحتوى أولاً'); return; }}
      const btn = document.querySelector('.studio button'); btn.disabled = true; btn.textContent = 'جاري التجهيز...';
      try {{
        const response = await fetch('/api/content/generate', {{method:'POST', headers:{{'Content-Type':'application/json'}}, body:JSON.stringify({{topic, platform:document.getElementById('platform').value, content_type:document.getElementById('ctype').value, tone:document.getElementById('tone').value}})}});
        if (!response.ok) throw new Error('تعذر إنشاء المحتوى');
        generated = await response.json();
        generated.category = document.getElementById('libraryCategory').value;
        generated.source_idea = document.getElementById('libraryIdea').value || topic;
        generated.tone = document.getElementById('tone').value;
        document.getElementById('result').textContent = 'العنوان: ' + generated.title + '\\n\\nالسيناريو: \\n' + generated.script + '\\n\\nالوصف: ' + generated.caption + '\\n\\nالهاشتاجات: ' + generated.hashtags.join(' ');
        document.getElementById('result').style.display = 'block'; document.getElementById('saveBtn').style.display = 'block';
      }} catch(e) {{ alert(e.message); }} finally {{ btn.disabled = false; btn.textContent = 'إنشاء الفكرة والسيناريو'; }}
    }}
    async function saveContent() {{
      if (!generated) return;
      const response = await fetch('/api/jobs', {{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{...generated, scheduled_for:'', status:'draft'}})}});
      if (response.ok) {{ alert('تم حفظ المسودة'); location.reload(); }} else {{ alert('لم يتم حفظ المسودة'); }}
    }}
    async function changeStatus(id, status) {{
      const response = await fetch('/api/jobs/' + id, {{method:'PATCH',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{status}})}});
      if (response.ok) location.reload(); else alert('تعذر تحديث المهمة');
    }}
    async function deleteJob(id) {{
      if (!confirm('هل تريد حذف هذه المهمة؟')) return;
      const response = await fetch('/api/jobs/' + id, {{method:'DELETE'}});
      if (response.ok) location.reload(); else alert('تعذر حذف المهمة');
    }}
    </script>
    </main></body></html>
    '''


@app.post("/api/content/generate")
def generate_content(request: ContentRequest):
    try:
        return free_generate(
            topic=request.topic,
            platform=request.platform,
            content_type=request.content_type,
            tone=request.tone
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/health")
def health():
    return {"status": "ok", "app": APP_NAME}


@app.get("/api/jobs")
def list_jobs():
    return read_json(JOBS_FILE, [])


@app.post("/api/jobs")
def create_job(job: ContentJob):
    if not can_start_tasks():
        raise HTTPException(status_code=423, detail="النظام متوقف مؤقتًا")
    jobs = read_json(JOBS_FILE, [])
    item = job.model_dump()
    item["id"] = f"job-{len(jobs)+1}"
    jobs.append(item)
    write_json(JOBS_FILE, jobs)
    return item


@app.patch("/api/jobs/{job_id}")
def update_job(job_id: str, payload: dict):
    jobs = read_json(JOBS_FILE, [])
    item = next((j for j in jobs if j.get("id") == job_id), None)
    if item is None:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="المهمة غير موجودة")
    status = payload.get("status")
    if status is not None:
        if status not in ("draft", "scheduled", "published"):
            from fastapi import HTTPException
            raise HTTPException(status_code=400, detail="حالة غير صحيحة")
        item["status"] = status
    if "scheduled_for" in payload:
        item["scheduled_for"] = str(payload["scheduled_for"])[:80]
    if "approved" in payload:
        if not isinstance(payload["approved"], bool):
            raise HTTPException(status_code=400, detail="الموافقة يجب أن تكون true أو false")
        item["approved"] = payload["approved"]
    write_json(JOBS_FILE, jobs)
    return item


@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: str):
    jobs = read_json(JOBS_FILE, [])
    updated = [j for j in jobs if j.get("id") != job_id]
    if len(updated) == len(jobs):
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="المهمة غير موجودة")
    write_json(JOBS_FILE, updated)
    return {"deleted": True, "id": job_id}


@app.get("/api/reports/latest")
def latest_report():
    return read_json(REPORT_FILE, build_daily_report())


@app.post("/api/reports/run")
def run_report_now():
    return build_daily_report()


@app.get("/api/integrations")
def integrations():
    return {
        "youtube": {"status": "not_connected", "method": "official OAuth/API"},
        "instagram": {"status": "not_connected", "method": "official OAuth/API"},
        "tiktok": {"status": "not_connected", "method": "official OAuth/API"},
        "note": "No passwords are collected. Official API access and scopes are required."
    }


@app.get("/api/interaction-policy")
def interaction_policy():
    return {
        "allowed_workflow": "Monitor permitted comments and prepare suggested replies for review.",
        "not_implemented": ["automated likes", "automated follows", "spam comments", "bulk unsolicited DMs"]
    }

from app.content_library import get_categories, get_ideas

@app.get("/api/content/categories")
def content_categories():
    return {"categories": get_categories()}

@app.get("/api/content/ideas")
def content_ideas(category: str):
    return {"ideas": get_ideas(category)}

def generate_from_library(payload: dict):
    from random import choice

    category = str(payload.get("category", "")).strip()
    ideas = get_ideas(category)

    if not ideas:
        raise HTTPException(
            status_code=404,
            detail="لا توجد أفكار لهذا التصنيف"
        )

    selected = choice(ideas)

    try:
        generated = free_generate(
            topic=selected["idea"],
            platform=payload.get("platform", "YouTube"),
            content_type=payload.get("content_type", "فيديو قصير"),
            tone=payload.get("tone", "حماسي")
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "category": category,
        "selected_idea": selected,
        **generated
    }


@app.get("/api/accounts")
def accounts_list():
    return {"accounts": list_accounts()}


@app.post("/api/accounts")
def accounts_create(payload: dict):
    try:
        return add_account(
            payload.get("platform", ""),
            payload.get("name", "")
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.patch("/api/accounts/{account_id}")
def accounts_update(account_id: str, payload: dict):
    try:
        account = update_account(account_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")

    return account


@app.patch("/api/accounts/{account_id}/status")
def accounts_status_update(account_id: str, payload: dict):
    try:
        account = set_account_status(account_id, payload.get("status", ""))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")

    return account


@app.delete("/api/accounts/{account_id}")
def accounts_delete(account_id: str):
    if not delete_account(account_id):
        raise HTTPException(status_code=404, detail="Account not found")

    return {"deleted": True, "id": account_id}


@app.get("/api/system")
def system_status():
    return {
        "state": get_state(),
        "can_start_tasks": can_start_tasks()
    }


@app.post("/api/system/pause")
def pause_system():
    return set_mode("paused")


@app.post("/api/system/resume")
def resume_system():
    return set_mode("running")


@app.get("/api/system/events")
def system_events(limit: int = 50):
    return {"events": get_events(limit)}




@app.get("/api/publishing/settings")
def publishing_settings(account_id: str):
    return load_settings(account_id)


@app.put("/api/publishing/settings")
def save_publishing_settings(account_id: str, payload: dict):
    try:
        return update_settings(payload, account_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/publishing/progress")
def publishing_progress(account_id: str):
    jobs = read_json(JOBS_FILE, [])
    return daily_progress(jobs, account_id)
@app.post("/api/content/generate-from-library")
def generate_from_library(payload: dict):
    from random import choice

    category = str(payload.get("category", "")).strip()
    ideas = get_ideas(category)

    if not ideas:
        raise HTTPException(
            status_code=404,
            detail="لا توجد أفكار لهذا التصنيف"
        )

    selected = choice(ideas)

    generated = free_generate(
        topic=selected["idea"],
        platform=payload.get("platform", "YouTube"),
        content_type=payload.get("content_type", "فيديو قصير"),
        tone=payload.get("tone", "حماسي")
    )

    return {
        "category": category,
        "selected_idea": selected,
        **generated
    }
0



@app.get("/api/publishing/status/{job_id}")
def get_publishing_status(job_id: str, account_id: str):
    jobs = read_json(JOBS_FILE, [])
    job = next((j for j in jobs if j.get("id") == job_id), None)

    if job is None:
        raise HTTPException(status_code=404, detail="المهمة غير موجودة")

    try:
        status = publishing_status(job, account_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {
        "job_id": job_id,
        "publishing_status": status
    }


@app.get("/api/publishing/queue")
def publishing_queue(account_id: str):
    jobs = read_json(JOBS_FILE, [])
    try:
        return build_publishing_queue(jobs, account_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/publishing/schedule/{job_id}")
def schedule_publishing_job(job_id: str, payload: dict, account_id: str):
    from datetime import datetime, timezone

    jobs = read_json(JOBS_FILE, [])
    item = next((j for j in jobs if j.get("id") == job_id), None)

    if item is None:
        raise HTTPException(status_code=404, detail="المهمة غير موجودة")

    try:
        settings = load_settings(account_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if settings["approval_required"] and not item.get("approved", False):
        raise HTTPException(status_code=409, detail="المهمة تحتاج إلى موافقة أولاً")

    scheduled_for = payload.get("scheduled_for")

    if not isinstance(scheduled_for, str):
        raise HTTPException(status_code=400, detail="موعد النشر مطلوب")

    try:
        scheduled_date = datetime.fromisoformat(
            scheduled_for.replace("Z", "+00:00")
        )
        if scheduled_date.tzinfo is None:
            raise ValueError()
        if scheduled_date <= datetime.now(timezone.utc):
            raise ValueError()
    except ValueError:
        raise HTTPException(status_code=400, detail="موعد النشر غير صالح أو ليس في المستقبل")

    item["scheduled_for"] = scheduled_date.isoformat()
    item["status"] = "scheduled"

    write_json(JOBS_FILE, jobs)
    log_publishing_event(job_id, account_id, "scheduled", {"scheduled_for": item["scheduled_for"]})

    return {
        "job_id": job_id,
        "status": "scheduled",
        "scheduled_for": item["scheduled_for"]
    }


@app.post("/api/publishing/cancel/{job_id}")
def cancel_publishing_job(job_id: str, account_id: str):
    jobs = read_json(JOBS_FILE, [])
    item = next((j for j in jobs if j.get("id") == job_id), None)

    if item is None:
        raise HTTPException(status_code=404, detail="المهمة غير موجودة")

    if item.get("status") != "scheduled":
        raise HTTPException(status_code=409, detail="المهمة ليست مجدولة")

    item["status"] = "draft"
    item["scheduled_for"] = ""

    write_json(JOBS_FILE, jobs)
    log_publishing_event(job_id, account_id, "cancelled")

    return {
        "job_id": job_id,
        "status": "draft",
        "message": "تم إلغاء الجدولة"
    }


@app.get("/api/publishing/events")
def publishing_events(account_id: str):
    from pathlib import Path
    import json

    events_file = Path("data/publishing_events.json")

    try:
        events = json.loads(events_file.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        events = []

    return {
        "account_id": account_id,
        "count": sum(1 for event in events if event.get("account_id") == account_id),
        "events": [
            event for event in events
            if event.get("account_id") == account_id
        ]
    }


import secrets
from app.integrations.tiktok import get_authorization_url, exchange_code, get_user_info
from app.token_store import save_tokens

OAUTH_STATES_FILE = DATA_DIR / "tiktok_oauth_states.json"


@app.get("/api/tiktok/connect")
def tiktok_connect(account_id: str):
    redirect_uri = os.getenv("TIKTOK_REDIRECT_URI")

    if not redirect_uri:
        raise HTTPException(status_code=400, detail="TIKTOK_REDIRECT_URI غير مضبوط")

    if not any(a.get("id") == account_id for a in list_accounts()):
        raise HTTPException(status_code=404, detail="الحساب غير موجود")

    state = secrets.token_urlsafe(32)
    states = read_json(OAUTH_STATES_FILE, {})
    states[state] = account_id
    write_json(OAUTH_STATES_FILE, states)

    try:
        url = get_authorization_url(redirect_uri, state)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    return {"authorization_url": url, "state": state}


@app.get("/api/tiktok/callback")
def tiktok_callback(code: str, state: str, error: str = ""):
    if error:
        raise HTTPException(status_code=400, detail="تم رفض ربط TikTok")

    states = read_json(OAUTH_STATES_FILE, {})
    account_id = states.pop(state, None)

    if not account_id:
        raise HTTPException(status_code=400, detail="OAuth state غير صالح أو مستخدم")

    write_json(OAUTH_STATES_FILE, states)

    redirect_uri = os.getenv("TIKTOK_REDIRECT_URI")

    try:
        tokens = exchange_code(code, redirect_uri)
        user = get_user_info(tokens["access_token"])
        save_tokens(account_id, tokens)
        set_account_status(account_id, "connected")
    except Exception:
        raise HTTPException(status_code=502, detail="تعذر إكمال ربط TikTok")

    return {
        "connected": True,
        "account_id": account_id,
        "user": user
    }


from app.integrations.tiktok import refresh_access_token
from app.token_store import get_tokens


@app.post("/api/tiktok/refresh/{account_id}")
def tiktok_refresh(account_id: str):
    tokens = get_tokens(account_id)

    if not tokens or not tokens.get("refresh_token"):
        raise HTTPException(status_code=404, detail="لا توجد بيانات اتصال TikTok")

    try:
        updated = refresh_access_token(tokens["refresh_token"])
        save_tokens(account_id, updated)
    except Exception:
        raise HTTPException(status_code=502, detail="تعذر تجديد اتصال TikTok")

    return {"account_id": account_id, "refreshed": True}


@app.get("/api/tiktok/status/{account_id}")
def tiktok_connection_status(account_id: str):
    account = next(
        (a for a in list_accounts() if a.get("id") == account_id),
        None
    )

    if account is None:
        raise HTTPException(status_code=404, detail="الحساب غير موجود")

    tokens = get_tokens(account_id)

    return {
        "account_id": account_id,
        "connected": bool(tokens and tokens.get("access_token")),
        "account_status": account.get("status", "not_connected"),
        "token_saved": bool(tokens)
    }


from app.integrations.tiktok import get_creator_info


@app.get("/api/tiktok/creator/{account_id}")
def tiktok_creator(account_id: str):
    tokens = get_tokens(account_id)

    if not tokens or not tokens.get("access_token"):
        raise HTTPException(status_code=404, detail="حساب TikTok غير متصل")

    try:
        creator = get_creator_info(tokens["access_token"])
    except Exception:
        raise HTTPException(status_code=502, detail="تعذر جلب معلومات المنشئ")

    if not creator:
        raise HTTPException(status_code=502, detail="معلومات المنشئ غير متاحة")

    return creator


@app.post("/api/tiktok/prepare/{account_id}")
def tiktok_prepare(account_id: str, payload: dict):
    tokens = get_tokens(account_id)

    if not tokens or not tokens.get("access_token"):
        raise HTTPException(status_code=404, detail="حساب TikTok غير متصل")

    title = payload.get("title", "").strip()

    if not title:
        raise HTTPException(status_code=400, detail="عنوان المنشور مطلوب")

    try:
        creator = get_creator_info(tokens["access_token"])
    except Exception:
        raise HTTPException(status_code=502, detail="تعذر جلب إعدادات المنشئ")

    return {
        "account_id": account_id,
        "title": title,
        "creator": creator,
        "requires_user_approval": True,
        "ready_for_review": True,
        "publishing_started": False
    }
