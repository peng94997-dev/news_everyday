import json, re, sys, tempfile, unittest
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


class N4RulesTest(unittest.TestCase):
    def test_imp_proh_caus(self):
        imp = {"書く": "書け", "泳ぐ": "泳げ", "食べる": "食べろ", "する": "しろ", "勉強する": "勉強しろ", "来る": "来い"}
        caus = {"書く": "書かせる", "買う": "買わせる", "食べる": "食べさせる", "する": "させる",
                "勉強する": "勉強させる", "来る": "来させる"}
        for w, f in imp.items():
            with self.subTest(word=w, form="imp"):
                self.assertEqual(cj.conjugate(w, cj.classify(w))["imp"], f)
        for w, f in caus.items():
            with self.subTest(word=w, form="caus"):
                self.assertEqual(cj.conjugate(w, cj.classify(w))["caus"], f)
        self.assertEqual(cj.conjugate("書く", "godan")["proh"], "書くな")
        self.assertEqual(cj.conjugate("食べる", "ichidan")["proh"], "食べるな")

    def test_keigo(self):
        expect = {
            "書く": ("お書きになる", "お書きになります", "お書きする", "お書きします"),
            "行く": ("いらっしゃる", "いらっしゃいます", "参る", "参ります"),
            "来る": ("いらっしゃる", "いらっしゃいます", "参る", "参ります"),
            "食べる": ("召し上がる", "召し上がります", "いただく", "いただきます"),
            "飲む": ("召し上がる", "召し上がります", "いただく", "いただきます"),
            "見る": ("ご覧になる", "ご覧になります", "拝見する", "拝見します"),
            "する": ("なさる", "なさいます", "いたす", "いたします"),
            "勉強する": ("勉強なさる", "勉強なさいます", "勉強いたす", "勉強いたします"),
            "聞く": ("お聞きになる", "お聞きになります", "伺う", "伺います"),
            "寝る": ("お休みになる", "お休みになります", None, None),
        }
        for w, want in expect.items():
            with self.subTest(word=w):
                g = cj.conjugate(w, cj.classify(w))
                self.assertEqual((g["hon"], g["hon_masu"], g["hum"], g["hum_masu"]), want)

    def test_keigo_unavailable_is_none(self):
        g = cj.conjugate("着る", "ichidan")
        self.assertIsNone(g["hon"])
        self.assertIsNone(g["hum"])

    def test_sugiru_and_sa(self):
        for w, f in {"食べる": "食べすぎる", "書く": "書きすぎる", "する": "しすぎる", "来る": "来すぎる"}.items():
            with self.subTest(word=w):
                self.assertEqual(cj.conjugate(w, cj.classify(w))["sugiru"], f)
        g = cj.conjugate("高い", "i-adj")
        self.assertEqual((g["sa"], g["sugiru"], g["sugimasu"]), ("高さ", "高すぎる", "高すぎます"))
        g = cj.conjugate("いい", "i-adj")
        self.assertEqual((g["sa"], g["sugiru"]), ("よさ", "よすぎる"))
        g = cj.conjugate("静か", "na-adj")
        self.assertEqual((g["sugiru"], g["sugimasu"]), ("静かすぎる", "静かすぎます"))


PLAIN = lambda s: [[s, ""]]
SPEC_IDS = {
    "verb": {"dict": "N5", "masu": "N5", "te": "N5", "ta": "N5", "nai": "N5", "tai": "N5", "mashou": "N5",
             "pot": "N4", "vol": "N4", "ba": "N4", "tara": "N4", "passive": "N4",
             "imp": "N4", "proh": "N4", "caus": "N4", "hon": "N4", "hum": "N4", "teoku": "N4", "temiru": "N4",
             "teshimau": "N4", "sugiru": "N4"},
    "i-adj": {"desu": "N5", "kunai": "N5", "katta": "N5", "kunakatta": "N5", "kute": "N5", "ku": "N5",
              "kereba": "N4", "sou": "N4", "sa": "N4", "sugiru": "N4"},
    "na-adj": {"desu": "N5", "janai": "N5", "datta": "N5", "janakatta": "N5", "na": "N5", "de": "N5", "ni": "N5",
               "nara": "N4", "sou": "N4", "sugiru": "N4"},
    "noun": {"desu": "N5", "janai": "N5", "datta": "N5", "janakatta": "N5", "no": "N5", "de": "N5", "nara": "N4"},
}


