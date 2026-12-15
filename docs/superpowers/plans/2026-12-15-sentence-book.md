# 句子本 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 句子解析页可以保存整句（附自己写的中文），存进 `user/sentences.md`；页面下方有「我的句子」列表，并支持像单词本一样的间隔复习。

**Architecture:** 新模块 `scripts/sentences.py` 负责读写 Markdown 和处理复习逻辑（纯函数，复用 `lesson.next_review`）。`fetch_news.make_server` 新增 `/api/sentences` 系列接口，读写时用 `_vocab_lock` 加锁。`analyze.ANALYZE_TEMPLATE` 新增保存按钮、列表和复习区。

**Tech Stack:** Python 3、标准库 unittest、原生 JS。

**Spec:** `docs/superpowers/specs/2026-12-15-sentence-book-design.md`

## Global Constraints

- 测试命令：`cd /Users/cs-pc-027/Documents/projects/news_everyday && /opt/miniconda3/bin/python3 -m unittest discover -s tests -v`
- 存储文件是 `user/sentences.md`，属于个人数据，不提交到 git（`user/` 已经在 `.gitignore` 里）。
- 句子不能为空，也不能超过 200 字；不用 AI，不调用网络。
- 重复保存同一句时，返回「已经保存过」，不覆盖原有内容。
- 复习间隔沿用 `lesson.next_review` / `REVIEW_DAYS`，评分为 0＝不认识、1＝模糊、2＝认识。

## Review Focus

1. **同一句再保存一次，并且填了不同的中文** → 原来的内容不变，返回 `exists: true`。→ Task 1 `test_add_duplicate_keeps_original`
2. **句子或中文里带换行、前后带空格** → 统一整理成一行再存，不会把 Markdown 结构弄乱。→ Task 1 `test_normalize_whitespace`
3. **使用者手动编辑过的 `sentences.md` 缺了某些字段**（比如没有熟练度）→ 照常读取，缺的字段用默认值（熟练度 0，下次复习＝添加日期）。→ Task 1 `test_load_tolerates_missing_fields`
4. **删除或复习一句不存在的句子** → 返回 404 和 JSON，不会崩溃。→ Task 2 `test_sentences_missing_404`
5. **保存失败**（输入为空、超过 200 字）→ 返回 400，页面上显示错误，不会显示「已保存」。→ Task 2 `test_sentences_rejects_bad_input`

---

### Task 1: 句子本数据层

**Files:**
- Create: `scripts/sentences.py`
- Test: `tests/test_sentences.py`

**Interfaces:**
- Produces（全部在 `scripts/sentences.py`）：
  - `SENTENCES_PATH = USER_DIR / "sentences.md"`（`USER_DIR` 从 `lesson` 导入）
  - `normalize(s: str) -> str`：把所有空白合并成一个半角空格，去掉首尾空白。
  - `load_sentences(path) -> list[dict]`：每项为 `{"text", "zh", "added", "level": int, "due"}`。文件不存在时返回 `[]`。
  - `save_sentences(path, items) -> None`
  - `add_sentence(items, text, zh, today) -> bool`：先 `normalize`。为空或超过 200 字时抛出 `ValueError`（消息用中文）；已经存在时返回 `False`，不修改；否则加到列表最前面，`level` 为 0，`due` 为 today，返回 `True`。
  - `delete_sentence(items, text) -> bool`
  - `review_sentence(items, text, grade, today) -> bool`：用 `next_review` 更新 `level` 和 `due`；句子不存在时返回 `False`。
  - `due_count(items, today) -> int`
- **文件格式**：开头是 `# 句子本` 和一行说明，然后每句写成：

  ```
  ## 原句
  - 中文：…
  - 添加日期：YYYY-MM-DD
  - 熟练度：N
  - 下次复习：YYYY-MM-DD
  ```

  中文为空时不写这一行。

- [ ] **Step 1: 写失败的测试**

