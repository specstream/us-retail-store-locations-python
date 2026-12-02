"""Offline tests: every call goes to a local fake of api.specstream.ai, so nothing is spent.

    python -m unittest discover -s tests -v
"""

import contextlib
import io
import os
import pathlib
import py_compile
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import fake_api  # noqa: E402
import specstream_lists as kit  # noqa: E402


class KitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server, base = fake_api.start()
        kit.API = base

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        fake_api.FakeAPI.calls.clear()
        os.environ.pop("SPECSTREAM_API_KEY", None)

    def test_describe_and_sample_need_no_key(self):
        info = kit.describe("/data/test")
        self.assertEqual(info["rows"], 1234)
        records = kit.sample("/data/test")
        self.assertEqual(len(records), 3)
        self.assertNotIn("_id", records[2])
        self.assertIsNone(records[1]["Name"])
        self.assertTrue(all(call[3]["auth"] is None for call in fake_api.FakeAPI.calls))

    def test_show_prints_null_and_empty_cells(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            kit.show(kit.sample("/data/test"), ["Issued", "Name", "City", "Value", "Missing column"])
        lines = out.getvalue().splitlines()
        self.assertEqual(len(lines), 4)
        self.assertNotIn("None", out.getvalue())  # a null cell prints as an empty cell
        self.assertNotIn("Missing column", lines[0])

    def test_find_lists(self):
        found = kit.find_lists("texas", family="test")
        self.assertEqual(found[0]["page"], "/data/test/state/texas")
        self.assertEqual(fake_api.FakeAPI.calls[0][2]["family"], "test")

    def test_rows_without_key_stops_before_any_call(self):
        with self.assertRaises(SystemExit):
            kit.rows("/data/test", max_cents=100)
        self.assertEqual(fake_api.FakeAPI.calls, [])

    def test_rows_zero_only_prices(self):
        os.environ["SPECSTREAM_API_KEY"] = "test_key_placeholder"
        priced = kit.rows("/data/test", max_cents=0)
        self.assertEqual(priced["price_cents_all"], 200)
        self.assertEqual(fake_api.FakeAPI.calls[0][2]["max_cents"], "0")

    def test_rows_follow_cursor_and_keep_rows_on_402(self):
        os.environ["SPECSTREAM_API_KEY"] = "test_key_placeholder"
        self.assertEqual(len(kit.rows("/data/test", max_cents=100)), 2)
        self.assertEqual(len(kit.rows("/data/test", max_cents=7)), 1)
        self.assertEqual(fake_api.FakeAPI.calls[0][3]["auth"], "Bearer test_key_placeholder")

    def test_429_reads_retry_after(self):
        with self.assertRaises(kit.SpecStreamError) as caught:
            kit.sample("/data/busy")
        self.assertEqual(caught.exception.status, 429)
        self.assertIn("120 seconds", str(caught.exception))

    def test_recipe_prints_count_and_sample(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            records = kit.recipe("/data/test", ["Issued", "Name"], [])
        self.assertEqual(len(records), 3)
        self.assertIn("Test list: 1,234 rows", out.getvalue())

    def test_recipe_on_a_page_with_no_list_exits_cleanly(self):
        with self.assertRaises(SystemExit) as caught:
            kit.recipe("/data/missing", ["Name"], [])
        self.assertIn("no list for sale", str(caught.exception.code))

    def test_recipe_writes_csv(self):
        os.environ["SPECSTREAM_API_KEY"] = "test_key_placeholder"
        path = ROOT / "tests" / "_out.csv"
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                kit.recipe("/data/test", ["Name"], ["--rows", "--max-cents", "100", "--csv", str(path)])
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("Issued,Name,City,State,Value,Source"))
        finally:
            path.unlink(missing_ok=True)

    def test_whole_list_is_only_priced_below_its_price(self):
        os.environ["SPECSTREAM_API_KEY"] = "test_key_placeholder"
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(kit.recipe("/data/undated", ["Brand"], ["--rows", "--max-cents", "3000"]), [])
        self.assertIn("sold whole: 1,234 rows for $32.34", out.getvalue())
        self.assertIn("--max-cents 3234", out.getvalue())
        self.assertFalse([c for c in fake_api.FakeAPI.calls if c[0] == "POST"])

    def test_whole_list_is_bought_and_downloaded_when_the_price_fits(self):
        os.environ["SPECSTREAM_API_KEY"] = "test_key_placeholder"
        path = ROOT / "tests" / "_whole.csv"
        try:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                records = kit.recipe("/data/undated", ["Brand", "City"], ["--rows", "--max-cents", "3234", "--csv", str(path)])
            self.assertEqual([r["Brand"] for r in records], ["Popeyes", ""])
            self.assertIsNone(records[0]["Phone"])
            posted = [c for c in fake_api.FakeAPI.calls if c[0] == "POST"]
            self.assertEqual(posted[0][3]["body"], {"page": "/data/undated", "confirm_max_cents": 3234})
            self.assertIn("Bought 2 rows for $32.34", out.getvalue())
            self.assertTrue(path.read_text(encoding="utf-8").startswith("Brand,Address,City,State,Phone,Source"))
        finally:
            path.unlink(missing_ok=True)

    def test_buy_refused_over_max_and_bad_download(self):
        os.environ["SPECSTREAM_API_KEY"] = "test_key_placeholder"
        with self.assertRaises(kit.SpecStreamError) as caught:
            kit.buy("/data/undated", max_cents=100)
        self.assertEqual(caught.exception.status, 402)
        with self.assertRaises(kit.SpecStreamError):
            kit.download({"files": [{"format": "json", "url": "/v1/data/lists/orders/rlo_test/download?token=bad&format=json"}]})
        with self.assertRaises(kit.SpecStreamError):
            kit.download({"files": []})

    def test_web_search_and_extract(self):
        os.environ["SPECSTREAM_API_KEY"] = "test_key_placeholder"
        self.assertIsNone(kit.web_search("who regulates this")["answer"])
        self.assertEqual(fake_api.FakeAPI.calls[0][2]["speed"], "fast")
        pages = kit.extract(["https://example.com/a", "https://example.com/b"])
        self.assertEqual([p["status"] for p in pages], ["ok", "blocked"])

    def test_every_recipe_compiles_and_names_a_list(self):
        recipes = sorted((ROOT / "recipes").glob("*.py"))
        self.assertTrue(recipes)
        for path in recipes:
            py_compile.compile(str(path), doraise=True)
            self.assertIn("recipe('/data/", path.read_text(encoding="utf-8"))

    def test_no_key_in_the_repo(self):
        self.assertIn("SPECSTREAM_API_KEY=your_specstream_key", (ROOT / ".env.example").read_text())
        for path in ROOT.rglob("*"):
            if path.is_file() and ".git" not in path.parts and path.suffix in {".py", ".md", ".example", ".txt"}:
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"ss_(live|test)_[A-Za-z0-9]{16,}", path)


if __name__ == "__main__":
    unittest.main()
