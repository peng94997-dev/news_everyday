# 变形脑图 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 新页面 `conjugation.html`：从一个日常单词出发，从左往右展开它的各种变形，以及每种变形的使用场景和模板例句（带注音）。默认只显示 N5，N4 用开关打开。全部在本机生成，不用 AI。

**Architecture:** 新模块 `scripts/conjugate.py` 负责判断词类（janome 加按词面的例外）、按规则变形、用模板套出场景例句，并写出页面。`data/conjugation_forms.json` 是变形和场景模板表，`data/everyday_words.json` 是精选日常词。`fetch_news.build()` 调用它生成页面，数据嵌入 HTML，不需要服务就能打开。

**Tech Stack:** Python 3（`/opt/miniconda3/bin/python3`）、janome、标准库 unittest、原生 HTML/CSS/JS。

**Spec:** `docs/superpowers/specs/2026-11-30-conjugation-mindmap-design.md`

## Global Constraints

- 测试命令：`cd /Users/cs-pc-027/Documents/projects/news_everyday && /opt/miniconda3/bin/python3 -m unittest discover -s tests -v`
- 不新增依赖，不调用 AI 或网络服务。
- 只放精选的日常词，单词本里的词不进脑图。
- 「する」「来る」「〜する」按词面判断，不信 janome 的活用类型（单独输入「する」时，janome 会误判为 `五段・ラ行`）。
- 默认只显示 N5；N4 开关状态存在 localStorage，读写都要用 try/catch 包住。
- 变形和例句都带注音；「来る」写汉字，注音要分清 き／こ／く。
- 页面数据嵌入 HTML，直接打开文件（file://）也能用；页面里不使用 `fetch(`。

## Review Focus

1. **`everyday_words.json` 里有判断不了词类的词**（拼错，或者不是动词、形容词、名词）→ 跳过这个词并打印警告，页面照常生成。→ Task 2 `test_unclassifiable_word_skipped`
2. **非主动动作的动词**（比如「降る」）→ 不出现「〜てください」「〜たい」「〜ましょう」这类例句。→ Task 2 `test_nonvolitional_skips_requests`
3. **例句里的高亮** → 只高亮变形本身；高亮信息在 Python 里按片段算好，不在 JS 里做字符串替换（加了注音标签后替换会出错）。→ Task 2 `test_example_segments`
4. **直接双击打开 `conjugation.html`**（没开服务）→ 页面完整可用。→ Task 3 `test_page_is_self_contained` + 浏览器检查
5. **localStorage 被禁用**（隐私模式）→ 页面照常显示，N4 开关只是不记住状态。→ Task 3 浏览器检查（在控制台把 localStorage 换成会抛错的对象后刷新）

---

### Task 1: 判断词类与变形规则

**Files:**
- Create: `scripts/conjugate.py`
- Test: `tests/test_conjugate.py`

**Interfaces:**
- Produces:
  - `classify(word: str) -> str | None`：返回值是 `"godan"`、`"ichidan"`、`"suru"`、`"kuru"`、`"i-adj"`、`"na-adj"`、`"noun"` 之一，判断不了时返回 `None`。
    - 先按词面判断：`する` 或以 `する` 结尾 → `suru`；`来る` 或 `くる` → `kuru`。
    - 其余用 janome，只看整个词是一个 token 的情况：
      - `動詞` 且活用类型以 `五段` 开头 → `godan`；活用类型是 `一段` → `ichidan`
      - `形容詞` → `i-adj`
      - `名詞,形容動詞語幹` → `na-adj`
      - `名詞,一般` 或 `名詞,固有名詞` → `noun`
  - `CLS_ZH: dict[str, str]`：`godan` 五段动词、`ichidan` 一段动词、`suru` する动词、`kuru` 来る（不规则）、`i-adj` い形容词、`na-adj` な形容词（形容动词）、`noun` 名词。
  - `conjugate(word: str, cls: str) -> dict[str, str]`，返回的键按词类：
    - **动词**：`dict, stem`（ます词干）`, masu, te, ta, nai`（如 書かない）`, nai_stem`（如 書か）`, pot, vol, ba, tara, passive`
    - **い形容词**：`dict, stem, kunai, katta, kunakatta, kute, ku, kereba, sou`
    - **な形容词**：`dict, da, desu, janai, datta, janakatta, na, de, ni, nara, sou`
    - **名词**：`dict, da, desu, janai, datta, janakatta, no, de, nara`

