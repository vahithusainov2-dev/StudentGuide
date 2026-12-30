"""Дополнения к Student Guide: тёмная тема, управление разделами, смена пароля, защита форм."""
import re
import secrets
from pathlib import Path
from flask import abort, flash, redirect, render_template_string, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

# таблица: (заголовок, [(поле, подпись, тип)])
TABLES = {
    "teachers": ("Преподаватели", [("full_name", "ФИО", "text"), ("position", "Должность", "text"),
                                   ("department", "Отделение", "text"), ("email", "E-mail", "email")]),
    "specialties": ("Специальности", [("title", "Название", "text"), ("code", "Код", "text"),
                                      ("description", "Описание", "text")]),
    "schedule": ("Расписание", [("weekday", "День", "weekday"), ("lesson_number", "Номер пары", "number"),
                                ("subject", "Предмет", "text"), ("teacher", "Преподаватель", "text"),
                                ("room", "Кабинет", "text"), ("group_name", "Группа", "group"), ("start_time", "Начало", "time"),
                                ("end_time", "Конец", "time")]),
    "study_groups": ("Группы", [("name", "Название группы", "text")]),
    "announcements": ("Объявления", [("title", "Заголовок", "text"), ("text", "Текст", "textarea")]),
    "bells": ("Звонки", [("lesson_number", "Номер пары", "number"), ("start_time", "Начало", "time"),
                         ("end_time", "Конец", "time")]),
    "events": ("События", [("title", "Название", "text"), ("event_date", "Дата", "date"),
                           ("description", "Описание", "textarea")]),
    "faqs": ("FAQ", [("question", "Вопрос", "text"), ("answer", "Ответ", "textarea")]),
    "sections": ("Материалы", [("title", "Название", "text"), ("category", "Категория", "text"),
                               ("content", "Текст", "textarea")]),
    "contacts": ("Контакты", [("title", "Название", "text"), ("value", "Значение", "text")]),
}
OPTIONAL = {"group_name", "email", "code", "teacher", "room", "start_time", "end_time"}
DAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота"]

