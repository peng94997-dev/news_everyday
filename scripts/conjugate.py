"""変形脳図：日常語の品詞を判定し、規則で活用させ、場面ごとのテンプレート例文を作る（AI は使わない）。

fetch_news.py から呼ばれる。このモジュールは fetch_news を import しない（注音関数は引数で受け取る）。
"""
import json, re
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


RULE = "rule"  # 規則（お〜になる／お〜する）で作る
# 特殊な敬語：原形 → (尊敬, 尊敬ます形, 謙譲, 謙譲ます形)。None は「その形は無い」
KEIGO = {
    "行く": ("いらっしゃる", "いらっしゃいます", "参る", "参ります"),
    "来る": ("いらっしゃる", "いらっしゃいます", "参る", "参ります"),
    "くる": ("いらっしゃる", "いらっしゃいます", "参る", "参ります"),
    "いる": ("いらっしゃる", "いらっしゃいます", "おる", "おります"),
    "食べる": ("召し上がる", "召し上がります", "いただく", "いただきます"),
    "飲む": ("召し上がる", "召し上がります", "いただく", "いただきます"),
    "見る": ("ご覧になる", "ご覧になります", "拝見する", "拝見します"),
    "する": ("なさる", "なさいます", "いたす", "いたします"),
    "言う": ("おっしゃる", "おっしゃいます", "申す", "申します"),
    "聞く": (RULE, RULE, "伺う", "伺います"),
    "寝る": ("お休みになる", "お休みになります", None, None),
}


def _keigo(word, cls, stem):
    """(hon, hon_masu, hum, hum_masu)。作れないものは None（お見になる のような誤りを作らない）。"""
    pre, base = (word[:-2], "する") if cls == "suru" else ("", word)
    entry = KEIGO.get(base)
    rule_ok = not (cls == "ichidan" and len(stem) == 1)
    rule = ("お" + stem + "になる", "お" + stem + "になります", "お" + stem + "する", "お" + stem + "します")
    out = []
    for i in range(4):
        v = entry[i] if entry else RULE
        if v == RULE:
            v = rule[i] if rule_ok else None
        out.append(pre + v if v else None)
    return dict(zip(("hon", "hon_masu", "hum", "hum_masu"), out))


def _verb_n4(word, cls, c):
    """N4 の形：命令・禁止・使役・〜すぎる・敬語。"""
    if cls == "suru":
        pre = word[:-2]
        imp, caus = pre + "しろ", pre + "させる"
    elif cls == "kuru":
        head = "来" if word.startswith("来") else "こ"
        imp, caus = head + "い", head + "させる"
    elif cls == "ichidan":
        imp, caus = word[:-1] + "ろ", word[:-1] + "させる"
    else:
        imp, caus = word[:-1] + GODAN_ROW[word[-1]][2], c["nai_stem"] + "せる"
    return dict({"imp": imp, "proh": c["dict"] + "な", "caus": caus, "sugiru": c["stem"] + "すぎる"},
                **_keigo(word, cls, c["stem"]))


def _verb(word, cls):
    c = _verb_base(word, cls)
    return dict(c, **_verb_n4(word, cls, c))


def _verb_base(word, cls):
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
                "sou": s + ("さそう" if word == "いい" else "そう"), "sa": s + "さ", "sugiru": s + "すぎる",
                "sugimasu": s + "すぎます"}
    base = {"dict": word, "da": word + "だ", "desu": word + "です", "janai": word + "じゃない",
            "datta": word + "だった", "janakatta": word + "じゃなかった", "de": word + "で", "nara": word + "なら"}
    if cls == "na-adj":
        return dict(base, na=word + "な", ni=word + "に", sou=word + "そう", sugiru=word + "すぎる",
                    sugimasu=word + "すぎます")
    return dict(base, no=word + "の")


# ---- 脳図データ ----------------------------------------------------------------
FORMS_PATH = ROOT / "data" / "conjugation_forms.json"
WORDS_PATH = ROOT / "data" / "everyday_words.json"
VERB_CLS = ("godan", "ichidan", "suru", "kuru")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
CONTEXT_KEYS = ("obj", "obj_ga", "subj", "causee")  # 例文の文脈（強調しない）


