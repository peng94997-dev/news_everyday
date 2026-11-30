import sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import conjugate as cj  # noqa: E402

VERBS = {  # word: (te, ta, nai, masu, pot, vol, ba, passive)
    "書く": ("書いて", "書いた", "書かない", "書きます", "書ける", "書こう", "書けば", "書かれる"),
    "泳ぐ": ("泳いで", "泳いだ", "泳がない", "泳ぎます", "泳げる", "泳ごう", "泳げば", "泳がれる"),
    "話す": ("話して", "話した", "話さない", "話します", "話せる", "話そう", "話せば", "話される"),
    "待つ": ("待って", "待った", "待たない", "待ちます", "待てる", "待とう", "待てば", "待たれる"),
    "死ぬ": ("死んで", "死んだ", "死なない", "死にます", "死ねる", "死のう", "死ねば", "死なれる"),
    "遊ぶ": ("遊んで", "遊んだ", "遊ばない", "遊びます", "遊べる", "遊ぼう", "遊べば", "遊ばれる"),
    "飲む": ("飲んで", "飲んだ", "飲まない", "飲みます", "飲める", "飲もう", "飲めば", "飲まれる"),
    "買う": ("買って", "買った", "買わない", "買います", "買える", "買おう", "買えば", "買われる"),
    "帰る": ("帰って", "帰った", "帰らない", "帰ります", "帰れる", "帰ろう", "帰れば", "帰られる"),
    "行く": ("行って", "行った", "行かない", "行きます", "行ける", "行こう", "行けば", "行かれる"),
    "食べる": ("食べて", "食べた", "食べない", "食べます", "食べられる", "食べよう", "食べれば", "食べられる"),
    "起きる": ("起きて", "起きた", "起きない", "起きます", "起きられる", "起きよう", "起きれば", "起きられる"),
    "する": ("して", "した", "しない", "します", "できる", "しよう", "すれば", "される"),
    "勉強する": ("勉強して", "勉強した", "勉強しない", "勉強します", "勉強できる", "勉強しよう", "勉強すれば", "勉強される"),
    "来る": ("来て", "来た", "来ない", "来ます", "来られる", "来よう", "来れば", "来られる"),
}
KEYS = ("te", "ta", "nai", "masu", "pot", "vol", "ba", "passive")


class RulesTest(unittest.TestCase):
    def test_verbs(self):
        for word, expect in VERBS.items():
            with self.subTest(word=word):
                cls = cj.classify(word)
                self.assertIsNotNone(cls)
                got = cj.conjugate(word, cls)
                self.assertEqual(tuple(got[k] for k in KEYS), expect)

    def test_aru_negative(self):
        got = cj.conjugate("ある", "godan")
        self.assertEqual(got["nai"], "ない")
        self.assertEqual(got["te"], "あって")

    def test_tara(self):
        self.assertEqual(cj.conjugate("書く", "godan")["tara"], "書いたら")
        self.assertEqual(cj.conjugate("泳ぐ", "godan")["tara"], "泳いだら")
        self.assertEqual(cj.conjugate("来る", "kuru")["tara"], "来たら")

    def test_classify(self):
        expect = {"帰る": "godan", "食べる": "ichidan", "する": "suru", "勉強する": "suru", "来る": "kuru",
                  "高い": "i-adj", "いい": "i-adj", "静か": "na-adj", "学生": "noun", "xyzq": None}
        for w, c in expect.items():
            with self.subTest(word=w):
                self.assertEqual(cj.classify(w), c)
        for c in ("godan", "ichidan", "suru", "kuru", "i-adj", "na-adj", "noun"):
            self.assertIn(c, cj.CLS_ZH)

    def test_i_adj(self):
        g = cj.conjugate("高い", "i-adj")
        self.assertEqual((g["kunai"], g["katta"], g["kunakatta"], g["kute"], g["ku"], g["kereba"], g["sou"]),
                         ("高くない", "高かった", "高くなかった", "高くて", "高く", "高ければ", "高そう"))

    def test_ii_exception(self):
        g = cj.conjugate("いい", "i-adj")
        self.assertEqual((g["kunai"], g["katta"], g["kute"], g["kereba"], g["sou"]),
                         ("よくない", "よかった", "よくて", "よければ", "よさそう"))
        self.assertEqual(g["dict"], "いい")

    def test_na_adj(self):
        g = cj.conjugate("静か", "na-adj")
        self.assertEqual((g["janai"], g["na"], g["ni"], g["datta"], g["nara"], g["sou"]),
                         ("静かじゃない", "静かな", "静かに", "静かだった", "静かなら", "静かそう"))

    def test_noun(self):
        g = cj.conjugate("学生", "noun")
        self.assertEqual((g["janai"], g["no"], g["de"], g["janakatta"]),
                         ("学生じゃない", "学生の", "学生で", "学生じゃなかった"))


if __name__ == "__main__":
    unittest.main()
