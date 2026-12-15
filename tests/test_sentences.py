import sys, tempfile, unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import sentences as sb  # noqa: E402

TODAY = date(2026, 12, 15)


class SentenceBookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "sentences.md"

    def tearDown(self):
        self.tmp.cleanup()

    def test_roundtrip(self):
        items = []
        self.assertTrue(sb.add_sentence(items, "私は学生です。", "我是学生", TODAY))
        self.assertTrue(sb.add_sentence(items, "映画が好きです。", "", TODAY))
        sb.save_sentences(self.path, items)
        got = sb.load_sentences(self.path)
        self.assertEqual(got, items)
        self.assertEqual([x["text"] for x in got], ["映画が好きです。", "私は学生です。"])
        self.assertEqual(got[1], {"text": "私は学生です。", "zh": "我是学生", "added": "2026-12-15", "level": 0,
                                  "due": "2026-12-15"})

    def test_add_duplicate_keeps_original(self):
        items = []
        sb.add_sentence(items, "私は学生です。", "我是学生", TODAY)
        self.assertFalse(sb.add_sentence(items, "私は学生です。", "别的意思", TODAY))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["zh"], "我是学生")

    def test_rejects_empty_and_long(self):
        for bad in ("  ", "あ" * 201):
            with self.assertRaises(ValueError):
                sb.add_sentence([], bad, "", TODAY)
        self.assertTrue(sb.add_sentence([], "あ" * 200, "", TODAY))

    def test_normalize_whitespace(self):
        items = []
        sb.add_sentence(items, " 私は\n学生です。 ", "我是\n学生", TODAY)
        self.assertEqual((items[0]["text"], items[0]["zh"]), ("私は 学生です。", "我是 学生"))
        sb.save_sentences(self.path, items)
        self.assertEqual(sb.load_sentences(self.path), items)

    def test_load_tolerates_missing_fields(self):
        self.path.write_text("# 句子本\n\n## 映画を見る\n- 添加日期：2026-12-01\n")
        self.assertEqual(sb.load_sentences(self.path),
                         [{"text": "映画を見る", "zh": "", "added": "2026-12-01", "level": 0, "due": "2026-12-01"}])
        self.assertEqual(sb.load_sentences(Path(self.tmp.name) / "none.md"), [])

    def test_review_and_due(self):
        items = []
        sb.add_sentence(items, "映画を見る", "", TODAY)
        self.assertEqual(sb.due_count(items, TODAY), 1)
        self.assertTrue(sb.review_sentence(items, "映画を見る", 2, TODAY))
        self.assertEqual((items[0]["level"], items[0]["due"]), (1, "2026-12-16"))
        self.assertEqual(sb.due_count(items, TODAY), 0)
        self.assertFalse(sb.review_sentence(items, "ない文", 2, TODAY))

    def test_delete(self):
        items = []
        sb.add_sentence(items, "映画を見る", "", TODAY)
        self.assertTrue(sb.delete_sentence(items, "映画を見る"))
        self.assertEqual(items, [])
        self.assertFalse(sb.delete_sentence(items, "映画を見る"))


class HandEditTest(unittest.TestCase):
    """手で編集した内容を、次の保存で消さない。"""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "sentences.md"

    def tearDown(self):
        self.tmp.cleanup()

    FILE = ("# 句子本\n\n我自己的说明\n\n"
            "## 映画を見る\n- 中文：看电影\n- 添加日期：2026-12-01\n- 熟练度：0\n- 下次复习：2026-12-01\n"
            "自己的笔记：みる 是一段动词\n### 例句\n- 毎日映画を見る\n\n"
            "## はい　そうです\n- 中文: 是的\n- 添加日期：2026-12-02\n\n"
            "# 笔记\n- 添加日期：这不是句子的字段\n别的内容\n")

    def test_unknown_content_survives_save(self):
        self.path.write_text(self.FILE)
        items = sb.load_sentences(self.path)
        sb.add_sentence(items, "新しい文。", "", TODAY)
        sb.save_sentences(self.path, items)
        out = self.path.read_text()
        for keep in ("我自己的说明", "自己的笔记：みる 是一段动词", "### 例句", "- 毎日映画を見る", "# 笔记",
                     "- 添加日期：这不是句子的字段", "别的内容"):
            self.assertIn(keep, out)
        got = {x["text"]: x for x in sb.load_sentences(self.path)}
        self.assertEqual(got["映画を見る"]["added"], "2026-12-01")      # 笔记 里的行不会覆盖字段
        self.assertEqual(got["はい　そうです"]["zh"], "是的")            # 半角冒号的字段也能读
        self.assertIn("新しい文。", got)

    def test_delete_keeps_following_section(self):
        self.path.write_text(self.FILE)
        items = sb.load_sentences(self.path)
        self.assertTrue(sb.delete_sentence(items, "はい　そうです"))
        sb.save_sentences(self.path, items)
        out = self.path.read_text()
        self.assertNotIn("## はい　そうです", out)
        self.assertIn("# 笔记", out)
        self.assertIn("别的内容", out)

    def test_fullwidth_space_sentence(self):
        self.path.write_text(self.FILE)
        items = sb.load_sentences(self.path)
        self.assertFalse(sb.add_sentence(items, "はい　そうです", "", TODAY))  # 重複として扱う
        self.assertTrue(sb.review_sentence(items, "はい　そうです", 2, TODAY))
        self.assertEqual(sb.normalize(" はい　そうです\n"), "はい　そうです")  # 全角スペースは残す

    def test_heading_without_space(self):
        self.path.write_text("## 映画を見る\n- 添加日期：2026-12-01\n##没空格\n")
        self.assertEqual([x["text"] for x in sb.load_sentences(self.path)], ["映画を見る", "没空格"])


if __name__ == "__main__":
    unittest.main()
