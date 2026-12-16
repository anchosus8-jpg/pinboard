import json
import os
import re
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

from flask import Flask, jsonify, render_template, request


def get_database_path() -> Path:
    if os.environ.get("VERCEL") == "1":
        return Path(tempfile.gettempdir()) / "pinboard.db"
    return Path(__file__).with_name("database.db")


app = Flask(__name__)
DB_NAME = get_database_path()
PIN_CATALOG_PATH = Path(__file__).parent / "data" / "pins.json"
PIN_CATALOG: list[dict[str, str]] = json.loads(
    PIN_CATALOG_PATH.read_text(encoding="utf-8")
)
PIN_COLUMNS = (
    "title",
    "description",
    "image_url",
    "tag",
    "height_class",
    "source_title",
    "creator",
    "license",
    "license_url",
    "source_url",
)


def ensure_pin_schema(cursor: sqlite3.Cursor) -> None:
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS pins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT,
            image_url TEXT NOT NULL,
            tag TEXT NOT NULL,
            height_class TEXT DEFAULT 'medium',
            source_title TEXT NOT NULL DEFAULT '',
            creator TEXT NOT NULL DEFAULT '',
            license TEXT NOT NULL DEFAULT '',
            license_url TEXT NOT NULL DEFAULT '',
            source_url TEXT NOT NULL DEFAULT ''
        )
        """
    )
    existing_columns = {
        row[1] for row in cursor.execute("PRAGMA table_info(pins)").fetchall()
    }
    for column in PIN_COLUMNS[5:]:
        if column not in existing_columns:
            cursor.execute(
                f"ALTER TABLE pins ADD COLUMN {column} TEXT NOT NULL DEFAULT ''"
            )
    cursor.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_pins_image_url ON pins (image_url)"
    )


def seed_pin_catalog(cursor: sqlite3.Cursor) -> None:
    cursor.execute("DELETE FROM pins WHERE image_url LIKE 'https://picsum.photos/id/%'")
    source_urls = [pin["source_url"] for pin in PIN_CATALOG]
    placeholders = ", ".join("?" for _ in source_urls)
    cursor.execute(
        f"DELETE FROM pins WHERE source_url NOT IN ({placeholders})",
        source_urls,
    )
    for pin in PIN_CATALOG:
        cursor.execute(
            "UPDATE pins SET image_url = ? WHERE source_url = ? AND image_url != ?",
            (pin["image_url"], pin["source_url"], pin["image_url"]),
        )
    columns = ", ".join(PIN_COLUMNS)
    placeholders = ", ".join("?" for _ in PIN_COLUMNS)
    records = [tuple(pin[column] for column in PIN_COLUMNS) for pin in PIN_CATALOG]
    cursor.executemany(
        f"INSERT OR IGNORE INTO pins ({columns}) VALUES ({placeholders})",
        records,
    )


def init_db() -> None:
    """Initialize SQLite and seed the open-license reference catalog."""
    conn = sqlite3.connect(DB_NAME)
    try:
        cursor = conn.cursor()
        ensure_pin_schema(cursor)
        seed_pin_catalog(cursor)
        conn.commit()
    finally:
        conn.close()


def initialize_vercel_database() -> None:
    if os.environ.get("VERCEL") == "1":
        init_db()


initialize_vercel_database()


def get_pins(search_query: str | None = None) -> list[dict[str, Any]]:
    """Получение пинов с регистронезависимым поиском по русскому тексту."""
    conn = sqlite3.connect(DB_NAME)
    try:
        rows = conn.execute(
            f"SELECT id, {', '.join(PIN_COLUMNS)} FROM pins ORDER BY id"
        ).fetchall()
    finally:
        conn.close()

    pins = [dict(zip(("id", *PIN_COLUMNS), row, strict=True)) for row in rows]

    query = (search_query or "").strip().lstrip("#").strip().casefold()
    if not query:
        return pins

    return [
        pin for pin in pins
        if any(
            query in (pin[field] or "").casefold()
            for field in ("title", "description", "tag", "source_title")
        )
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

        message = (
            None
            if error
            else (
                "Регистрация пока не подключена: аккаунт не создан, "
                "данные не сохранены."
            )
        )
        return render_template(
            "register.html",
            error=error,
            message=message,
            username=username,
            email=email,
        )
    return render_template(
        "register.html", error=None, message=None, username="", email=""
    )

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

        message = (
            None
            if error
            else "Вход пока не подключён: в демоверсии нет учётных записей."
        )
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
    return render_template(
        "forgot_password.html", error=error, message=message, email=email
    )

@app.route("/api/pins")
def api_pins():
    query = request.args.get("q", "").strip()
    pins = get_pins(query)
    return jsonify(pins)

if __name__ == "__main__":
    init_db()
    app.run(port=5000)