def forms():
    return json.loads(cj.FORMS_PATH.read_text())


def words():
    return json.loads(cj.WORDS_PATH.read_text())


def entry(word):
    return next(w for w in words() if w["word"] == word)


def joined(use):
    return "".join(seg["text"] for seg in use["segments"])


class MapTest(unittest.TestCase):
    def test_forms_cover_spec_ids(self):
        f = forms()
        for cls, ids in SPEC_IDS.items():
            with self.subTest(cls=cls):
                self.assertEqual({x["id"]: x["level"] for x in f[cls]}, ids)
                for x in f[cls]:
                    if not x.get("from_word"):  # 受身の例文は単語ごと（everyday_words.json の passive）
                        self.assertTrue(2 <= len(x["uses"]) <= 4, x["id"])

    def test_every_word_classifies(self):
        ws = words()
        self.assertTrue(20 <= len(ws) <= 30)
        for w in ws:
            with self.subTest(word=w["word"]):
                cls = cj.classify(w["word"])
                self.assertIsNotNone(cls)
                if cls in ("godan", "ichidan", "suru", "kuru"):
                    self.assertIn("volitional", w)
        need = {"食べる", "飲む", "書く", "開ける", "走る", "見る", "行く", "来る", "する", "勉強する", "買う", "待つ",
                "話す", "泳ぐ", "帰る", "起きる", "寝る", "降る", "高い", "いい", "静か", "学生"}
        self.assertTrue(need <= {w["word"] for w in ws})
        self.assertIs(entry("降る")["volitional"], False)

    def _te_use(self, word, sentence):
        m = cj.build_map(entry(word), forms(), PLAIN)
        te = next(x for x in m["forms"] if x["id"] == "te")
        return next(u for u in te["uses"] if joined(u) == sentence)

    def test_template_fills(self):
        self.assertTrue(self._te_use("開ける", "窓を開けてください"))

    def test_example_segments(self):
        u = self._te_use("開ける", "窓を開けてください")
        self.assertEqual([(s["text"], s["hit"]) for s in u["segments"]],
                         [("窓を", False), ("開けて", True), ("ください", False)])

    def test_nonvolitional_skips_requests(self):
        m = cj.build_map(entry("降る"), forms(), PLAIN)
        banned = ("降ってください", "降りたい", "降りましょう", "降りませんか", "降らないでください", "降れる")
        for f in m["forms"]:
            for u in f["uses"]:
                self.assertFalse(any(x in joined(u) for x in banned), joined(u))  # 降る 自体への依頼・願望・可能は作らない

    def test_no_placeholder_left(self):
        for m in cj.build_all(words(), forms(), PLAIN, log=lambda s: None):
            for f in m["forms"]:
                self.assertNotRegex(f["text"], r"[{}]")
                for u in f["uses"]:
                    self.assertNotRegex(joined(u), r"[{}]", (m["word"], f["id"]))

    def test_content_sanity(self):
        import re
        all_sent = [joined(u) for m in cj.build_all(words(), forms(), PLAIN, log=lambda s: None)
                    for f in m["forms"] for u in f["uses"]]
        self.assertFalse([x for x in all_sent if re.search(r"を(でき|[^、]*られ(る|ない)$|[^、]*[えけせてねへめれげべ]る$)", x)
                          and ("可能" in x or "でき" in x)])
        self.assertNotIn("一人で宿題をできる", all_sent)
        self.assertIn("一人で宿題ができる", all_sent)
        self.assertIn("一人でご飯が食べられる", all_sent)
        self.assertFalse([x for x in all_sent if "明日" in x and re.search(r"(だった|かった|でした|なかった)", x)])
        self.assertIn("妹にケーキを食べられた", all_sent)

    def test_unclassifiable_word_skipped(self):
        msgs = []
        out = cj.build_all([{"word": "xyzq", "kana": "", "zh": ""}, entry("食べる")], forms(), PLAIN, log=msgs.append)
        self.assertEqual([m["word"] for m in out], ["食べる"])
        self.assertTrue(any("xyzq" in m for m in msgs))


