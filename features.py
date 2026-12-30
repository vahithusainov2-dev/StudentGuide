"""Поиск по всему сайту, вопросы администратору и группы в расписании."""
import sqlite3
from flask import flash, redirect, render_template, request, session, url_for

# таблица: (раздел, столбцы для поиска, заголовок, текст, страница)
SEARCH = [("sections", ("title", "content", "category"), "Материалы", "title", "content", "index"),
          ("teachers", ("full_name", "position", "department"), "Преподаватели", "full_name", "position", "teachers"),
          ("specialties", ("title", "code", "description"), "Специальности", "title", "description", "specialties"),
          ("events", ("title", "description"), "События", "title", "description", "events"),
          ("faqs", ("question", "answer"), "FAQ", "question", "answer", "faq")]


def setup(app, db, current_user, login_required, log_action):
    ready = []

    @app.before_request
    def prepare():
        """При первом запросе добавляет в базу то, чего там ещё нет."""
        if ready:
            return
        with db() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS questions(id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL, text TEXT NOT NULL, answer TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
            con.execute("""CREATE TABLE IF NOT EXISTS announcements(id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL, text TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
            con.execute("""CREATE TABLE IF NOT EXISTS bells(id INTEGER PRIMARY KEY AUTOINCREMENT,
                lesson_number INTEGER NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL)""")
            columns = [r[1] for r in con.execute("PRAGMA table_info(schedule)")]
            if columns and "group_name" not in columns:
                con.execute("ALTER TABLE schedule ADD COLUMN group_name TEXT DEFAULT ''")
            con.execute("CREATE TABLE IF NOT EXISTS study_groups(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL)")
            if columns:
                # группы из уже добавленных пар переносим в справочник
                con.execute("""INSERT INTO study_groups(name) SELECT DISTINCT group_name FROM schedule
                    WHERE group_name<>'' AND group_name NOT IN (SELECT name FROM study_groups)""")
                ready.append(True)

    @app.context_processor
    def home_data():
        if request.endpoint != "index":
            return {}
        with db() as con:
            def read(sql):
                return [dict(r) for r in con.execute(sql)]
            return {"announcements": read("SELECT * FROM announcements ORDER BY id DESC LIMIT 5"),
                    "bells": read("SELECT * FROM bells ORDER BY lesson_number"),
                    "lessons": read("SELECT * FROM schedule ORDER BY lesson_number")}

    @app.route("/bells")
    def bells():
        with db() as con:
            rows = con.execute("SELECT * FROM bells ORDER BY lesson_number").fetchall()
        return render_template("bells.html", rows=rows)

    @app.route("/search")
    def search():
        q = request.args.get("q", "").strip()
        results = []
        if q:
            with db() as con:
                for table, cols, label, head, text, page in SEARCH:
                    where = " OR ".join(f"{c} LIKE ?" for c in cols)
                    for row in con.execute(f"SELECT * FROM {table} WHERE {where}", [f"%{q}%"] * len(cols)):
                        link = url_for("section", section_id=row["id"]) if table == "sections" else url_for(page)
                        results.append((label, row[head], row[text], link))
        return render_template("search.html", q=q, results=results)

    @app.route("/questions", methods=["GET", "POST"])
    @login_required
    def questions():
        user = current_user()
        admin = user["role"] == "admin"
        if request.method == "POST":
            text = request.form.get("text", "").strip()
            if not 3 <= len(text) <= 1000:
                flash("Напишите от 3 до 1000 символов.", "error")
            else:
                with db() as con:
                    if admin:
                        con.execute("UPDATE questions SET answer=? WHERE id=?", (text, request.form.get("id")))
                        flash("Ответ сохранён.", "success")
                    else:
                        con.execute("INSERT INTO questions(user_id,text) VALUES(?,?)", (user["id"], text))
                        flash("Вопрос отправлен.", "success")
                if admin:  # пишем в журнал после закрытия транзакции, иначе база занята
                    log_action("Ответил на вопрос")
            return redirect(url_for("questions"))
        with db() as con:
            rows = con.execute("""SELECT q.*, u.display_name AS author FROM questions q
                JOIN users u ON u.id=q.user_id WHERE ? OR q.user_id=? ORDER BY q.id DESC""",
                (admin, user["id"])).fetchall()
        return render_template("questions.html", rows=rows, admin=admin)
