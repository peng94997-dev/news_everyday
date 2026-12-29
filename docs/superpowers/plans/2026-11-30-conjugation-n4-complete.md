# 变形脑图补全 N4 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在变形脑图的 N4 开关里补上命令形、禁止形、使役、尊敬语、谦让语、〜ておく／てみる／てしまう、〜すぎる，以及形容词的〜さ和〜すぎる。

**Architecture:** 扩展 `scripts/conjugate.py`：`conjugate()` 增加新的键，敬语用内置的特殊词表加规则生成，生成不了的值为 `None`。`build_map` 增加派生形，对 `None` 的变形直接跳过；新增 `needs: "humble"` 条件。数据在 `conjugation_forms.json` 和 `everyday_words.json` 里扩展。

**Tech Stack:** Python 3、janome、unittest（同前）。

**Spec:** `docs/superpowers/specs/2026-11-30-conjugation-n4-complete-design.md`（另请参考原设计 `2026-11-30-conjugation-mindmap-design.md`）

## Global Constraints

- 测试命令：`cd /Users/cs-pc-027/Documents/projects/news_everyday && /opt/miniconda3/bin/python3 -m unittest discover -s tests -v`
- 新增的变形一律是 `level: "N4"`，默认不显示。
- 绝不生成错误的敬语（如「お見になる」「お行きになる」「いらっしゃります」）；生成不了时值为 `None`，对应的变形不显示。
- 例句里的汉字注音沿用现有做法：变形部分取单词自己的读音，其余部分查固定读音表 `KNOWN` / `KNOWN_OKURI`，测试要求全部覆盖。
- 在 `feat/conjugation-mindmap` 分支上继续开发，提交会进入 PR #4。

## Review Focus

1. **以后加入的一段动词，词干只有一个字，又不在敬语表里**（比如 着る）→ `hon` 和 `hum` 为 `None`，不会生成「お着になる」。→ Task 1 `test_keigo_unavailable_is_none`
2. **「お書きになる」这类带前缀 お 的变形** → 「書」读「か」，「お」不加注音。→ Task 2 `test_n4_readings`
3. **来い、来させる** → 来读「こ」。→ Task 2 `test_n4_readings`
4. **特殊敬语的ます形**（いらっしゃいます、なさいます）→ 不按五段规则变成「いらっしゃります」。→ Task 1 `test_keigo`
5. **N4 开关关着时** → 新增的变形一个都不显示。→ Task 2 `test_forms_cover_spec_ids`（检查 level）

---

### Task 1: 新增变形规则与敬语表

**Files:**
- Modify: `scripts/conjugate.py`
- Test: `tests/test_conjugate.py`

**Interfaces:**
- Produces:
  - **`conjugate()` 对动词新增的键**：`imp`、`proh`、`caus`、`hon`、`hon_masu`、`hum`、`hum_masu`、`sugiru`。敬语生成不了时，对应的值是 `None`。
  - **`conjugate()` 对形容词新增的键**：い形容词 `sa`、`sugiru`、`sugimasu`；な形容词 `sugiru`、`sugimasu`。
  - **`KEIGO: dict[str, tuple[str|None, str|None, str|None, str|None]]`**：原形 → (`hon`, `hon_masu`, `hum`, `hum_masu`)，内容按设计文档的表。
- **敬语的生成顺序**：
  1. 先查 `KEIGO` 表（「〜する」的复合词查 `する` 那一行，再加上前缀）
  2. 查不到时：一段动词词干只有一个字的 → `None`
  3. 其余按规则：`お`＋ます词干＋`になる`／`になります`／`する`／`します`

- [ ] **Step 1: 写失败的测试**

```python
def test_imp_proh_caus(self):
    # imp: 書く→書け 泳ぐ→泳げ 食べる→食べろ する→しろ 勉強する→勉強しろ 来る→来い
    # proh: 書く→書くな 食べる→食べるな
    # caus: 書く→書かせる 買う→買わせる 食べる→食べさせる する→させる 勉強する→勉強させる 来る→来させる
def test_keigo(self):
    # (hon, hon_masu, hum, hum_masu)
    # 書く: お書きになる/お書きになります/お書きする/お書きします
    # 行く・来る: いらっしゃる/いらっしゃいます/参る/参ります
    # 食べる・飲む: 召し上がる/召し上がります/いただく/いただきます
    # 見る: ご覧になる/ご覧になります/拝見する/拝見します
    # する: なさる/なさいます/いたす/いたします
    # 勉強する: 勉強なさる/勉強なさいます/勉強いたす/勉強いたします
    # 聞く: お聞きになる/お聞きになります/伺う/伺います
    # 寝る: お休みになる/お休みになります/None/None
def test_keigo_unavailable_is_none(self):  # conjugate("着る","ichidan") 的 hon 和 hum 为 None
def test_sugiru_and_sa(self):
    # 动词 sugiru：食べる→食べすぎる、書く→書きすぎる、する→しすぎる、来る→来すぎる
    # 高い：sa 高さ、sugiru 高すぎる、sugimasu 高すぎます；いい：sa よさ、sugiru よすぎる
    # 静か：sugiru 静かすぎる、sugimasu 静かすぎます
```