def _derived(cls, c):
    """テンプレート用の派生形（ません・たい・ないで など）。"""
    if cls in ("na-adj", "noun"):
        return {"deshita": c["dict"] + "でした", "janakatta_desu": c["janakatta"] + "です"}
    if cls not in VERB_CLS:
        return {}
    s, nai = c["stem"], c["nai"]
    return {"masen": s + "ません", "mashita": s + "ました", "tai": s + "たい", "takunai": s + "たくない",
            "mashou": s + "ましょう", "masenka": s + "ませんか", "naide": nai + "で", "nakatta": nai[:-1] + "かった",
            "pot_nai": c["pot"][:-1] + "ない", "passive_ta": c["passive"][:-1] + "た",
            "nasai": s + "なさい", "caus_te": c["caus"][:-1] + "て", "teoku": c["te"] + "おく",
            "teoku_masu": c["te"] + "おきます", "temiru": c["te"] + "みる", "temitai": c["te"] + "みたい",
            "teshimau": c["te"] + "しまう", "teshimatta": c["te"] + "しまった", "sugita": s + "すぎた",
            "sugi_naide": s + "すぎないで"}


# 来る の派生形の読み（janome は 来られる の 来 を「きた」と読むので、規則表から付ける）
KURU_DERIVED = {"masen": "き", "mashita": "き", "tai": "き", "takunai": "き", "mashou": "き", "masenka": "き",
                "naide": "こ", "nakatta": "こ", "pot_nai": "こ", "passive_ta": "こ",
                "imp": "こ", "caus": "こ", "caus_te": "こ", "proh": "く", "sugiru": "き", "nasai": "き", "teoku": "き",
                "teoku_masu": "き", "temiru": "き", "temitai": "き", "teshimau": "き", "teshimatta": "き",
                "sugita": "き", "sugi_naide": "き"}


# 例文の文脈・定型部分の読み（janome は 雨→う、水→すい、一人→いちにん などと誤読するので固定で持つ）
KNOWN = {"毎日": "まいにち", "今日": "きょう", "昨日": "きのう", "今": "いま", "前": "まえ", "後": "あと", "電話": "でんわ",
         "一人": "ひとり", "一緒": "いっしょ", "大丈夫": "だいじょうぶ", "友達": "ともだち", "妹": "いもうと",
         "先生": "せんせい", "名前": "なまえ", "母": "はは", "日記": "にっき", "英語": "えいご", "手紙": "てがみ",
         "窓": "まど", "水": "みず", "本": "ほん", "映画": "えいが", "音楽": "おんがく", "学校": "がっこう",
         "宿題": "しゅくだい", "日本語": "にほんご", "海": "うみ", "家": "いえ", "雨": "あめ", "飯": "はん", "人": "ひと",
         "外": "そと", "天気": "てんき", "町": "まち", "私": "わたし", "雪": "ゆき"}
KNOWN.update({"子": "こ", "覧": "らん", "拝見": "はいけん", "明日": "あした"})
KNOWN_OKURI = {"教え": ("教", "おし"), "思": ("思", "おも"), "好き": ("好", "す"), "話を": ("話", "はなし"),
               "話し": ("話", "はな"), "行き": ("行", "い"), "寝": ("寝", "ね"), "言わ": ("言", "い"),
               "早く": ("早", "はや"), "比べ": ("比", "くら"), "休み": ("休", "やす"), "参": ("参", "まい"),
               "伺": ("伺", "うかが"), "申": ("申", "もう"),
               "召し上が": [("召", "め"), ("し", ""), ("上", "あ"), ("が", "")]}
KANJI = re.compile(r"[一-鿿々]")


def known_ruby(text):
    """固定の読み表で注音する。表に無い漢字があれば KeyError。"""
    out, i = [], 0
    keys = sorted(list(KNOWN) + list(KNOWN_OKURI), key=len, reverse=True)
    while i < len(text):
        k = next((k for k in keys if text.startswith(k, i)), None)
        if k in KNOWN:
            out.append([k, KNOWN[k]])
        elif k:
            v = KNOWN_OKURI[k]
            if isinstance(v, list):  # 複数の読み（召(め)し上(あ)が）
                out += [list(p) for p in v]
            else:
                kj, r = v
                out += [[kj, r], [k[len(kj):], ""]] if len(k) > len(kj) else [[kj, r]]
        elif KANJI.match(text[i]):
            raise KeyError(text[i])
        else:
            out.append([text[i], ""])
        i += len(k) if k else 1
    merged = []
    for t, r in out:  # 読みの無い連続部分はまとめる
        if merged and not r and not merged[-1][1]:
            merged[-1][0] += t
        elif t:
            merged.append([t, r])
    return merged


