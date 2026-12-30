from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
from pathlib import Path
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash
import re
import os
from extras import setup
from features import setup as setup_features

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "database.db"
app = Flask(__name__)
app.secret_key = os.environ.get("STUDENT_GUIDE_SECRET", "student-guide-local-dev-key-change-before-deployment")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    # Обычный LIKE в SQLite различает регистр русских букв, поэтому заменяем его.
    con.create_function("like", 2, lambda pattern, value:
        pattern.strip("%").casefold() in str(value or "").casefold())
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS activity_log(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            actor_name TEXT NOT NULL,
            action TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS sections(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS contacts(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            value TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS faqs(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL,
            answer TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS events(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            event_date TEXT NOT NULL,
            description TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS teachers(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            position TEXT NOT NULL,
            department TEXT NOT NULL,
            email TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS specialties(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            code TEXT DEFAULT '',
            description TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS schedule(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            weekday TEXT NOT NULL,
            lesson_number INTEGER NOT NULL,
            subject TEXT NOT NULL,
            teacher TEXT DEFAULT '',
            room TEXT DEFAULT '',
            start_time TEXT DEFAULT '',
            end_time TEXT DEFAULT ''
        );
        """)
        # Миграция старой базы: добавляем отдельное отображаемое имя без потери аккаунтов.
        user_columns = [row[1] for row in con.execute("PRAGMA table_info(users)").fetchall()]
        if "display_name" not in user_columns:
            con.execute("ALTER TABLE users ADD COLUMN display_name TEXT NOT NULL DEFAULT ''")
            con.execute("UPDATE users SET display_name=full_name WHERE display_name='' OR display_name IS NULL")
        if not con.execute("SELECT id FROM users WHERE role='admin' LIMIT 1").fetchone():
            con.execute("INSERT INTO users(full_name,display_name,email,password_hash,role) VALUES(?,?,?,?,?)",
                ("Администратор", "Администратор", "admin@studentguide.local",
                 generate_password_hash("admin123"), "admin"))
        if not con.execute("SELECT id FROM sections LIMIT 1").fetchone():
            con.executemany("INSERT INTO sections(title,category,content) VALUES(?,?,?)", [
                ("Добро пожаловать", "Общее", "Student Guide — учебный справочник, который помогает первокурснику ориентироваться в колледже. Здесь собраны полезные материалы, ответы на частые вопросы и информация для студентов."),
                ("Учебный процесс", "Обучение", "Следите за объявлениями преподавателей и уточняйте изменения расписания у куратора. При возникновении вопросов обращайтесь в соответствующее подразделение колледжа."),
                ("Правила студента", "Обучение", "Соблюдайте правила внутреннего распорядка, бережно относитесь к имуществу колледжа и своевременно выполняйте учебные задания."),
                ("Студенческая жизнь", "Студентам", "Участвуйте в мероприятиях, проектах и активности колледжа. Информацию о предстоящих событиях смотрите в разделе «События».")
            ])
        if not con.execute("SELECT id FROM contacts LIMIT 1").fetchone():
            con.executemany("INSERT INTO contacts(title,value) VALUES(?,?)", [
                ("Адрес", "Укажите подтверждённый адрес колледжа"),
                ("Телефон", "Укажите официальный телефон"),
                ("Электронная почта", "Укажите официальный e-mail")
            ])
        if not con.execute("SELECT id FROM faqs LIMIT 1").fetchone():
            con.executemany("INSERT INTO faqs(question,answer) VALUES(?,?)", [
                ("Где узнать расписание?", "Проверяйте актуальное расписание в официальных источниках колледжа или уточняйте его у куратора."),
                ("К кому обращаться с вопросами?", "В первую очередь обратитесь к куратору группы или в соответствующее подразделение колледжа."),
                ("Что делать, если пропустил занятие?", "Уточните у преподавателя порядок отработки и самостоятельно получите материал пропущенного занятия.")
            ])

def current_user():
    if not session.get("user_id"):
        return None
    with db() as con:
        return con.execute("SELECT id,full_name,display_name,email,role,created_at FROM users WHERE id=?",
                           (session["user_id"],)).fetchone()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Сначала войдите в аккаунт.", "error")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or user["role"] != "admin":
            flash("Доступ разрешён только администратору.", "error")
            return redirect(url_for("index"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_user():
    return {"current_user": current_user()}

def log_action(action):
    user = current_user()
    if user:
        with db() as con:
            con.execute("INSERT INTO activity_log(user_id,actor_name,action) VALUES(?,?,?)",
                        (user["id"], user["display_name"] or user["full_name"], action))

@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    with db() as con:
        if q:
            sections = con.execute("""SELECT * FROM sections
                WHERE title LIKE ? OR content LIKE ? OR category LIKE ?
                ORDER BY id DESC""", (f"%{q}%", f"%{q}%", f"%{q}%")).fetchall()
        else:
            sections = con.execute("SELECT * FROM sections ORDER BY id DESC").fetchall()
        events = con.execute("SELECT * FROM events ORDER BY event_date LIMIT 3").fetchall()
    return render_template("index.html", sections=sections, events=events, q=q)

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/section/<int:section_id>")
def section(section_id):
    with db() as con:
        item = con.execute("SELECT * FROM sections WHERE id=?", (section_id,)).fetchone()
    if not item:
        return render_template("404.html"), 404
    return render_template("section.html", item=item)

@app.route("/specialties")
def specialties():
    with db() as con:
        rows = con.execute("SELECT * FROM specialties ORDER BY title").fetchall()
    return render_template("specialties.html", rows=rows)

@app.route("/teachers")
def teachers():
    with db() as con:
        rows = con.execute("SELECT * FROM teachers ORDER BY full_name").fetchall()
    return render_template("teachers.html", rows=rows)

@app.route("/schedule")
def schedule():
    with db() as con:
        rows = con.execute("""SELECT * FROM schedule
            ORDER BY CASE weekday WHEN 'Понедельник' THEN 1 WHEN 'Вторник' THEN 2
            WHEN 'Среда' THEN 3 WHEN 'Четверг' THEN 4 WHEN 'Пятница' THEN 5
            WHEN 'Суббота' THEN 6 ELSE 7 END, lesson_number""").fetchall()
    return render_template("schedule.html", rows=rows)

@app.route("/events")
def events():
    with db() as con:
        rows = con.execute("SELECT * FROM events ORDER BY event_date").fetchall()
    return render_template("events.html", rows=rows)

@app.route("/faq")
def faq():
    with db() as con:
        rows = con.execute("SELECT * FROM faqs ORDER BY id").fetchall()
    return render_template("faq.html", rows=rows)

@app.route("/contacts")
def contacts():
    with db() as con:
        rows = con.execute("SELECT * FROM contacts ORDER BY id").fetchall()
    return render_template("contacts.html", rows=rows)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        if len(full_name) < 2:
            flash("Введите имя и фамилию.", "error")
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            flash("Введите корректный e-mail.", "error")
        elif len(password) < 8:
            flash("Пароль должен содержать не менее 8 символов.", "error")
        elif password != confirm:
            flash("Пароли не совпадают.", "error")
        else:
            try:
                with db() as con:
                    cur = con.execute("INSERT INTO users(full_name,display_name,email,password_hash,role) VALUES(?,?,?,?,?)",
                        (full_name, full_name, email, generate_password_hash(password), "student"))
                    session["user_id"] = cur.lastrowid
                flash("Регистрация прошла успешно. Добро пожаловать!", "success")
                return redirect(url_for("profile"))
            except sqlite3.IntegrityError:
                flash("Пользователь с таким e-mail уже зарегистрирован.", "error")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            log_action("Вход в систему")
            flash("Вы успешно вошли.", "success")
            return redirect(url_for("admin" if user["role"] == "admin" else "profile"))
        flash("Неверный e-mail или пароль.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("Вы вышли из аккаунта.", "success")
    return redirect(url_for("index"))

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        nickname = request.form.get("display_name", "").strip()
        if not 2 <= len(nickname) <= 30:
            flash("Ник должен содержать от 2 до 30 символов.", "error")
        else:
            with db() as con:
                con.execute("UPDATE users SET display_name=? WHERE id=?", (nickname, session["user_id"]))
            log_action("Изменил отображаемое имя на «" + nickname + "»")
            flash("Отображаемое имя обновлено.", "success")
            return redirect(url_for("profile"))
    return render_template("profile.html", user=current_user())

@app.route("/admin")
@admin_required
def admin():
    with db() as con:
        sections = con.execute("SELECT * FROM sections ORDER BY id DESC").fetchall()
        users = con.execute("SELECT id,full_name,display_name,email,role,created_at FROM users ORDER BY id DESC").fetchall()
        logs = con.execute("SELECT actor_name,action,created_at FROM activity_log ORDER BY id DESC LIMIT 12").fetchall()
        events_list = con.execute("SELECT * FROM events ORDER BY event_date").fetchall()
        faqs_list = con.execute("SELECT * FROM faqs ORDER BY id DESC").fetchall()
        counts = {
            "sections": con.execute("SELECT COUNT(*) FROM sections").fetchone()[0],
            "users": con.execute("SELECT COUNT(*) FROM users").fetchone()[0],
            "events": con.execute("SELECT COUNT(*) FROM events").fetchone()[0],
            "faqs": con.execute("SELECT COUNT(*) FROM faqs").fetchone()[0],
            "teachers": con.execute("SELECT COUNT(*) FROM teachers").fetchone()[0],
            "specialties": con.execute("SELECT COUNT(*) FROM specialties").fetchone()[0]
        }
    return render_template("admin.html", sections=sections, users=users, counts=counts, logs=logs, events=events_list, faqs=faqs_list)

@app.post("/admin/section/add")
@admin_required
def add_section():
    title = request.form.get("title", "").strip()
    category = request.form.get("category", "Общее").strip()
    content = request.form.get("content", "").strip()
    if title and content:
        with db() as con:
            con.execute("INSERT INTO sections(title,category,content) VALUES(?,?,?)",
                        (title, category or "Общее", content))
        log_action("Опубликовал материал: " + title)
        flash("Материал опубликован.", "success")
    else:
        flash("Заполните название и текст.", "error")
    return redirect(url_for("admin"))

@app.post("/admin/section/delete/<int:item_id>")
@admin_required
def delete_section(item_id):
    with db() as con:
        con.execute("DELETE FROM sections WHERE id=?", (item_id,))
    log_action("Удалил материал №" + str(item_id))
    flash("Материал удалён.", "success")
    return redirect(url_for("admin"))

@app.post("/admin/faq/add")
@admin_required
def add_faq():
    question = request.form.get("question", "").strip()
    answer = request.form.get("answer", "").strip()
    if question and answer:
        with db() as con:
            con.execute("INSERT INTO faqs(question,answer) VALUES(?,?)", (question, answer))
        log_action("Добавил вопрос FAQ")
        flash("Вопрос добавлен.", "success")
    return redirect(url_for("admin"))

@app.post("/admin/event/add")
@admin_required
def add_event():
    title = request.form.get("title", "").strip()
    date = request.form.get("event_date", "").strip()
    description = request.form.get("description", "").strip()
    if title and date and description:
        with db() as con:
            con.execute("INSERT INTO events(title,event_date,description) VALUES(?,?,?)",
                        (title, date, description))
        log_action("Добавил событие: " + title)
        flash("Событие добавлено.", "success")
    else:
        flash("Заполните все поля события.", "error")
    return redirect(url_for("admin"))

@app.post("/admin/user/role/<int:user_id>")
@admin_required
def change_role(user_id):
    role = request.form.get("role")
    if role in ("student", "admin") and user_id != session.get("user_id"):
        with db() as con:
            con.execute("UPDATE users SET role=? WHERE id=?", (role, user_id))
        log_action("Изменил роль пользователя №" + str(user_id) + " на " + role)
        flash("Роль пользователя обновлена.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/section/edit/<int:item_id>", methods=["GET", "POST"])
@admin_required
def edit_section(item_id):
    with db() as con:
        item = con.execute("SELECT * FROM sections WHERE id=?", (item_id,)).fetchone()
        if not item:
            return render_template("404.html"), 404
        if request.method == "POST":
            title = request.form.get("title", "").strip()
            category = request.form.get("category", "Общее").strip()
            content = request.form.get("content", "").strip()
            if title and content:
                con.execute("UPDATE sections SET title=?,category=?,content=? WHERE id=?",
                            (title, category or "Общее", content, item_id))
                updated_title = title
            else:
                updated_title = None
        else:
            updated_title = None
    if request.method == "POST" and updated_title:
        log_action("Отредактировал материал: " + updated_title)
        flash("Материал обновлён.", "success")
        return redirect(url_for("admin"))
    if request.method == "POST":
        flash("Заполните название и текст.", "error")
    return render_template("edit_section.html", item=item)

@app.post("/admin/event/delete/<int:item_id>")
@admin_required
def delete_event(item_id):
    with db() as con:
        con.execute("DELETE FROM events WHERE id=?", (item_id,))
    log_action("Удалил событие №" + str(item_id))
    flash("Событие удалено.", "success")
    return redirect(url_for("admin"))

@app.post("/admin/faq/delete/<int:item_id>")
@admin_required
def delete_faq(item_id):
    with db() as con:
        con.execute("DELETE FROM faqs WHERE id=?", (item_id,))
    log_action("Удалил вопрос FAQ №" + str(item_id))
    flash("Вопрос FAQ удалён.", "success")
    return redirect(url_for("admin"))

setup(app, db, current_user, login_required, admin_required, log_action)

setup_features(app, db, current_user, login_required, log_action)

@app.errorhandler(404)
def not_found(_):
    return render_template("404.html"), 404

if __name__ == "__main__":
    init_db()
    app.run(debug=False)