- [ ] **Step 1: 写失败的测试**（期望值就是规则的定义）

```python
VERBS = {  # word: (te, ta, nai, masu, pot, vol, ba, passive)
 "書く": ("書いて","書いた","書かない","書きます","書ける","書こう","書けば","書かれる"),
 "泳ぐ": ("泳いで","泳いだ","泳がない","泳ぎます","泳げる","泳ごう","泳げば","泳がれる"),
 "話す": ("話して","話した","話さない","話します","話せる","話そう","話せば","話される"),
 "待つ": ("待って","待った","待たない","待ちます","待てる","待とう","待てば","待たれる"),
 "死ぬ": ("死んで","死んだ","死なない","死にます","死ねる","死のう","死ねば","死なれる"),
 "遊ぶ": ("遊んで","遊んだ","遊ばない","遊びます","遊べる","遊ぼう","遊べば","遊ばれる"),
 "飲む": ("飲んで","飲んだ","飲まない","飲みます","飲める","飲もう","飲めば","飲まれる"),
 "買う": ("買って","買った","買わない","買います","買える","買おう","買えば","買われる"),
 "帰る": ("帰って","帰った","帰らない","帰ります","帰れる","帰ろう","帰れば","帰られる"),
 "行く": ("行って","行った","行かない","行きます","行ける","行こう","行けば","行かれる"),
 "食べる": ("食べて","食べた","食べない","食べます","食べられる","食べよう","食べれば","食べられる"),
 "起きる": ("起きて","起きた","起きない","起きます","起きられる","起きよう","起きれば","起きられる"),
 "する": ("して","した","しない","します","できる","しよう","すれば","される"),
 "勉強する": ("勉強して","勉強した","勉強しない","勉強します","勉強できる","勉強しよう","勉強すれば","勉強される"),
 "来る": ("来て","来た","来ない","来ます","来られる","来よう","来れば","来られる"),
}
def test_verbs(self):                 # 逐个 subTest：classify 不为 None，conjugate 的 te/ta/nai/masu/pot/vol/ba/passive 等于上表
def test_aru_negative(self):          # conjugate("ある","godan")["nai"] == "ない"，te == "あって"
def test_tara(self):                  # 書く→書いたら；泳ぐ→泳いだら；来る→来たら
def test_classify(self):              # 帰る→godan，食べる→ichidan，する→suru，勉強する→suru，来る→kuru，高い/いい→i-adj，静か→na-adj，学生→noun，"xyzq"→None
def test_i_adj(self):                 # 高い: kunai 高くない, katta 高かった, kunakatta 高くなかった, kute 高くて, ku 高く, kereba 高ければ, sou 高そう
def test_ii_exception(self):          # いい: kunai よくない, katta よかった, kute よくて, kereba よければ, sou よさそう；dict 仍为 いい
def test_na_adj(self):                # 静か: janai 静かじゃない, na 静かな, ni 静かに, datta 静かだった, nara 静かなら, sou 静かそう
def test_noun(self):                  # 学生: janai 学生じゃない, no 学生の, de 学生で, janakatta 学生じゃなかった
```

- [ ] **Step 2: 运行测试，确认失败**
- [ ] **Step 3: 在 `scripts/conjugate.py` 实现 `classify`、`CLS_ZH`、`conjugate`**（五段动词按最后一个假名查表，单独处理 行く、ある；一段动词去掉 る；する、来る 单独写一张表；`〜する` 用前缀加 する 的各形）
- [ ] **Step 4: 运行全部测试**
- [ ] **Step 5: Commit**：`feat: conjugation rules`