def _stem_reading(entry):
    """単語の漢字部分とその読み（降る/ふる → 降・ふ、勉強する/べんきょうする → 勉強・べんきょう）。"""
    w, k = entry["word"], entry.get("kana", "")
    n = 0
    while n < min(len(w), len(k)) and w[-1 - n] == k[-1 - n]:
        n += 1
    head, reading = w[:len(w) - n], k[:len(k) - n]
    return (head, reading) if head and reading and all(KANJI.match(c) for c in head) else None


def _ruby_for(text, key, cls, ruby_fn, stem=None):
    if key and cls == "kuru" and text.startswith("来"):
        reading = KURU_KANA.get(key) or KURU_DERIVED.get(key)
        if reading:
            return [["来", reading]] + ([[text[1:], ""]] if text[1:] else [])
    if key and key not in CONTEXT_KEYS and stem:
        pre = "お" if text.startswith("お" + stem[0]) else ""  # お書きになる
        body = text[len(pre):]
        if body.startswith(stem[0]) and not KANJI.search(body[len(stem[0]):]):
            rest = body[len(stem[0]):]  # 活用形：単語自身の読みを使う
            return ([[pre, ""]] if pre else []) + [[stem[0], stem[1]]] + ([[rest, ""]] if rest else [])
    try:
        return known_ruby(text)
    except KeyError:
        return ruby_fn(text)


def _segments(template, values, ruby_fn, cls=None, stem=None):
    """テンプレートを片段に分ける。活用形の占位符だけ hit=True。"""
    segs, pos = [], 0
    for m in PLACEHOLDER.finditer(template):
        segs.append((template[pos:m.start()], None))
        segs.append((values[m.group(1)], m.group(1)))
        pos = m.end()
    segs.append((template[pos:], None))
    merged = []  # (text, key)；key が None・文脈キーなら強調しない
    for text, key in segs:
        if not text:
            continue
        plain = key is None or key in CONTEXT_KEYS
        if merged and plain and (merged[-1][1] is None or merged[-1][1] in CONTEXT_KEYS):
            merged[-1] = (merged[-1][0] + text, None)
        else:
            merged.append((text, None if plain else key))
    return [{"text": t, "ruby": _ruby_for(t, k, cls, ruby_fn, stem), "hit": k is not None} for t, k in merged]


def build_map(entry, forms, ruby_fn):
    """1 語分の脳図データ（変形 → 場面 → 例文の片段）。"""
    word = entry["word"]
    cls = classify(word)
    c = conjugate(word, cls)
    obj = entry.get("obj", "")
    # 可能形は「宿題ができる」のように が を使う（人が目的語のときは を のまま：友達を待てる）
    obj_ga = obj[:-1] + "が" if obj.endswith("を") and not entry.get("animate") else obj
    stem = _stem_reading(entry)
    causee = "子どもに" if obj.endswith("を") else "子どもを"  # 使役：他動詞は に、自動詞は を
    values = dict(c, **_derived(cls, c), obj=obj, obj_ga=obj_ga, subj=entry.get("subj", "これは"), causee=causee)
    out = []
    for f in forms["verb" if cls in VERB_CLS else cls]:
        uses = []
        src = [{"scene": "被…", "template": t} for t in entry.get("passive", [])] if f.get("from_word") else f["uses"]
        for u in src:  # 受身は不自然な例文になりやすいので、単語ごとに用意したものだけ
            needs = u.get("needs") or []
            needs = [needs] if isinstance(needs, str) else needs
            if "volitional" in needs and not entry.get("volitional"):
                continue  # 自分でしない動作（降る など）に「〜てください」は作らない
            if "object" in needs and not entry.get("obj", "").endswith("を"):
                continue
            if "humble" in needs and entry.get("humble") is False:
                continue  # お走りします のような謙譲語は作らない
            if any(values.get(k) is None for k in PLACEHOLDER.findall(u["template"])):
                continue  # 作れない形（お見になる など）は出さない
            scene = u.get("state_scene") if entry.get("te_iru") == "state" and u.get("state_scene") else u["scene"]
            uses.append({"scene": scene, "segments": _segments(u["template"], values, ruby_fn, cls, stem)})
        if uses:
            key = PLACEHOLDER.fullmatch(f["form"]).group(1)
            text = values[key]
            if text is None:
                continue
            out.append({"id": f["id"], "level": f["level"], "name": f["name"], "how": f["how"], "text": text,
                        "ruby": _ruby_for(text, key, cls, ruby_fn, stem), "uses": uses})
    return {"word": word, "kana": entry.get("kana", ""), "zh": entry.get("zh", ""), "cls": cls,
            "cls_zh": CLS_ZH[cls], "forms": out}


