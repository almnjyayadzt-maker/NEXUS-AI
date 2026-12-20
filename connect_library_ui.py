from pathlib import Path

p = Path("app/main.py")
s = p.read_text(encoding="utf-8")

old_html = '      <label>موضوع المحتوى</label><input id="topic" placeholder="مثال: 5 معلومات مدهشة عن الفضاء">'
new_html = '''      <label>مجال الأفكار</label>
      <select id="libraryCategory"><option value="">جاري تحميل التصنيفات...</option></select>
      <label>اختر فكرة من المكتبة</label>
      <select id="libraryIdea"><option value="">اختر المجال أولاً</option></select>
      <label>موضوع المحتوى</label><input id="topic" placeholder="اختر فكرة أو اكتب موضوعك">'''

old_js = '    let generated = null;'
new_js = '''    let generated = null;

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

    loadLibraryCategories();'''

if s.count(old_html) != 1:
    raise SystemExit("لم أجد مكان خانة الموضوع بالشكل المتوقع. لم يتم تعديل الملف.")
if s.count(old_js) != 1:
    raise SystemExit("لم أجد مكان JavaScript بالشكل المتوقع. لم يتم تعديل الملف.")

Path("app/main.py.backup_ui").write_text(s, encoding="utf-8")
s = s.replace(old_html, new_html, 1)
s = s.replace(old_js, new_js, 1)
p.write_text(s, encoding="utf-8")
print("تم ربط قوائم المكتبة بالواجهة.")
print("تم حفظ نسخة احتياطية: app/main.py.backup_ui")