- [ ] **Step 2: 运行测试，确认失败**
- [ ] **Step 3: 实现**（`KEIGO` 表；`_verb` 生成新键；形容词新键）
- [ ] **Step 4: 运行全部测试**
- [ ] **Step 5: Commit**：`feat: N4 conjugation rules and keigo table`

---

### Task 2: 场景模板、单词表、注音与页面

**Files:**
- Modify: `data/conjugation_forms.json`、`data/everyday_words.json`、`scripts/conjugate.py`（派生形、`humble` 条件、跳过 `None`、注音）
- Test: `tests/test_conjugate.py`

**Interfaces:**
- Consumes: Task 1 的新键。
- Produces:
  - **新增派生形**：
    - 动词：`nasai`（ます词干＋なさい）、`caus_te`（使役形的 て形）、`teoku`／`temiru`（て形＋おく／みる）、`teshimatta`（て形＋しまった）、`sugita`（词干＋すぎた）、`sugi_naide`（词干＋すぎないで）
    - 来る 的派生形读音补进 `KURU_KANA` / `KURU_DERIVED`：imp、caus、caus_te 读「こ」。
  - **新增 `needs: "humble"`**：只有单词的 `humble` 不等于 `false` 时才生成。
  - **跳过 `None`**：变形本身或模板里任何一个占位符的值是 `None`，就跳过这条场景；一个场景都不剩时，整个变形跳过。
  - **注音**：
    - 变形以「お」开头、后面紧跟单词汉字时，「お」不注音，汉字用单词自己的读音（お書きになる → お｜書(か)｜きになる）。
    - 召し上が／ご覧／拝見／参／伺／申／休 补进 `KNOWN_OKURI`；允许一个键对应多组读音（召し上がる 是 召(め)し上(あ)がる）。
- **模板**：按设计文档的表来写，每个新变形 2–4 条。需要对方做动作的请求类句子，以及命令、禁止、敬语、ておく、てみる，都标 `needs: "volitional"`；谦让语再加 `humble`（模板可以写成 `"needs": ["volitional", "humble"]`，代码同时支持字符串和列表）。
- **单词表**：走る、寝る、起きる、泳ぐ、帰る 加 `"humble": false`。

- [ ] **Step 1: 写失败的测试**

```python
# SPEC_IDS["verb"] 增加 imp proh caus hon hum teoku temiru teshimau sugiru（都为 N4）；
# i-adj 增加 sa sugiru（N4）；na-adj 增加 sugiru（N4）—— test_forms_cover_spec_ids 改为使用新集合
def test_nonvolitional_n4(self):    # 降る：没有 imp/proh/hon/hum/teoku/temiru；有 sugiru（雨が降りすぎた 这类）和 teshimau
def test_no_humble_for_flagged(self):  # 走る 没有 hum 变形；書く 有 hum，例句包含 "お書きします"
def test_n4_examples(self):         # 食べる 的例句包含：「ご飯を食べろ」开头的命令句、"子どもにご飯を食べさせる"、"先生はご飯を召し上がる"、"私がご飯をいただきます"
def test_n4_readings(self):         # 用真实 furigana：書く hon 的 ruby == [["お",""],["書","か"],["きになる",""]]；
                                    # 来る imp ruby[0] == ["来","こ"]，caus ruby[0] == ["来","こ"]；
                                    # 食べる hon ruby 包含 ["召","め"] 和 ["上","あ"]；見る hum ruby 包含 ["拝見","はいけん"]
# 现有的 test_no_placeholder_left、test_all_context_kanji_have_fixed_readings、test_content_sanity 在新数据下也必须通过
```

- [ ] **Step 2: 运行测试，确认失败**
- [ ] **Step 3: 实现**；把 30 个词新增的 N4 例句全部打印出来通读，确认没有语法错误和错误的敬语
- [ ] **Step 4: 运行全部测试**；重新生成 `news/conjugation.html`，在浏览器里打开：N4 开关关着时，食べる 有 7 个变形；打开后有 21 个；命令形的场景说明里写明「语气很冲」
- [ ] **Step 5: Commit**：`feat: N4 forms, keigo examples and readings`
