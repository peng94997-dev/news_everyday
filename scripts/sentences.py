"""句子本：句子解析で保存した文を user/sentences.md に保存し、単語帳と同じ間隔で復習する。"""
import re
from pathlib import Path

from lesson import USER_DIR, next_review

SENTENCES_PATH = USER_DIR / "sentences.md"
MAX_LEN = 200
HEADER = "# 句子本\n\n> 在句子解析页保存的句子，也可以直接编辑本文件：每个 `## ` 标题是一句，下面是它的信息。\n"
FIELDS = [("zh", "中文"), ("added", "添加日期"), ("level", "熟练度"), ("due", "下次复习")]


SENT_HEAD = re.compile(r"^##(?!#)\s*(.+)$")  # 「## 文」（「##文」も可）
FIELD = re.compile(r"^- (中文|添加日期|熟练度|下次复习)\s*[：:]\s*(.*)$")  # 半角コロンも可


class Book(list):
    """句子の一覧。head は最初の「## 」より前の行（手で書いた説明などをそのまま残す）。"""
    head = None


def normalize(s):
    """改行・タブ・半角スペースを 1 つの半角スペースにまとめる（全角スペースは日本語の一部なので残す）。"""
    return re.sub(r"[ \t\r\n]+", " ", s or "").strip()


def _trim(lines):
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def load_sentences(path):
    """各項目は {text, zh, added, level, due}。認識できない行は _extra に入れ、保存時にそのまま書き戻す。"""
    path = Path(path)
    book = Book()
    if not path.exists():
        return book
    label2key = {label: key for key, label in FIELDS}
    head, cur, in_section = [], None, False
    for line in path.read_text().splitlines():
        m = SENT_HEAD.match(line)
        if m:
            cur, in_section = {"text": normalize(m.group(1)), "_extra": []}, False
            book.append(cur)
            continue
        if cur is None:
            head.append(line)
            continue
        f = None if in_section else FIELD.match(line)
        if f and label2key[f.group(1)] not in cur:
            cur[label2key[f.group(1)]] = f.group(2).strip()
        else:
            if line.startswith("#"):
                in_section = True  # 「# 笔记」「### 例句」以降は文の項目として読まない
            cur["_extra"].append(line)
    book.head = _trim(head) or None
    for x in book:  # 手で編集されて欠けた項目は既定値で補う
        x.setdefault("zh", "")
        x.setdefault("added", "")
        x["level"] = int(x["level"]) if str(x.get("level", "")).isdigit() else 0
        x.setdefault("due", x["added"])
        if not _trim(x["_extra"]):
            del x["_extra"]
    return book


def public(items):
    """API で返す形（内部用の _extra を除く）。"""
    return [{k: v for k, v in x.items() if not k.startswith("_")} for x in items]


def save_sentences(path, items):
    head = getattr(items, "head", None)
    out = ["\n".join(head) + "\n" if head else HEADER]
    for x in items:
        out.append(f"## {x['text']}")
        for key, label in FIELDS:
            v = str(x.get(key, "")).strip()
            if v:
                out.append(f"- {label}：{v}")
        out += x.get("_extra", [])
        out.append("")
    Path(path).write_text("\n".join(out))


def add_sentence(items, text, zh, today):
    """先頭に追加。既にあれば何もしないで False。空・長すぎは ValueError。"""
    text, zh = normalize(text), normalize(zh)
    if not text:
        raise ValueError("句子不能为空")
    if len(text) > MAX_LEN:
        raise ValueError(f"句子最多 {MAX_LEN} 个字")
    if any(x["text"] == text for x in items):
        return False
    d = today.isoformat()
    items.insert(0, {"text": text, "zh": zh, "added": d, "level": 0, "due": d})
    return True


def _find(items, text):
    text = normalize(text)
    return next((x for x in items if x["text"] == text), None)


def delete_sentence(items, text):
    """削除する。その文の下にある「# 」見出しの節（手書きのメモ）は前の文（なければ先頭）へ移して残す。"""
    x = _find(items, text)
    if x is None:
        return False
    extra = x.get("_extra", [])
    cut = next((i for i, line in enumerate(extra) if line.startswith("# ")), None)
    if cut is not None:
        keep, i = [""] + extra[cut:], items.index(x)
        if i > 0:
            items[i - 1].setdefault("_extra", []).extend(keep)
        elif hasattr(items, "head"):
            items.head = (items.head or HEADER.rstrip("\n").split("\n")) + keep
    items.remove(x)
    return True


def review_sentence(items, text, grade, today):
    x = _find(items, text)
    if x is None:
        return False
    x["level"], x["due"] = next_review(x["level"], grade, today)
    return True


def due_count(items, today):
    d = today.isoformat()
    return sum(1 for x in items if x["due"] and x["due"] <= d)