# Сайт по умолчанию тёмный, класс light включает светлую тему поверх style.css.
HEAD = """<style>
html.light{--bg:#f6f6f4;--surface:#fff;--hover:#ececea;--line:#dcdcd8;--text:#151515;--muted:#5f5f5f;--soft:#777;color-scheme:light}
html.light .nav{background:#f6f6f4ee}
html.light :is(.logo,nav a:hover,.back:hover,.nav-join,.muted a,.small-link,.small-link:hover,.search-reset,.search-reset:hover,.empty-state,.art-mark,.hero-art:hover .art-mark,.role-pill,th,td,.article,.hero-art p){color:var(--text)}
html.light .user-chip{color:var(--text)!important}
html.light :is(.auth label,.profile-edit label,.edit-page label,footer){color:var(--muted)}
html.light .hero-art{background:linear-gradient(145deg,#fff,#dededa 65%);border-color:var(--line)}
html.light :is(input,textarea,select){background:#fff;color:var(--text)}
html.light :is(button,.button){background:#151515;color:#fff}
html.light :is(button,.button):hover{background:#333}
html.light :is(.secondary-button,.back-to-top,.avatar,.profile-avatar,.notice){background:#e8e8e5;color:var(--text);border-color:#ccc}
html.light .danger{background:#f6dada;color:#7a1f1f}
html.light .danger:hover{background:#efc4c4}
html.light :is(.scroll-progress span,.card:after,.activity-dot){background:#333}
html.light :is(input:focus,textarea:focus,select:focus){border-color:#555;box-shadow:0 0 0 3px #0001}
html.light :focus-visible{outline-color:#333}
html.light .card:hover{box-shadow:0 15px 35px #0002}
.sg-tools{position:fixed;left:16px;bottom:16px;display:flex;gap:10px;align-items:center;z-index:9}
/* Переключатель: Uiverse.io, автор andrew-demchenk0 */
.switch{font-size:17px;position:relative;display:inline-block;width:64px;height:34px;view-transition-name:sg-switch}
.switch input{opacity:0;width:0;height:0;margin:0;padding:0;border:0}
.slider{position:absolute;cursor:pointer;top:0;left:0;right:0;bottom:0;background-color:#73C0FC;transition:.4s;border-radius:30px}
.slider:before{position:absolute;content:"";height:30px;width:30px;border-radius:20px;left:2px;bottom:2px;z-index:2;background-color:#e8e8e8;transition:.4s}
.sun svg{position:absolute;top:6px;left:36px;z-index:1;width:24px;height:24px;animation:rotate 15s linear infinite}
.moon svg{fill:#73C0FC;position:absolute;top:5px;left:5px;z-index:1;width:24px;height:24px;animation:tilt 5s linear infinite}
@keyframes rotate{from{transform:rotate(0)}to{transform:rotate(360deg)}}
@keyframes tilt{0%,100%{transform:rotate(0)}25%{transform:rotate(-10deg)}75%{transform:rotate(10deg)}}
.input:checked+.slider{background-color:#183153}
.input:focus+.slider{box-shadow:0 0 1px #183153}
.input:focus-visible+.slider{outline:2px solid #73C0FC;outline-offset:3px}
.input:checked+.slider:before{transform:translateX(30px)}
/* Плавное перетекание всей страницы из одной темы в другую */
::view-transition-old(root),::view-transition-new(root){animation-duration:.6s;animation-timing-function:ease}
::view-transition-old(sg-switch){display:none}
::view-transition-new(sg-switch){animation:none}
/* Смена темы остаётся плавной, даже если в системе выключены анимации */
.switch .slider,.switch .slider:before{transition:.4s!important}
html.sg-fade *,html.sg-fade *::before,html.sg-fade *::after{transition:background-color .6s,color .6s,border-color .6s,fill .6s,transform .4s!important}
/* Переключатель и профиль в шапке */
.nav>.switch{margin-left:auto;flex:none}
.nav>.switch+.menu-toggle{margin-left:0!important}
.nav>.user-chip,.nav>.user-chip:hover{text-decoration:none;font-size:13px}
.sg-tabs>.switch{margin-right:8px}
/* Выезжающее меню */
.nav>nav{display:none}
html .nav .menu-toggle{display:block;margin-left:auto;background:transparent;color:var(--text);border:1px solid var(--line);border-radius:8px;width:44px;height:44px;padding:0;font-size:20px}
html .nav .menu-toggle:hover{background:var(--hover)}
.sg-shade{position:fixed;inset:0;background:#0009;z-index:29;opacity:0;visibility:hidden;transition:opacity .35s,visibility .35s!important}
.sg-shade.is-open{opacity:1;visibility:visible}
.sg-drawer{position:fixed;top:0;right:0;bottom:0;width:min(320px,85vw);z-index:30;display:flex;flex-direction:column;gap:4px;padding:18px;overflow-y:auto;background:var(--surface);border-left:1px solid var(--line);transform:translateX(100%);visibility:hidden;transition:transform .35s cubic-bezier(.22,.75,.25,1),visibility .35s!important}
.sg-drawer.is-open{transform:none;visibility:visible;box-shadow:-20px 0 50px #0005}
.sg-drawer a{font-size:15px;color:var(--muted);text-decoration:none;padding:12px 14px;border-radius:8px;border:0}
.sg-drawer a:hover,.sg-drawer a[aria-current]{background:var(--hover);color:var(--text)}
html .sg-drawer .sg-close{align-self:flex-end;background:transparent;color:var(--text);font-size:22px;padding:6px 12px}
</style>
<script>try{if(localStorage.getItem('sg-theme')==='light')document.documentElement.classList.add('light')}catch(e){}</script>"""