```python
def test_roundtrip(self):                      # add 两句 → save → load，内容相同，顺序为新的在前
def test_add_duplicate_keeps_original(self):   # 第二次 add 同一句、zh 不同 → 返回 False，zh 仍是第一次的
def test_rejects_empty_and_long(self):         # "  " 和 "あ"*201 抛 ValueError；"あ"*200 可以
def test_normalize_whitespace(self):           # add(" 私は\n学生です。 ", "我是\n学生") → text "私は 学生です。"，zh "我是 学生"；保存后的文件里没有空行混进字段
def test_load_tolerates_missing_fields(self):  # 文件里只有 "## 映画を見る" 和 "- 添加日期：2026-12-01" → level 0，due "2026-12-01"，zh ""
def test_review_and_due(self):                 # 今天加的句子 due_count == 1；review grade 2 → level 1，due 明天，due_count == 0；review 不存在的句子 → False
def test_delete(self):                         # 删除后 load 不到；删除不存在的句子 → False
```

- [ ] **Step 2: 运行测试，确认失败**
- [ ] **Step 3: 实现 `scripts/sentences.py`**
- [ ] **Step 4: 运行全部测试**
- [ ] **Step 5: Commit**：`feat: sentence book storage`

---

### Task 2: 接口与页面

**Files:**
- Modify: `scripts/fetch_news.py`（`make_server` 的 GET/POST/DELETE）、`scripts/analyze.py`（`ANALYZE_TEMPLATE`）
- Test: `tests/test_server.py`

**Interfaces:**
- Consumes: Task 1 的所有函数。
- **接口**（读写都在 `_vocab_lock` 内进行；路径用 `fetch_news.SENTENCES_PATH`，测试里替换这个路径）：
  - `GET /api/sentences` → `{"items": [...], "due": int, "today": "YYYY-MM-DD"}`
  - `POST /api/sentences {"text", "zh"}` → `{"ok": true, "exists": bool}`；输入无效时返回 400 `{"error"}`
  - `DELETE /api/sentences?text=…` → `{"ok": true}`，不存在时返回 404
  - `POST /api/sentences/review {"text", "grade"}` → `{"ok": true}`，不存在时返回 404
- **页面**（`analyze.html`）：
  - 每句解析结果的右上角有「保存这句」按钮。点击后弹出一个小输入框，可以填中文（可留空），然后点「保存」。成功后按钮变成「已保存」；已经存在时提示「已经保存过」；失败时显示后端返回的错误。
  - 解析区下方是「我的句子（N）」列表：显示原句、中文、添加日期，以及「解析」和「删除」两个按钮。删除前要 `confirm`。
  - 列表上方有「复习（到期 N）」按钮，进入复习区，一次复习一句：
    1. 先只显示原句
    2. 点「看解析」后，显示中文和解析结果（调用 `/api/analyze`）
    3. 点「不认识 / 模糊 / 认识」，然后进入下一句
    4. 全部复习完后显示「今天的句子复习完了」
  - 没有启动服务时（直接打开 file://），这些按钮不显示，沿用页面现有的提示。

- [ ] **Step 1: 写失败的测试**（用 `test_server.py` 已有的 `make_server` 夹具，把 `fetch_news.SENTENCES_PATH` 指向临时目录）

```python
def test_sentences_crud(self):              # POST 保存 → GET items 长度 1、due 1 → 再 POST 同一句 exists True → review grade 2 → GET due 0 → DELETE → GET items []
def test_sentences_rejects_bad_input(self): # text "" 和 "あ"*201 → 400，返回里有 "error"
def test_sentences_missing_404(self):       # DELETE 和 review 不存在的句子 → 404，返回 JSON
```

- [ ] **Step 2: 运行测试，确认失败**
- [ ] **Step 3: 实现接口和页面**
- [ ] **Step 4: 运行全部测试**；在 8766 端口启动服务（launch 配置 `news`），在浏览器里完整走一遍：
  - 解析「私は映画を見ることが好きです。」→ 保存，填中文「我喜欢看电影」→ 列表里出现这句
  - 再保存一次 → 提示「已经保存过」
  - 进入复习 → 点「看解析」后显示中文和解析 → 点「认识」→ 显示「今天的句子复习完了」
  - 删除这句
  - 375px 宽度下没有横向滚动
  - 测试完删掉 `user/sentences.md` 里的测试句
- [ ] **Step 5: Commit**：`feat: save sentences, list and review on analyze page`