def build_all(words, forms, ruby_fn, log=print):
    out = []
    for e in words:
        if classify(e["word"]) is None:
            log(f"变形脑图：无法判断「{e['word']}」的词类，已跳过")
            continue
        out.append(build_map(e, forms, ruby_fn))
    return out


def write_page(news_dir, ruby_fn, base_css, log=print):
    """conjugation.html を書き出す（データは埋め込み、サーバー無しで開ける）。"""
    words = json.loads(WORDS_PATH.read_text())
    forms = json.loads(FORMS_PATH.read_text())
    data = json.dumps({"words": build_all(words, forms, ruby_fn, log)}, ensure_ascii=False).replace("</", "<\\/")
    out = Path(news_dir) / "conjugation.html"
    out.write_text(CONJUGATION_TEMPLATE.replace("/*__BASE_CSS__*/", base_css).replace("/*__DATA__*/null", data))
    return out


CONJUGATION_TEMPLATE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>变形脑图</title>
<style>
/*__BASE_CSS__*/
.wrap { max-width: 1240px; }
.bar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; margin: 18px 0 12px; }
.bar label { font-size: 14px; display: flex; gap: 6px; align-items: center; cursor: pointer; }
.layout { display: grid; grid-template-columns: 170px minmax(0, 1fr); gap: 16px; }
.words { display: flex; flex-direction: column; gap: 4px; }
.words .h { font-size: 12px; color: var(--muted); margin: 4px 0; }
.words button { text-align: left; font: inherit; border: 1px solid transparent; background: none; color: var(--text);
  padding: 6px 10px; border-radius: 8px; cursor: pointer; }
.words button small { color: var(--muted); margin-left: 6px; font-size: 11px; }
.words button[aria-pressed="true"] { background: var(--accent); color: var(--bg); }
.words button[aria-pressed="true"] small { color: var(--bg); opacity: .7; }
.canvas { overflow-x: auto; background: var(--surface); border: 1px solid var(--line); border-radius: 14px; padding: 18px; min-height: 320px; }
.tree { display: flex; align-items: flex-start; width: max-content; }
.tree > .link { margin-top: 38px; }
.frow { align-items: flex-start; }
.frow > .fnode { margin-top: 0; }
.root { border: 2px solid var(--accent); border-radius: 14px; padding: 12px 16px; text-align: center; background: var(--bg); }
.root .w { font-size: 26px; font-weight: 700; line-height: 1.9; }
.root .m { font-size: 12px; color: var(--muted); }
.link { width: 26px; border-top: 2px solid var(--line); flex-shrink: 0; }
.forms { display: flex; flex-direction: column; gap: 8px; border-left: 2px solid var(--line); padding-left: 0; }
.frow { display: flex; }
.frow::before { margin-top: 22px; }
.frow > .link { margin-top: 22px; }
.frow::before { content: ""; width: 16px; border-top: 2px solid var(--line); flex-shrink: 0; }
.fnode { font: inherit; color: var(--text); background: var(--surface); border: 1px solid var(--line); border-radius: 10px;
  padding: 4px 12px; cursor: pointer; text-align: left; white-space: nowrap; }