---

### Task 2: 变形场景表、日常词表和脑图数据

**Files:**
- Create: `data/conjugation_forms.json`、`data/everyday_words.json`
- Modify: `scripts/conjugate.py`
- Test: `tests/test_conjugate.py`

**Interfaces:**
- Consumes: `classify`、`conjugate`、`CLS_ZH`
- Produces:
  - `FORMS_PATH`、`WORDS_PATH`（在 `ROOT / "data"` 下）
  - **`conjugation_forms.json` 的格式**：`{"verb": [...], "i-adj": [...], "na-adj": [...], "noun": [...]}`
    - 每个变形：`{"id", "level": "N5"|"N4", "name", "how", "form": "{te}", "uses": [{"scene", "template", "needs"?: "volitional"}]}`
    - 模板占位符就是 `conjugate` 返回的键，再加 `{obj}`（常用宾语）。比如 `"{obj}{te}ください"`，`needs: "volitional"`。
  - **`everyday_words.json` 的格式**：`[{"word", "kana", "zh", "volitional"?: bool, "obj"?: "窓を"}]`，20–30 个词，动词为主，再加几个形容词和名词。
    - 动词必须标 `volitional`；能带宾语的动词写 `obj`。
    - 必须包含 食べる、飲む、書く、開ける、走る、見る、行く、来る、する、勉強する、買う、待つ、話す、泳ぐ、帰る、起きる、寝る、降る（`volitional: false`）、高い、いい、静か、学生。
  - **`build_map(entry: dict, forms: dict, ruby_fn) -> dict`**，返回：
    - `{"word", "kana", "zh", "cls", "cls_zh", "forms": [...]}`
    - 每个变形：`{"id", "level", "name", "how", "text", "ruby", "uses": [{"scene", "segments": [{"text", "ruby", "hit"}]}]}`
    - `segments`：按占位符把模板切成几段，每段单独套注音。变形占位符所在的那一段 `hit` 为 True；`{obj}` 和固定文字的段 `hit` 为 False。
    - 模板标了 `needs: "volitional"`，而词的 `volitional` 不是 True 时，跳过这条场景。
  - **`build_all(words: list[dict], forms: dict, ruby_fn, log=print) -> list[dict]`**：判断不了词类的词跳过，并 `log` 一行中文警告。
- **变形要覆盖的 id**（按设计文档第 3 节）：
  - 动词 N5：`dict, masu, te, ta, nai, tai, mashou`
  - 动词 N4：`pot, vol, ba, tara, passive`
  - い形容词 N5：`desu, kunai, katta, kunakatta, kute, ku`；N4：`kereba, sou`
  - な形容词 N5：`desu, janai, datta, janakatta, na, de, ni`；N4：`nara, sou`
  - 名词 N5：`desu, janai, datta, janakatta, no, de`；N4：`nara`
- 模板只用不管套哪个词都说得通的固定句式（见设计文档）。每个变形 2–4 条场景。

- [ ] **Step 1: 写失败的测试**（`ruby_fn` 用 `lambda s: [[s, ""]]`）

```python
def test_forms_cover_spec_ids(self):          # 每个词类的 id 集合等于上面列出的集合，level 也要对得上
def test_every_word_classifies(self):         # everyday_words.json 每个词 classify 都不为 None；动词都有 volitional 字段
def test_template_fills(self):                # 開ける 的 te 形 uses 里有一条拼起来是 "窓を開けてください"
def test_example_segments(self):              # 这条的 segments 是 [("窓を",False),("開けて",True),("ください",False)]（只看 text 和 hit）
def test_nonvolitional_skips_requests(self):  # 降る 的所有例句都不以 ください/たい/ましょう 结尾
def test_no_placeholder_left(self):           # build_all 全部词：所有 text 和 segments 里都没有 "{" 或 "}"
def test_unclassifiable_word_skipped(self):   # build_all([{"word":"xyzq",...}, 食べる条目]) 只返回 1 个，log 收到一条含 "xyzq" 的消息
```

