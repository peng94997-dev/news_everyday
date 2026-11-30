"""変形脳図：日常語の品詞を判定し、規則で活用させ、場面ごとのテンプレート例文を作る（AI は使わない）。

fetch_news.py から呼ばれる。このモジュールは fetch_news を import しない（注音関数は引数で受け取る）。
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLS_ZH = {"godan": "五段动词", "ichidan": "一段动词", "suru": "する动词", "kuru": "来る（不规则）",
          "i-adj": "い形容词", "na-adj": "な形容词（形容动词）", "noun": "名词"}

# 五段動詞：語尾 → あ・い・え・お 段
GODAN_ROW = {"う": "わいえお", "く": "かきけこ", "ぐ": "がぎげご", "す": "さしせそ", "つ": "たちてと",
             "ぬ": "なにねの", "ぶ": "ばびべぼ", "む": "まみめも", "る": "らりれろ"}
GODAN_TE = {"う": "って", "つ": "って", "る": "って", "く": "いて", "ぐ": "いで", "す": "して",
            "ぬ": "んで", "ぶ": "んで", "む": "んで"}
SURU = {"dict": "する", "stem": "し", "masu": "します", "te": "して", "ta": "した", "nai": "しない", "nai_stem": "し",
        "pot": "できる", "vol": "しよう", "ba": "すれば", "passive": "される", "tara": "したら"}
KURU = {"dict": "る", "stem": "", "masu": "ます", "te": "て", "ta": "た", "nai": "ない", "nai_stem": "",
        "pot": "られる", "vol": "よう", "ba": "れば", "passive": "られる", "tara": "たら"}
KURU_KANA = {"dict": "く", "stem": "き", "masu": "き", "te": "き", "ta": "き", "nai": "こ", "nai_stem": "こ",
             "pot": "こ", "vol": "こ", "ba": "く", "passive": "こ", "tara": "き"}

_tok = None


def _tokenizer():
    global _tok
    if _tok is None:
        from janome.tokenizer import Tokenizer
        _tok = Tokenizer()
    return _tok


def classify(word):
    """品詞を返す（godan/ichidan/suru/kuru/i-adj/na-adj/noun）。判定できなければ None。"""
    if word == "する" or (len(word) > 2 and word.endswith("する")):
        return "suru"  # janome は単独の「する」を 五段・ラ行 と誤判定する
    if word in ("来る", "くる"):
        return "kuru"
    if not re.fullmatch(r"[ぁ-んァ-ヶー一-鿿々]+", word):
        return None  # 日本語でない（英字など）は janome が固有名詞にしてしまう
    toks = list(_tokenizer().tokenize(word))
    if len(toks) != 1:
        return None
    t = toks[0]
    pos = t.part_of_speech.split(",")
    if pos[0] == "動詞" and pos[1] == "自立":
        if t.infl_type.startswith("五段"):
            return "godan"
        if t.infl_type == "一段":
            return "ichidan"
        return None
    if pos[0] == "形容詞":
        return "i-adj"
    if pos[:2] == ["名詞", "形容動詞語幹"]:
        return "na-adj"
    if pos[:2] in (["名詞", "一般"], ["名詞", "固有名詞"]):
        return "noun"
    return None


def _verb(word, cls):
    if cls == "suru":
        pre = word[:-2]
        return {k: pre + v for k, v in SURU.items()}
    if cls == "kuru":
        head = "来" if word.startswith("来") else None
        return {k: (head + v if head else KURU_KANA[k] + v) for k, v in KURU.items()}
    if cls == "ichidan":
        b = word[:-1]
        return {"dict": word, "stem": b, "masu": b + "ます", "te": b + "て", "ta": b + "た", "nai": b + "ない",
                "nai_stem": b, "pot": b + "られる", "vol": b + "よう", "ba": b + "れば", "passive": b + "られる",
                "tara": b + "たら"}
    b, end = word[:-1], word[-1]
    a, i, e, o = GODAN_ROW[end]
    te = "行って" if word in ("行く", "いく") else b + GODAN_TE[end]
    ta = te[:-1] + ("だ" if te.endswith("で") else "た")
    nai = "ない" if word == "ある" else b + a + "ない"
    return {"dict": word, "stem": b + i, "masu": b + i + "ます", "te": te, "ta": ta, "nai": nai, "nai_stem": b + a,
            "pot": b + e + "る", "vol": b + o + "う", "ba": b + e + "ば", "passive": b + a + "れる", "tara": ta + "ら"}


def conjugate(word, cls):
    """品詞に応じた活用形の辞書を返す。"""
    if cls in ("godan", "ichidan", "suru", "kuru"):
        return _verb(word, cls)
    if cls == "i-adj":
        s = "よ" if word == "いい" else word[:-1]
        return {"dict": word, "stem": s, "desu": word + "です", "kunai": s + "くない", "katta": s + "かった",
                "kunakatta": s + "くなかった", "kute": s + "くて", "ku": s + "く", "kereba": s + "ければ",
                "sou": s + ("さそう" if word == "いい" else "そう")}
    base = {"dict": word, "da": word + "だ", "desu": word + "です", "janai": word + "じゃない",
            "datta": word + "だった", "janakatta": word + "じゃなかった", "de": word + "で", "nara": word + "なら"}
    if cls == "na-adj":
        return dict(base, na=word + "な", ni=word + "に", sou=word + "そう")
    return dict(base, no=word + "の")
