from pathlib import Path

p = Path("app/main.py")
s = p.read_text(encoding="utf-8")

if 'id="accountsList"' in s:
    raise SystemExit("Accounts UI already exists. No changes made.")

style_marker = "    </style></head><body><main>"
styles = """
    .account-form input,.account-form select {
      width:100%;box-sizing:border-box;background:#0d1729;
      color:#fff;border:1px solid #405171;border-radius:10px;
      padding:12px;margin:8px 0;font-size:16px
    }
    .account-form button,.account-actions button {
      background:#6955c9;color:white;border:0;border-radius:9px;
      padding:10px 14px;margin:4px;cursor:pointer
    }
    .account-item {
      background:#0d1729;border:1px solid #34435d;
      border-radius:12px;padding:14px;margin:12px 0
    }
    .account-item button:disabled {opacity:.5}
    .account-status {color:#b9a7ff;font-size:13px}
"""
if style_marker not in s:
    raise SystemExit("Style insertion point missing.")
s = s.replace(style_marker, styles + style_marker, 1)

html_marker = '    <div class="grid">'
html = """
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
"""
if html_marker not in s:
    raise SystemExit("Dashboard insertion point missing.")
s = s.replace(html_marker, html + html_marker, 1)

js_marker = "    let generated = null;"
js = """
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

"""
if js_marker not in s:
    raise SystemExit("JavaScript insertion point missing.")
s = s.replace(js_marker, js + js_marker, 1)

p.write_text(s, encoding="utf-8")
print("Accounts dashboard installed successfully.")
