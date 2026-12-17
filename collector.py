import logging
import re
from datetime import datetime
from threading import Lock

import requests

from db import connect, init, parse, DB

lock = Lock()
logging.basicConfig(filename=DB.with_suffix(".log"), encoding="utf8", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")


def extract(html, variant):
    if not re.search(r'Shopify.currency\s*=\s*\{"active":"GBP"', html):
        raise ValueError("Валюта GBP не подтверждена")
    m = re.search(r'"id":' + variant + r',"price":(\d+),', html)
    if not m or int(m[1]) <= 0:
        raise ValueError("Нет цены выбранного варианта")
    return int(m[1])


def collect():
    if not lock.acquire(False):
        return "Сбор уже идёт"
    try:
        pages = {}
        with connect() as db:
            rows = db.execute("SELECT id,url FROM links").fetchall()
            ok = 0
            for key, url in rows:
                price = error = None
                try:
                    host, slug, variant = parse(url)
                    page = f"https://{host}/products/{slug}?country=GB"
                    if page not in pages:
                        r = requests.get(page, timeout=(5, 12), allow_redirects=False)
                        r.raise_for_status()
                        pages[page] = r.text
                    price = extract(pages[page], variant)
                    ok += 1
                    logging.info("%s %d pence", url, price)
                except (requests.RequestException, ValueError) as exc:
                    error = str(exc)
                    logging.warning("%s %s", url, error)
                stamp = datetime.now().astimezone().isoformat(timespec="seconds")
                db.execute("INSERT INTO history(link,stamp,price,error) VALUES(?,?,?,?)",
                           (key, stamp, price, error))
                db.commit()
            return f"Получено цен — {ok} из {len(rows)}"
    finally:
        lock.release()


if __name__ == "__main__":
    init()
    print(collect())
