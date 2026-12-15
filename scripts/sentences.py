"""句子本：句子解析で保存した文を user/sentences.md に保存し、単語帳と同じ間隔で復習する。"""
import re
from pathlib import Path

from lesson import USER_DIR, next_review

SENTENCES_PATH = USER_DIR / "sentences.md"
MAX_LEN = 200
HEADER = "# 句子本\n\n> 在句子解析页保存的句子，也可以直接编辑本文件：每个 `## ` 标题是一句，下面是它的信息。\n"
FIELDS = [("zh", "中文"), ("added", "添加日期"), ("level", "熟练度"), ("due", "下次复习")]


def normalize(s):
    """空白をまとめて 1 行にする（Markdown の構造を壊さないように）。"""
    return re.sub(r"\s+", " ", s or "").strip()


def load_sentences(path):
    path = Path(path)
    if not path.exists():
        return []
    label2key = {label: key for key, label in FIELDS}
    items, cur = [], None
    for line in path.read_text().splitlines():
        if line.startswith("## "):
            cur = {"text": line[3:].strip()}
            items.append(cur)
        elif cur is not None and line.startswith("- ") and "：" in line:
            label, value = line[2:].split("：", 1)
            if label.strip() in label2key:
                cur[label2key[label.strip()]] = value.strip()
    for x in items:  # 手で編集されて欠けた項目は既定値で補う
        x.setdefault("zh", "")
        x.setdefault("added", "")
        x["level"] = int(x["level"]) if str(x.get("level", "")).isdigit() else 0
        x.setdefault("due", x["added"])
    return items


def save_sentences(path, items):
    out = [HEADER]
    for x in items:
        out.append(f"## {x['text']}")
        for key, label in FIELDS:
            v = str(x.get(key, "")).strip()
            if v:
                out.append(f"- {label}：{v}")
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
    x = _find(items, text)
    if x is None:
        return False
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
