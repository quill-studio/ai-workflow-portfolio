import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import KnowledgeBase, quality_check, tokenize  # noqa: E402


class TestSearch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kb = KnowledgeBase()

    def test_finds_returns(self):
        r = self.kb.search("退貨流程是什麼")
        self.assertTrue(r["answered"])
        self.assertEqual(r["hits"][0]["source"], "returns.md")
        self.assertIn("citation", r)

    def test_finds_shipping(self):
        r = self.kb.search("配送要多久")
        self.assertTrue(r["answered"])
        self.assertEqual(r["hits"][0]["source"], "shipping.md")

    def test_refuses_unknown(self):
        r = self.kb.search("量子電腦的超導材料配方")
        self.assertFalse(r["answered"])


class TestQualityGate(unittest.TestCase):
    def _check(self, text):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".md", delete=False, encoding="utf-8"
        ) as f:
            f.write(text); f.flush()
            return quality_check(Path(f.name))

    def test_passes_good_doc(self):
        self.assertTrue(self._check("# 標題\n\n第一段內容。\n\n第二段內容。")["passed"])

    def test_blocks_placeholder(self):
        self.assertFalse(self._check("# 標題\n\nTODO 待補\n\n第二段。")["passed"])

    def test_blocks_secret(self):
        self.assertFalse(
            self._check("# 標題\n\napi_key = abc123secretvalue\n\n第二段。")["passed"]
        )


class TestTokenize(unittest.TestCase):
    def test_mixed(self):
        toks = tokenize("Hello 退貨流程")
        self.assertIn("hello", toks)
        self.assertIn("退貨", toks)


if __name__ == "__main__":
    unittest.main()
