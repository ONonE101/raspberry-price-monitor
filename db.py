from contextlib import contextmanager
import re
import sqlite3
from pathlib import Path

DB = Path(__file__).with_name("prices.sqlite")
SHOPS = {"thepihut.com": "The Pi Hut", "shop.pimoroni.com": "Pimoroni"}
SEED = [
    ("Pico без гребёнок", "pico", 41925332533443, 32402092294227),
    ("Pico H", "pico", 41925332566211, 40059364311123),
    ("Pico W", "pico-w", 41952994754755, 40059369619539),
    ("Pi 5 · 4 ГБ", "5", 42531604922563, 41044580204627),
    ("Pi 5 · 8 ГБ", "5", 42531604955331, 41044580171859),
]


@contextmanager
def connect():
    db = sqlite3.connect(DB, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def parse(url):
    m = re.fullmatch(r"https://(thepihut\.com|shop\.pimoroni\.com)/products/([\w-]+)\?variant=([0-9]+)", url)
    if not m:
        raise ValueError("Нужна ссылка на выбранный вариант с ?variant=число")
    return m.groups()


def add(db, name, urls):
    if not 1 <= len(name.strip()) <= 90 or [parse(u)[0] for u in urls] != list(SHOPS):
        raise ValueError("Проверьте название и порядок магазинов")
    pid = db.execute("INSERT INTO products(name) VALUES(?)", (name.strip(),)).lastrowid
    db.executemany("INSERT INTO links(product,shop,url) VALUES(?,?,?)",
                   [(pid, shop, url) for shop, url in zip(SHOPS.values(), urls)])


def init():
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,name TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS links(id INTEGER PRIMARY KEY,product INTEGER REFERENCES products,
            shop TEXT,url TEXT UNIQUE,UNIQUE(product,shop));
        CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY,link INTEGER REFERENCES links,
            stamp TEXT,price INTEGER CHECK(price>0),error TEXT,CHECK((price IS NULL)!=(error IS NULL)));
        CREATE INDEX IF NOT EXISTS by_link ON history(link,id);
        """)
        if not db.execute("SELECT 1 FROM products").fetchone():
            for name, slug, *ids in SEED:
                add(db, name, [f"https://{host}/products/raspberry-pi-{slug}?variant={v}"
                               for host, v in zip(SHOPS, ids)])