- [ ] **Step 2: 运行测试，确认失败**
- [ ] **Step 3: 写两个 JSON 文件，实现 `build_map`、`build_all`**；打印全部词的全部例句，人工通读一遍，确认没有语法错误
- [ ] **Step 4: 运行全部测试**
- [ ] **Step 5: Commit**：`feat: conjugation forms, everyday words, map data`

---

### Task 3: 页面、注音和导航

**Files:**
- Modify: `scripts/conjugate.py`（加 `CONJUGATION_TEMPLATE`、`write_page`）、`scripts/fetch_news.py`（`build()` 调用 `write_page`；新闻页和单词本的导航）、`scripts/lesson.py`、`scripts/analyze.py`（导航）
- Test: `tests/test_conjugate.py`

**Interfaces:**
- Consumes: `build_all`、`FORMS_PATH`、`WORDS_PATH`；`fetch_news.furigana`（作为 `ruby_fn` 传入）
- Produces:
  - **`write_page(news_dir: Path, ruby_fn, base_css: str, log=print) -> Path`**：读两个 JSON，调用 `build_all`，把 `{"words": [...]}` 嵌进 `CONJUGATION_TEMPLATE`，替换 `/*__DATA__*/null` 和 `/*__BASE_CSS__*/` 两个占位，写到 `news_dir / "conjugation.html"`。`</` 要转义，和 `index.html` 一样。
  - `build()` 在写 `analyze.html` 的旁边调用 `write_page(news_dir, furigana, BASE_CSS)`，任何异常都只打印警告，不影响其他页面。
- **页面：**
  - 左边是单词列表（标题「常用词」）。右边是从左往右的树：根节点（单词、读音、中文、词类）→ 变形列（变好的词带注音，加上形式名）→ 点击展开场景列（场景中文 + 带注音的例句，`hit` 的片段高亮）。
  - 顶部有两个控件：「显示 N4」开关（存在 localStorage，键名 `conj-n4`）和「全部展开 / 全部收起」。
  - 默认全部收起。画布在自身区域内横向滚动，页面本身不出现横向滚动条。
- 四个页面的导航（新闻、今日一课、单词本、句子解析）都加上「变形脑图」入口，`conjugation.html` 自己也有回到其他页面的导航。

- [ ] **Step 1: 写失败的测试**

```python
def test_kuru_readings(self):                 # 用真实的 fetch_news.furigana：来て 注音含 ["来","き"]，来ない 含 ["来","こ"]，来る 含 ["来","く"]；读错时在 READING_FIX 或 conjugate 里修正
def test_write_page(self):                    # 临时目录里 write_page(...) 生成 conjugation.html，包含 "食べて"、"N4"，不包含 "/*__DATA__*/" 和 "{te}"
def test_page_is_self_contained(self):        # CONJUGATION_TEMPLATE 里没有 "fetch("，所有 localStorage 用法都在 try 块里（文本检查：每处 "localStorage" 前 80 字以内有 "try"）
```

- [ ] **Step 2: 运行测试，确认失败**
- [ ] **Step 3: 实现模板、`write_page`，把它接进 `build()`，加上导航入口**
- [ ] **Step 4: 运行全部测试**；跑 `--page-only`，然后在浏览器里直接打开 `news/conjugation.html`（file://）检查：
  - 切换单词，展开 て形 能看到「窓を開けてください」，「開けて」高亮且带注音
  - 打开 N4 开关后出现可能形等变形，刷新后开关状态还在
  - 「全部展开」有效
  - 375px 宽度下页面本身没有横向滚动
  - 在控制台把 `localStorage` 换成会抛错的对象再刷新，页面仍然正常
- [ ] **Step 5: Commit**：`feat: conjugation mind map page`
