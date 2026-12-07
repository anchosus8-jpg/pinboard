import re
import sqlite3
from pathlib import Path

from flask import Flask, render_template, request, jsonify

app = Flask(__name__)
DB_NAME = Path(__file__).with_name("database.db")

SAMPLE_PINS = [
    ("Тёплый минимализм", "Уютный интерьер с мягким светом и натуральными текстурами", "https://picsum.photos/id/1015/500/750", "Интерьер", "tall"),
    ("Светлая гостиная", "Скандинавский стиль и спокойная палитра", "https://picsum.photos/id/1080/500/380", "Интерьер", "short"),
    ("Утренний ритуал", "Керамика и эстетика спокойного утра", "https://picsum.photos/id/1060/500/420", "Эстетика", "medium"),
    ("Горный туман", "Атмосферный пейзаж для вдохновения", "https://picsum.photos/id/1025/500/680", "Природа", "tall"),
    ("Рабочее пространство", "Минималистичный стол для продуктивной работы", "https://picsum.photos/id/180/500/440", "Дизайн", "medium"),
    ("Терракотовые арки", "Архитектурная геометрия и игра теней", "https://picsum.photos/id/1043/500/720", "Архитектура", "tall"),
    ("Керамика и формы", "Современное предметное искусство", "https://picsum.photos/id/1069/500/360", "Искусство", "short"),
    ("Лесная тропа", "Тишина хвойного леса на рассвете", "https://picsum.photos/id/1018/500/620", "Природа", "tall"),
    ("Студийный свет", "Композиция и контраст в кадре", "https://picsum.photos/id/1022/500/460", "Дизайн", "medium"),
    ("Геометрия фасада", "Лаконичные линии современной архитектуры", "https://picsum.photos/id/1036/500/390", "Архитектура", "short"),
    ("Вечерний уют", "Мягкий свет и детали домашнего быта", "https://picsum.photos/id/1047/500/650", "Интерьер", "tall"),
    ("Арт-объект", "Эксперимент с формой и фактурой", "https://picsum.photos/id/1050/500/450", "Искусство", "medium"),
    ("Свет и тень", "Минималистичная визуальная композиция", "https://picsum.photos/id/1056/500/580", "Эстетика", "medium"),
    ("Открытый горизонт", "Просторы и чистые линии пейзажа", "https://picsum.photos/id/1067/500/370", "Природа", "short"),
    ("Пространство идей", "Подборка референсов для проекта", "https://picsum.photos/id/1074/500/640", "Дизайн", "tall")
]

def init_db():
    """Инициализация базы данных SQLite и наполнение карточек."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS pins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            image_url TEXT NOT NULL,
            tag TEXT NOT NULL,
            height_class TEXT DEFAULT 'medium'
        )
    ''')
    cursor.execute("SELECT COUNT(*) FROM pins")
    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            "INSERT INTO pins (title, description, image_url, tag, height_class) VALUES (?, ?, ?, ?, ?)",
            SAMPLE_PINS
        )
    conn.commit()
    conn.close()

def get_pins(search_query=None):
    """Получение пинов с регистронезависимым поиском по русскому тексту."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute("SELECT id, title, description, image_url, tag, height_class FROM pins ORDER BY id")
    rows = cursor.fetchall()
    conn.close()

    pins = [
        {
            "id": row[0],
            "title": row[1],
            "description": row[2],
            "image_url": row[3],
            "tag": row[4],
            "height_class": row[5]
        }
        for row in rows
    ]

    query = (search_query or "").strip().lstrip("#").strip().casefold()
    if not query:
        return pins

    return [
        pin for pin in pins
        if any(query in (pin[field] or "").casefold() for field in ("title", "description", "tag"))
    ]

def valid_email(value):
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value) is not None

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not username or len(username) > 50:
            error = "Укажите имя длиной не более 50 символов."
        elif not valid_email(email):
            error = "Введите корректный адрес электронной почты."
        elif len(password) < 8:
            error = "Пароль должен содержать не менее 8 символов."
        elif request.form.get("demo_ack") != "on":
            error = "Подтвердите, что понимаете ограничения демоверсии."
        else:
            error = None

        message = None if error else "Регистрация пока не подключена: аккаунт не создан, данные не сохранены."
        return render_template(
            "register.html",
            error=error,
            message=message,
            username=username,
            email=email,
        )
    return render_template("register.html", error=None, message=None, username="", email="")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        error = None
        if not valid_email(email):
            error = "Введите корректный адрес электронной почты."
        elif not password:
            error = "Введите пароль."

        message = None if error else "Вход пока не подключён: в демоверсии нет учётных записей."
        return render_template("login.html", error=error, message=message, email=email)
    return render_template("login.html", error=None, message=None, email="")

@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    error = None
    message = None
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        if not valid_email(email):
            error = "Введите корректный адрес электронной почты."
        else:
            message = "Восстановление пароля пока не подключено: письмо не отправлено."
    return render_template("forgot_password.html", error=error, message=message, email=email)

@app.route("/api/pins")
def api_pins():
    query = request.args.get("q", "").strip()
    pins = get_pins(query)
    return jsonify(pins)

if __name__ == "__main__":
    init_db()
    app.run(port=5000)
