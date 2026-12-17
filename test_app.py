import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import db
import collector
from app import app, token


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        old = db.DB
        self.addCleanup(setattr, db, "DB", old)
        db.DB = Path(tmp.name) / "test.sqlite"
        db.init()
        self.client = app.test_client()

    def test_variant(self):
        html = 'Shopify.currency = {"active":"GBP"}; {"id":1,"price":90,},{"id":2,"price":80,}'
        self.assertEqual(collector.extract(html, "2"), 80)
        with self.assertRaises(ValueError):
            collector.extract(html.replace("GBP", "USD"), "2")

    def test_add(self):
        data = {h: f"https://{h}/products/example?variant=123" for h in db.SHOPS}
        for _ in range(2):
            self.client.post("/", data=dict(data, name="Test", token=token))
        with db.connect() as con:
            self.assertEqual(con.execute("select count(*) from links").fetchone()[0], 12)

    def test_bad_url(self):
        with self.assertRaises(ValueError):
            db.parse("https://localhost/products/test?variant=1")

    @patch("collector.requests.get")
    def test_history(self, get):
        for price in [125, 200]:
            get.return_value.text = 'Shopify.currency = {"active":"GBP"};' + ''.join(
                f'"id":{v},"price":{price+i},' for row in db.SEED for i,v in enumerate(row[2:]))
            self.client.post("/", data={"token":token, "scan":"1"})
        get.side_effect = collector.requests.Timeout("timeout")
        collector.collect()
        html = self.client.get("/").get_data(as_text=True)
        self.assertIn("£1.25 · The Pi Hut", html)
        self.assertIn("timeout", html)
        with db.connect() as con:
            self.assertEqual(tuple(con.execute("select count(*),count(error) from history").fetchone()), (30,10))