TOGGLE = """<label class="switch" title="Сменить тему">
<span class="sun"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="5" fill="#ffd43b"/>
<path stroke="#ffd43b" stroke-width="2" stroke-linecap="round" d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5"/></svg></span>
<span class="moon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 14.5A9 9 0 0 1 9.500 3a9 9 0 1 0 11.500 11.500z"/></svg></span>
<input type="checkbox" class="input" id="sg-theme" aria-label="Тёмная тема"><span class="slider"></span></label>
<script>(function(){
var box=document.getElementById('sg-theme'),root=document.documentElement;
box.checked=!root.classList.contains('light');
box.addEventListener('change',function(){
  function apply(){
    root.classList.toggle('light',!box.checked);
    try{localStorage.setItem('sg-theme',box.checked?'dark':'light')}catch(e){}
  }
  if(document.startViewTransition){document.startViewTransition(apply);return}
  root.classList.add('sg-fade');void root.offsetWidth;apply();
  setTimeout(function(){root.classList.remove('sg-fade')},700);
});
})();
(function(){
var bar=document.querySelector('.nav'),menu=bar&&bar.querySelector('nav');
if(!menu)return;
var btn=bar.querySelector('.menu-toggle');
if(!btn){btn=document.createElement('button');btn.type='button';btn.className='menu-toggle';bar.appendChild(btn)}
btn.textContent='☰';btn.setAttribute('aria-label','Открыть меню');
bar.appendChild(btn);
var chip=menu.querySelector('.user-chip');
if(chip)bar.appendChild(chip);          /* профиль встаёт правее трёх полосок */
var shade=document.createElement('div');shade.className='sg-shade';
var close=document.createElement('button');close.type='button';close.className='sg-close';close.textContent='✕';close.setAttribute('aria-label','Закрыть меню');
menu.className='sg-drawer';menu.removeAttribute('id');menu.insertBefore(close,menu.firstChild);
document.body.appendChild(shade);document.body.appendChild(menu);
menu.querySelectorAll('a').forEach(function(a){if(a.pathname===location.pathname)a.setAttribute('aria-current','page')});
function set(open){menu.classList.toggle('is-open',open);shade.classList.toggle('is-open',open);btn.setAttribute('aria-expanded',open)}
document.addEventListener('click',function(e){
  if(btn.contains(e.target)){e.stopPropagation();set(true)}
  else if(shade===e.target||close===e.target)set(false);
},true);
document.addEventListener('keydown',function(e){if(e.key==='Escape')set(false)});
})();
(function(){
var sw=document.querySelector('.sg-tools .switch'),bar=document.querySelector('.nav'),tabs=document.querySelector('.sg-tabs');
if(!sw)return;
if(bar)bar.insertBefore(sw,bar.querySelector('.menu-toggle'));
else if(tabs)tabs.insertBefore(sw,tabs.firstChild);
})();</script>"""