def real_map(word):
    import fetch_news
    return cj.build_map(entry(word), forms(), fetch_news.furigana)


def use_by_text(m, sentence):
    return next(u for f in m["forms"] for u in f["uses"] if joined(u) == sentence)


def pairs(use):
    return [tuple(p) for s in use["segments"] for p in s["ruby"]]


class ReviewFixTest(unittest.TestCase):
    def test_verb_reading_from_entry(self):
        m = real_map("降る")
        masu = next(f for f in m["forms"] if f["id"] == "masu")
        self.assertEqual(masu["ruby"][0], ["降", "ふ"])
        self.assertIn(("降", "ふ"), pairs(use_by_text(m, "毎日雨が降ります")))

    def test_context_readings(self):
        expect = [("読む", "毎日本を読む", [("毎日", "まいにち"), ("本", "ほん")]),
                  ("飲む", "毎日水を飲む", [("水", "みず")]),
                  ("帰る", "毎日家に帰る", [("家", "いえ")]),
                  ("降る", "毎日雨が降る", [("雨", "あめ")]),
                  ("食べる", "一人でご飯が食べられる", [("一人", "ひとり")])]
        for word, sentence, want in expect:
            with self.subTest(sentence=sentence):
                got = pairs(use_by_text(real_map(word), sentence))
                for p in want:
                    self.assertIn(p, got)

    def test_passive_only_opt_in(self):
        ids = lambda w: {f["id"] for f in cj.build_map(entry(w), forms(), PLAIN)["forms"]}
        self.assertNotIn("passive", ids("待つ"))
        m = cj.build_map(entry("食べる"), forms(), PLAIN)
        self.assertIn("妹にケーキを食べられた", [joined(u) for f in m["forms"] if f["id"] == "passive" for u in f["uses"]])
        m = cj.build_map(entry("降る"), forms(), PLAIN)
        self.assertIn("雨に降られた", [joined(u) for f in m["forms"] if f["id"] == "passive" for u in f["uses"]])

    def test_te_iru_state_label(self):
        scene = lambda w, s: next(u["scene"] for f in cj.build_map(entry(w), forms(), PLAIN)["forms"]
                                  for u in f["uses"] if joined(u) == s)
        self.assertEqual(scene("行く", "今、学校に行っています"), "已经…（现在的状态）")
        self.assertEqual(scene("食べる", "今、ご飯を食べています"), "正在…")

    def test_animate_object_potential(self):
        sent = [joined(u) for f in cj.build_map(entry("待つ"), forms(), PLAIN)["forms"] for u in f["uses"]]
        self.assertIn("一人で友達を待てる", sent)
        self.assertNotIn("一人で友達が待てる", sent)

    def test_polite_past_highlight(self):
        m = cj.build_map(entry("静か"), forms(), PLAIN)
        u = next(u for f in m["forms"] for u in f["uses"] if joined(u) == "前は静かでした")
        self.assertEqual([s["text"] for s in u["segments"] if s["hit"]], ["静かでした"])


    def test_all_context_kanji_have_fixed_readings(self):
        # 文脈・定型部分の漢字はすべて固定の読み表にある（janome の誤読に頼らない）
        for m in cj.build_all(words(), forms(), PLAIN, log=lambda s: None):
            for f in m["forms"]:
                for u in f["uses"]:
                    for seg in u["segments"]:
                        if not seg["hit"]:
                            with self.subTest(word=m["word"], text=seg["text"]):
                                cj.known_ruby(seg["text"])


