import sqlite3
from flask import Flask, render_template, request, jsonify, redirect, url_for

app = Flask(__name__)
DB_NAME = "database.db"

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
    """Получение списка пинов из БД с опциональной фильтрацией."""
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    if search_query:
        query = "%" + search_query.lower() + "%"
        cursor.execute(
            "SELECT id, title, description, image_url, tag, height_class FROM pins WHERE LOWER(title) LIKE ? OR LOWER(tag) LIKE ?",
            (query, query)
        )
    else:
        cursor.execute("SELECT id, title, description, image_url, tag, height_class FROM pins")
    
    rows = cursor.fetchall()
    conn.close()
    
    return [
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

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        return redirect(url_for("index"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        return redirect(url_for("index"))
    return render_template("login.html")

@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    return render_template("forgot_password.html")

@app.route("/api/pins")
def api_pins():
    query = request.args.get("q", "").strip()
    pins = get_pins(query)
    return jsonify(pins)

if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)