PAGE = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{{ title }}</title>
{% if css %}<link rel="stylesheet" href="{{ url_for('static', filename=css) }}">{% endif %}
<style>body{margin:0;background:var(--bg,#0b0b0c);color:var(--text,#f2f2f2);font-family:Manrope,Arial,sans-serif}
.sg-page{max-width:900px;margin:auto;padding:28px 18px 110px}
.sg-tabs{display:flex;flex-wrap:wrap;gap:8px}
.sg-tabs a{color:var(--muted,#999);text-decoration:none;font-size:13px;padding:9px 15px;border:1px solid var(--line,#292929);border-radius:30px}
.sg-tabs a:hover,.sg-tabs a[aria-current]{background:var(--text,#f2f2f2);color:var(--bg,#0b0b0c)}
.sg-page h1{font-size:44px;letter-spacing:-2px;margin:32px 0 20px}
.sg-page form{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;align-items:end;margin:0 0 14px;padding:20px;background:var(--surface,#151515);border:1px solid var(--line,#292929);border-radius:8px}
.sg-page form:target{border-color:#73C0FC;box-shadow:0 0 0 2px #73C0FC}
.sg-page label{display:grid;gap:6px;font-size:12px;color:var(--muted,#999)}
.sg-page textarea,.sg-page input,.sg-page select{width:100%;box-sizing:border-box;padding:12px;font:inherit;font-size:14px;background:var(--bg,#0b0b0c);color:var(--text,#f2f2f2);border:1px solid var(--line,#292929);border-radius:6px}
.sg-page form button{padding:13px;border-radius:6px;cursor:pointer}</style></head><body><div class="sg-page">
<div class="sg-tabs"><a href="{{ url_for('index') }}">← На главную</a>
{% if admin %}<a href="{{ url_for('admin') }}">Админ-панель</a>
{% for key, t in tables.items() %}<a href="{{ url_for('manage', table=key) }}" {% if request.view_args.get('table') == key %}aria-current="page"{% endif %}>{{ t[0] }}</a>{% endfor %}{% endif %}
<a href="{{ url_for('password') }}" {% if request.endpoint == 'password' %}aria-current="page"{% endif %}>Сменить пароль</a></div>
<h1>{{ title }}</h1>
{% for category, message in get_flashed_messages(with_categories=true) %}<p class="notice {{ category }}">{{ message }}</p>{% endfor %}
"""

MANAGE = PAGE + """
{% for row in rows + [none] %}
{% if not row %}<h2>Добавить</h2>{% endif %}
<form method="post" {% if row %}id="r{{ row['id'] }}"{% endif %}>
<input type="hidden" name="id" value="{{ row['id'] if row else '' }}">
{% set src = draft if draft and draft['id'] == (row['id']|string if row else '') else row %}
{% for name, label, kind in fields %}<label>{{ label }}
{% if kind == 'weekday' %}<select name="{{ name }}">{% for d in days %}
<option {% if src and src[name] == d %}selected{% endif %}>{{ d }}</option>{% endfor %}</select>
{% elif kind == 'group' %}<select name="{{ name }}"><option value="">Для всех</option>
{% for g in groups %}<option {% if src and src[name] == g %}selected{% endif %}>{{ g }}</option>{% endfor %}</select>
{% elif kind == 'textarea' %}<textarea name="{{ name }}" rows="3" required>{{ src[name] if src else '' }}</textarea>
{% else %}<input type="{{ kind }}" name="{{ name }}" value="{{ src[name] if src else '' }}"
 {% if name not in optional %}required{% endif %} {% if kind == 'number' %}min="1" max="10"{% endif %}>{% endif %}
</label>{% endfor %}
<button name="do" value="save">{{ 'Сохранить' if row else 'Добавить' }}</button>
{% if row %}<button name="do" value="delete" formnovalidate onclick="return confirm('Удалить запись?')">Удалить</button>{% endif %}
</form>{% endfor %}</div></body></html>"""

PASSWORD = PAGE + """<form method="post">
<label>Текущий пароль<input type="password" name="old" required></label>
<label>Новый пароль (от 8 символов)<input type="password" name="new" minlength="8" required></label>
<button>Сохранить пароль</button></form></div></body></html>"""


def find_problem(con, table, item_id, data):
    """Возвращает текст ошибки, если запись нельзя сохранить."""
    others = "CAST(id AS TEXT)<>?"
    if table == "study_groups":
        for row in con.execute(f"SELECT name FROM study_groups WHERE {others}", (item_id,)):
            if row["name"].casefold() == data["name"].casefold():
                return f"группа {row['name']} уже есть."
    if table == "schedule":
        busy = con.execute(f"""SELECT * FROM schedule WHERE weekday=? AND CAST(lesson_number AS TEXT)=? AND {others}""",
                           (data["weekday"], data["lesson_number"], item_id)).fetchall()
        when = f"{data['weekday']}, {data['lesson_number']}-я пара"
        for row in busy:
            group = row["group_name"] or ""
            if not group or not data["group_name"] or group == data["group_name"]:
                return f"{when}: у группы {group or data['group_name'] or '(все)'} это время занято ({row['subject']})."
            if data["room"] and (row["room"] or "").strip().casefold() == data["room"].casefold():
                return f"{when}: кабинет {data['room']} занят группой {group} ({row['subject']})."
    return ""


def setup(app, db, current_user, login_required, admin_required, log_action):
    # style.css может лежать и в static/, и в static/css/ — ищем его сами
    @app.context_processor
    def find_css():
        root = Path(app.static_folder)
        found = sorted(root.rglob("style.css")) or sorted(root.rglob("*.css"))
        return {"css": found[0].relative_to(root).as_posix() if found else None}

    def is_admin():
        user = current_user()
        return bool(user and user["role"] == "admin")

    @app.before_request
    def check_csrf():
        if request.method == "POST":
            token = session.get("csrf")
            if not token or not secrets.compare_digest(request.form.get("csrf", "").encode(), token.encode()):
                abort(400, "Форма устарела. Обновите страницу и попробуйте снова.")

    @app.after_request
    def decorate(response):
        if response.mimetype != "text/html" or response.direct_passthrough:
            return response
        html = response.get_data(as_text=True)
        if "</body>" not in html:
            return response
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        field = f'<input type="hidden" name="csrf" value="{session["csrf"]}">'
        html = re.sub(r"<form\b[^>]*method\s*=\s*[\"']?post\b[^>]*>",
                      lambda m: m.group(0) + field, html, flags=re.I)
        links = ""
        if is_admin():
            links = f'<a class="button" href="{url_for("manage", table="teachers")}">Управление</a>'
        elif session.get("user_id"):
            links = f'<a class="button" href="{url_for("password")}">Сменить пароль</a>'
        html = html.replace("</head>", HEAD + "</head>", 1)
        html = html.replace("</body>", f'<div class="sg-tools">{links}{TOGGLE}</div></body>', 1)
        response.set_data(html)
        return response

    @app.route("/manage/<table>", methods=["GET", "POST"])
    @admin_required
    def manage(table):
        if table not in TABLES:
            abort(404)
        title, fields = TABLES[table]
        names = [f[0] for f in fields]
        if request.method == "POST":
            item_id = request.form.get("id", "")
            values = [request.form.get(n, "").strip() for n in names]
            data = dict(zip(names, values))
            if request.form.get("do") == "delete":
                if table == "study_groups":
                    with db() as con:
                        used = con.execute("""SELECT COUNT(*) FROM schedule WHERE group_name=
                            (SELECT name FROM study_groups WHERE id=?)""", (item_id,)).fetchone()[0]
                    if used:
                        flash(f"Нельзя удалить: у группы есть пары ({used}). Сначала удалите или переназначьте их.", "error")
                        return redirect(url_for("manage", table=table))
                with db() as con:
                    con.execute(f"DELETE FROM {table} WHERE id=?", (item_id,))
                log_action(f"Удалил запись: {title}")
                flash("Запись удалена.", "success")
            elif any(not v and n not in OPTIONAL for n, v in zip(names, values)):
                flash("Заполните обязательные поля.", "error")
            else:
                with db() as con:
                    problem = find_problem(con, table, item_id, data)
                if problem:
                    session["draft"] = dict(data, id=item_id, table=table)
                    flash("Не сохранено. " + problem, "error")
                    return redirect(url_for("manage", table=table))
                with db() as con:
                    if table == "study_groups" and item_id:  # переименование меняет группу и в парах
                        con.execute("""UPDATE schedule SET group_name=? WHERE group_name=
                            (SELECT name FROM study_groups WHERE id=?)""", (data["name"], item_id))
                    if item_id:
                        pairs = ",".join(f"{n}=?" for n in names)
                        con.execute(f"UPDATE {table} SET {pairs} WHERE id=?", values + [item_id])
                    else:
                        marks = ",".join("?" * len(names))
                        con.execute(f"INSERT INTO {table}({','.join(names)}) VALUES({marks})", values)
                log_action(f"Сохранил запись: {title}")
                flash("Сохранено.", "success")
            return redirect(url_for("manage", table=table))
        with db() as con:
            rows = con.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()
        draft = session.pop("draft", None)
        if draft and draft["table"] != table:
            draft = None
        groups = []
        if table == "schedule":
            with db() as con:
                groups = [r["name"] for r in con.execute("SELECT name FROM study_groups ORDER BY name")]
        return render_template_string(MANAGE, draft=draft, groups=groups, title=title, fields=fields, rows=rows, days=DAYS,
                                      optional=OPTIONAL, tables=TABLES, admin=True)

    @app.route("/password", methods=["GET", "POST"])
    @login_required
    def password():
        if request.method == "POST":
            new = request.form.get("new", "")
            with db() as con:
                user = con.execute("SELECT password_hash FROM users WHERE id=?",
                                   (session["user_id"],)).fetchone()
            if not check_password_hash(user["password_hash"], request.form.get("old", "")):
                flash("Текущий пароль неверный.", "error")
            elif len(new) < 8:
                flash("Новый пароль должен быть не короче 8 символов.", "error")
            else:
                with db() as con:
                    con.execute("UPDATE users SET password_hash=? WHERE id=?",
                                (generate_password_hash(new), session["user_id"]))
                log_action("Сменил пароль")
                flash("Пароль изменён.", "success")
            return redirect(url_for("password"))
        return render_template_string(PASSWORD, title="Смена пароля", tables=TABLES, admin=is_admin())