class N4MapTest(unittest.TestCase):
    def ids(self, w):
        return {f["id"] for f in cj.build_map(entry(w), forms(), PLAIN)["forms"]}

    def sentences(self, w, fid=None):
        return [joined(u) for f in cj.build_map(entry(w), forms(), PLAIN)["forms"] if fid in (None, f["id"])
                for u in f["uses"]]

    def test_nonvolitional_n4(self):
        got = self.ids("降る")
        self.assertFalse({"imp", "proh", "hon", "hum", "teoku", "temiru"} & got)
        self.assertTrue({"sugiru", "teshimau"} <= got)

    def test_no_humble_for_flagged(self):
        self.assertNotIn("hum", self.ids("走る"))
        self.assertIn("お書きします", "".join(self.sentences("書く", "hum")))

    def test_n4_examples(self):
        s = self.sentences("食べる")
        self.assertTrue(any(x.startswith("早くご飯を食べろ") for x in s))
        for want in ("子どもにご飯を食べさせる", "先生はご飯を召し上がる", "私がご飯をいただきます"):
            self.assertIn(want, s)
        imp = next(f for f in cj.build_map(entry("食べる"), forms(), PLAIN)["forms"] if f["id"] == "imp")
        self.assertIn("语气很冲", "".join(u["scene"] for u in imp["uses"]))

    def test_causee_particle(self):
        self.assertIn("子どもを走らせる", self.sentences("走る", "caus"))
        self.assertIn("子どもをここに来させる", self.sentences("来る", "caus"))
        self.assertIn("子どもにご飯を食べさせる", self.sentences("食べる", "caus"))
        self.assertNotIn("hum", self.ids("聞く"))  # 音楽を伺います は誤り

    def test_no_unnatural_humble_and_no_chinese_in_japanese(self):
        self.assertNotIn("hum", self.ids("買う"))  # お買いします は不自然
        hum = next(f for f in forms()["verb"] if f["id"] == "hum")
        self.assertIn("拝見する", hum["how"])
        self.assertNotIn("见", json.dumps(forms(), ensure_ascii=False))  # 日本語の中に簡体字を混ぜない

    def test_n4_readings(self):
        import fetch_news
        get = lambda w, fid: next(f for f in cj.build_map(entry(w), forms(), fetch_news.furigana)["forms"]
                                  if f["id"] == fid)
        self.assertEqual(get("書く", "hon")["ruby"], [["お", ""], ["書", "か"], ["きになる", ""]])
        self.assertEqual(get("来る", "imp")["ruby"][0], ["来", "こ"])
        self.assertEqual(get("来る", "caus")["ruby"][0], ["来", "こ"])
        hon = [tuple(p) for p in get("食べる", "hon")["ruby"]]
        self.assertIn(("召", "め"), hon)
        self.assertIn(("上", "あ"), hon)
        self.assertIn(("拝見", "はいけん"), [tuple(p) for p in get("見る", "hum")["ruby"]])


class PageTest(unittest.TestCase):
    def test_kuru_readings(self):
        import fetch_news  # 実際の注音関数（janome は 来られる の 来 を「きた」と読む）
        m = cj.build_map(entry("来る"), forms(), fetch_news.furigana)
        expect = {"dict": "く", "masu": "き", "te": "き", "ta": "き", "nai": "こ", "tai": "き", "mashou": "き",
                  "pot": "こ", "vol": "こ", "ba": "く", "tara": "き"}
        got = {f["id"]: f for f in m["forms"]}
        for fid, reading in expect.items():
            with self.subTest(form=fid):
                self.assertEqual(got[fid]["ruby"][0], ["来", reading])
                hit = next(s for u in got[fid]["uses"] for s in u["segments"] if s["hit"])
                self.assertEqual(hit["ruby"][0], ["来", reading])

    def test_write_page(self):
        with tempfile.TemporaryDirectory() as d:
            path = cj.write_page(Path(d), PLAIN, "/*css*/", log=lambda s: None)
            html = path.read_text()
        self.assertEqual(path.name, "conjugation.html")
        self.assertIn("食べて", html)
        self.assertIn("N4", html)
        self.assertNotIn("/*__DATA__*/", html)
        self.assertNotIn("{te}", html)

    def test_page_is_self_contained(self):
        t = cj.CONJUGATION_TEMPLATE
        self.assertNotIn("fetch(", t)
        for m in re.finditer("localStorage", t):
            self.assertIn("try", t[max(0, m.start() - 80):m.start()])


if __name__ == "__main__":
    unittest.main()
