from pathlib import Path

p = Path("app/main.py")
s = p.read_text(encoding="utf-8")

if 'id="systemStatus"' in s:
    print("Dashboard already installed")
    raise SystemExit(0)

heading = '    <h1>✦ NEXUS AI</h1><p class="muted">مركز إدارة المحتوى الذكي</p>'

panel = '''    <h1>✦ NEXUS AI</h1><p class="muted">مركز إدارة المحتوى الذكي</p>
    <div class="card">
      <h3>مركز التحكم المركزي</h3>
      <p>حالة النظام: <strong id="systemStatus">{'يعمل' if state.get("mode") == "running" else 'متوقف مؤقتًا'}</strong></p>
      <button id="pauseButton" onclick="controlSystem('pause')">إيقاف مؤقت</button>
      <button id="resumeButton" onclick="controlSystem('resume')">استئناف التشغيل</button>
      <h4>آخر العمليات</h4>
      <div id="systemEvents">جاري تحميل السجل...</div>
    </div>'''

if heading not in s:
    raise SystemExit("ERROR: heading not found")

if "state = get_state()" not in s:
    target = '    report = read_json(REPORT_FILE, {})'
    if target not in s:
        raise SystemExit("ERROR: state insertion point not found")
    s = s.replace(target, target + '\n    state = get_state()', 1)

s = s.replace(heading, panel, 1)

js = """    async function controlSystem(action) {{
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

"""

marker = '    let generated = null;'
if marker not in s:
    raise SystemExit("ERROR: JavaScript marker not found")

s = s.replace(marker, js + marker, 1)
p.write_text(s, encoding="utf-8")
print("Dashboard installed successfully.")
