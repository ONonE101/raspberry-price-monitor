import secrets
import sqlite3

from flask import Flask, render_template, request, flash, redirect, abort

from db import connect, init, add, SHOPS
from collector import collect

app = Flask(__name__)
app.secret_key = secrets.token_hex()
token = secrets.token_urlsafe()


@app.template_filter()
def money(value):
    return f"£{value/100:.2f}" if value else "—"


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "POST":
        if request.form.get("token") != token:
            abort(403)
        if "scan" in request.form:
            flash(collect())
        else:
            try:
                with connect() as db:
                    add(db, request.form["name"], [request.form[h].strip() for h in SHOPS])
                flash("Товар добавлен. Запустите сбор цен.")
            except ValueError as exc:
                flash(str(exc))
            except sqlite3.IntegrityError:
                flash("Название или ссылка уже есть в каталоге")
        return redirect("/")
    with connect() as db:
        products = []
        for pid, name in db.execute("SELECT id,name FROM products ORDER BY id"):
            links = db.execute("""SELECT url,price,error,stamp FROM links l LEFT JOIN history h
                ON h.id=(SELECT max(id) FROM history WHERE link=l.id)
                WHERE product=? ORDER BY l.id""", (pid,)).fetchall()
            best = db.execute("""SELECT price,shop,stamp FROM history h JOIN links l ON l.id=h.link
                WHERE product=? AND price IS NOT NULL ORDER BY price,h.id DESC LIMIT 1""", (pid,)).fetchone()
            products.append((name, links, best))
        history = db.execute("""SELECT name,shop,stamp,price,error FROM history h
            JOIN links l ON l.id=h.link JOIN products p ON p.id=l.product ORDER BY h.id DESC""").fetchall()
    return render_template("index.html", products=products, shops=SHOPS, history=history, token=token)


if __name__ == "__main__":
    init()
    app.run(port=5055)