.fnode .t { font-size: 18px; font-weight: 700; line-height: 2; }
.fnode .n { font-size: 11px; color: var(--muted); margin-left: 6px; }
.fnode .lv { font-size: 10px; margin-left: 4px; padding: 0 5px; border-radius: 5px; background: var(--evt-soft); color: var(--evt); }
.fnode[aria-expanded="true"] { border-color: var(--evt); background: var(--evt-soft); }
.uses { display: flex; flex-direction: column; gap: 6px; border-left: 2px solid var(--evt); padding: 4px 0 4px 12px; margin-left: 0; }
.uses .how { font-size: 12px; color: var(--muted); max-width: 460px; white-space: normal; }
.use { white-space: nowrap; }
.use .s { color: var(--evt); font-weight: 600; font-size: 13px; margin-right: 8px; }
.use .e { font-size: 16px; line-height: 2.1; }
.use mark { background: #f3d36b88; color: inherit; border-radius: 3px; padding: 0 1px; }
.empty { color: var(--muted); }
@media (max-width: 720px) { .layout { grid-template-columns: 1fr; }
  .words { flex-direction: row; flex-wrap: nowrap; overflow-x: auto; padding-bottom: 6px; }
  .words .h { display: none; } .words button { white-space: nowrap; flex-shrink: 0; } }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div><h1>变形脑图</h1><div class="sub">从一个单词出发，看它的各种变形和用法。例句由模板生成。</div></div>
    <div style="display:flex;gap:10px;flex-wrap:wrap"><a class="navlink" href="index.html">新闻</a>
      <a class="navlink" href="lesson.html">今日一课</a><a class="navlink" href="analyze.html">句子解析</a>
      <a class="navlink" href="vocab.html">单词本</a></div>
  </header>
  <div class="bar">
    <label><input type="checkbox" id="n4"> 显示 N4 变形</label>
    <button class="btn" id="all">全部展开</button>
  </div>
  <div class="layout">
    <nav class="words" id="words"></nav>
    <div class="canvas"><div id="tree"></div></div>
  </div>
</div>
<script>
const DATA = /*__DATA__*/null;
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const ruby = (pairs, text) => pairs && pairs.length
  ? pairs.map(([t, r]) => r ? `<ruby>${esc(t)}<rt>${esc(r)}</rt></ruby>` : esc(t)).join("") : esc(text);
const store = { get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
                set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} } };
const words = (DATA && DATA.words) || [];
let cur = 0, open = new Set(), n4 = store.get("conj-n4") === "1";

function shown(w) { return w.forms.filter(f => n4 || f.level === "N5"); }

function renderWords() {
  $("#words").innerHTML = `<div class="h">常用词</div>` + words.map((w, i) =>
    `<button data-i="${i}" aria-pressed="${i === cur}">${esc(w.word)}<small>${esc(w.zh)}</small></button>`).join("");
  document.querySelectorAll("[data-i]").forEach(b => b.onclick = () => {
    cur = +b.dataset.i; open.clear(); location.hash = encodeURIComponent(words[cur].word); render(); });
}

function renderTree() {
  const w = words[cur];
  if (!w) { $("#tree").innerHTML = `<div class="empty">没有单词数据</div>`; return; }
  const fs = shown(w);
  $("#tree").innerHTML = `<div class="tree"><div class="root"><div class="w" lang="ja">${esc(w.word)}</div>
    <div class="m">${esc(w.kana)} · ${esc(w.zh)} · ${esc(w.cls_zh)}</div></div><div class="link"></div>
    <div class="forms">${fs.map(f => {
      const o = open.has(f.id);
      return `<div class="frow"><button class="fnode" data-f="${esc(f.id)}" aria-expanded="${o}">
          <span class="t" lang="ja">${ruby(f.ruby, f.text)}</span><span class="n">${esc(f.name)} ${o ? "▾" : "▸"}</span>
          ${f.level === "N4" ? `<span class="lv">N4</span>` : ""}</button>
        ${o ? `<div class="link"></div><div class="uses"><div class="how">${esc(f.how)}</div>${f.uses.map(u =>
          `<div class="use"><span class="s">${esc(u.scene)}</span><span class="e" lang="ja">${u.segments.map(s =>
            s.hit ? `<mark>${ruby(s.ruby, s.text)}</mark>` : ruby(s.ruby, s.text)).join("")}</span></div>`).join("")}</div>` : ""}
        </div>`; }).join("")}</div></div>`;
  document.querySelectorAll("[data-f]").forEach(b => b.onclick = () => {
    const id = b.dataset.f; open.has(id) ? open.delete(id) : open.add(id); renderTree(); syncAll(); });
  syncAll();
}

function syncAll() {
  const w = words[cur]; const all = w && shown(w).every(f => open.has(f.id));
  $("#all").textContent = all ? "全部收起" : "全部展开";
}

function render() { renderWords(); renderTree(); }

$("#n4").checked = n4;
$("#n4").onchange = e => { n4 = e.target.checked; store.set("conj-n4", n4 ? "1" : "0"); renderTree(); };
$("#all").onclick = () => { const w = words[cur]; if (!w) return; const fs = shown(w);
  if (fs.every(f => open.has(f.id))) open.clear(); else fs.forEach(f => open.add(f.id)); renderTree(); };
const fromHash = words.findIndex(w => w.word === decodeURIComponent(location.hash.slice(1)));
if (fromHash >= 0) cur = fromHash;
render();
</script>
</body>
</html>
"""
