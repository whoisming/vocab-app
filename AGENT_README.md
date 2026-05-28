# VocabLift — AI Agent 阅读备忘

> 本文件写给 **AI Agent** 阅读，帮助后续会话快速理解项目结构和设计意图。
> 人类用户可以忽略。

---

## 一、一句话

Flask + SQLite 搭建的**本地离线词汇学习网站**，数据源是一张 9983 词的频次排序词表（美剧语料），集成 SRS 间隔重复、例句填空测验、模板短文生成。

---

## 二、关键约束

- **零外部依赖**：除了 `flask` + `openpyxl`（Excel 解析）没有任何第三方库。没有 npm / Node.js。
- **零网络**：离线可用，无外部 API。阅读理解用模板拼接法（无 LLM）。
- **Windows 兼容**：文件路径用 `os.path.join`，已处理 GBK 编码问题（emojiv在终端不可用）。
- **数据持久化**：SQLite 单文件 `data/vocab.db`，被 `.gitignore` 排除。

---

## 三、项目结构

```
vocab-app/
├── app.py                    # Flask 主入口。所有路由在此。
├── config.py                 # 常量（SRS参数/每日目标/频次阈值/测验参数/Excel路径）
├── database.py               # 数据库连接 + 8 张表的 DDL + 工具函数
├── srs.py                    # SM-2 间隔重复算法（Anki 同款）
├── quiz_engine.py            # 测验出题引擎（抽题→挖空→生成干扰项）
├── reading_engine.py         # 阅读理解生成引擎（模板拼接法）
├── parse_excel.py            # Excel → SQLite 导入（一次性脚本）
│
├── templates/                # Jinja2 模板（7 个页面）
├── static/
│   ├── style.css             # 全局样式（570行，无框架）
│   └── script.js             # 前端交互（414行，原生JS）
├── data/
│   └── vocab.db              # SQLite（被 .gitignore 排除）
│
├── .gitignore
└── AGENT_README.md           # 本文件
```

---

## 四、数据库（8 张表）

### 4.1 ER 关系

```
words ──1:1── user_progress ──1:N── review_log
  │                    │
  │                    └──1:N── user_sentences
  │                    └──1:N── quiz_results
  │
  └──N:N── word_roots (通过 word_root_map)
```

### 4.2 核心表

**`words`** — 核心词表（9983 行）

| 字段 | 说明 |
|---|---|
| `id` | 自增 PK |
| `rank` | 频次排名 1~9983（`ORDER BY rank` 即从高到低） |
| `frequency` | 频次值 104364~6 |
| `word` | 单词 |
| `phonetic` | 音标（如 `[aɪ]`） |
| `meaning` | 中文释义 |
| `example_raw` | 原始例句（格式：`"1. English 中文\n2. English 中文\n3. …"`） |
| `tier` | T1/T2/T3/T4/T5（按频次划分） |

**`user_progress`** — 学习进度（每词一条，跟 words 1:1）

| 字段 | 说明 |
|---|---|
| `word_id` | FK → words.id |
| `status` | `'new'` / `'learning'` / `'review'` / `'mastered'` |
| `ease_factor` | SM-2 难度系数 1.3~2.5 |
| `interval` | 当前间隔天数 |
| `next_review` | 下次复习时间（ISO datetime） |
| `lapses` | 遗忘次数 |
| `correct_cnt` | 连续正确次数 |

**`review_log`** — 复习记录

| 字段 | 说明 |
|---|---|
| `word_id` | FK |
| `quality` | 用户评分 0/1/2/3 |
| `reviewed_at` | 复习时间 |

**`quiz_results`** — 测验答题记录

| 字段 | 说明 |
|---|---|
| `word_id` | FK |
| `sentence_index` | 0/1/2 对应第几句例句 |
| `is_correct` | 0/1 |
| `answered_at` | 答题时间 |

**`verified_words`** — 通过测验验证的词

| 字段 | 说明 |
|---|---|
| `word_id` | UNIQUE |
| `verified_at` | 通过时间 |

其余表：`word_roots`（词根词缀库）、`word_root_map`（多对多）、`user_sentences`（用户造句）。

### 4.3 频次层级划分

```python
T1: frequency >= 1000   → 251 词
T2: frequency >= 100    → 1187 词
T3: frequency >= 30     → 2149 词
T4: frequency >= 10     → 4235 词
T5: frequency < 10      → 2161 词
```

---

## 五、路由表

| 方法 | 路由 | 用途 | 响应 |
|---|---|---|---|
| GET | `/` | 首页仪表盘 | `index.html` |
| GET | `/browse` | 词表浏览页 | `browse.html` |
| GET | `/browse/data` | AJAX 词表数据（分页+搜索+筛选） | JSON |
| GET | `/word/<id>` | 单词详情页（含例句/造句/词根/发音/SRS状态） | `word_detail.html` |
| POST | `/word/<id>/sentence` | 提交造句 | redirect |
| GET | `/learn` | 闪卡学习页 | `learn.html` |
| GET | `/learn/card` | AJAX 获取当前闪卡 | JSON |
| POST | `/learn/rate` | AJAX 闪卡评分 → 更新 SRS | JSON |
| GET | `/review` | 复习页 | `review.html` |
| GET | `/review/card` | AJAX 获取到期卡片 | JSON |
| POST | `/review/rate` | AJAX 复习评分 | JSON |
| GET | `/quiz` | 测验页 | `quiz.html` |
| GET | `/quiz/new` | AJAX 生成 30 道题 | JSON |
| POST | `/quiz/answer` | AJAX 提交答案 | JSON |
| GET | `/quiz/verified` | 通过验证榜 | `quiz_verified.html` |
| GET | `/reading` | 阅读理解页 | `reading.html` |
| POST | `/reading/generate` | AJAX 生成短文 | JSON |
| GET | `/stats` | 统计页 | `stats.html` |
| GET | `/stats/data` | AJAX 统计数据 | JSON |

---

## 六、SM-2 算法（srs.py）

Anki 同款的间隔重复算法。输入 `quality`（0~3），自动调整 `interval` 和 `ease_factor`。

```python
if quality < 2:
    interval = 1          # 忘掉→明天再来
    lapses += 1
else:
    if interval == 0: interval = 1
    elif interval == 1: interval = 6
    else: interval = round(interval * ease_factor)

ease_factor = ease_factor + (0.1 - (2 - quality) * (0.08 + (2 - quality) * 0.02))
ease_factor = max(1.3, min(ease_factor, 2.5))
```

**状态转换**：
- `new + quality≥2` → `learning`
- `learning + interval≥21 + correct_cnt≥3` → `review`
- `learning + quality<2` → 保持 learning（interval 重置为 1）

---

## 七、各模块设计要点

### 7.1 闪卡学习（learn.html + /learn/*）

- 按 tier 逐层学习（默认 T1 开始）
- 卡片正反面 3D 翻转（CSS `transform: rotateY(180deg)`）
- 快捷键 Space 翻转，鼠标点击 4 档评分
- 当前层学完自动找下一层还有 `new` 状态的词

### 7.2 复习（review.html + /review/*）

- 筛选 `next_review <= now` 且 `status IN ('learning','review')` 的词
- 同闪卡一样的翻转 + 评分 UI
- 结束后显示复习进度

### 7.3 测验（quiz_engine.py）

**出题流程**：
1. 从 `user_progress.status='mastered'` 且 `NOT IN verified_words` 中抽 30 个词
2. 对每个词，从 `example_raw` 中按 `\n` 分割取句子
3. 用正则 `\bword\b` 检查例句中是否含目标词（独立出现，非子串）
4. 挖掉目标词替换为 `_____`，提取中文翻译部分
5. 从同 tier 随机取 3 个长度接近的词作为干扰项
6. 正确答案和干扰项随机打乱

**通过验证**：同一个词有 3 个不同 `sentence_index` 的 `is_correct=1` → 移入 `verified_words`。

### 7.4 阅读理解（reading_engine.py）

**重要**：这是纯本地方案，没有调用任何 LLM。采用模板拼接法。

**生成流程**：
1. 从 `mastered/review` 状态的词中随机抽 15 个
2. 对每个词，从 `example_raw` 中找含该词的句子
3. `extract_english()` 用正则分离英文部分和中文部分
4. 英文句子用过渡词串联（First→Then→Meanwhile→Finally…）
5. 目标词在文中用 `<strong>` 加粗
6. 中文翻译平行构建，渲染在原文下方，用 `<hr>` 分隔
7. 控制总字数 ≤ 200

**句子解析**：例句原始格式是 `"1. English sentence 中文翻译\n2. English sentence 中文翻译"`。`extract_english()` 用 `^([A-Za-z...]+)([\u4e00-\u9fff].*)?$` 分离中英文。

**注意**：因为原句是美剧对话摘录，拼接后文章可能不够自然。这是已知局限。改进方向是预置场景模板（模板版 Strategy B）。

### 7.5 统计（stats.html + /stats/data）

- 纯 CSS 实现的柱状图和进度条
- 7 天学习曲线
- 无第三方图表库

---

## 八、前端交互模式

全站采用 **AJAX + 局部渲染**：
- 页面初次加载由 Jinja2 渲染
- 后续交互（搜索、翻卡、出题、阅读生成）都用 `fetch()` 请求 JSON 接口
- `script.js` 用事件委托 + `data-*` 属性绑定

**卡片翻转**：3D CSS transform，JS 只切换 `.flipped` class。

---

## 九、常见修改点

| 需求 | 改哪里 |
|---|---|
| 调整每日新词数量 | `config.py` → `DAILY_NEW_WORDS` |
| 调整 SRS 参数 | `config.py` → `SRS_STARTING_EASE` / `SRS_INTERVALS` |
| 调整测验题量 | `config.py` → `QUIZ_QUESTIONS_PER_SESSION` |
| 调整通过验证阈值 | `config.py` → `QUIZ_VERIFY_THRESHOLD` |
| 调整阅读短文长度 | `config.py` → `READING_MAX_WORDS` |
| 更换 Excel 词表 | `config.py` → `EXCEL_PATH` |
| 新增路由 | `app.py` 加 `@app.route(...)` |
| 新增数据库表 | `database.py` → `init_db()` 加 `CREATE TABLE` |
| 新增页面 | `templates/xxx.html` + `app.py` 路由 + `script.js`(如需AJAX) |
| 修改导航栏 | `templates/base.html` |
| 修改全局样式 | `static/style.css` |
| 修改前端交互 | `static/script.js` |

---

## 十、启动方式

```bash
cd vocab-app
# 首次需要导入词表：
python parse_excel.py
# 启动：
python app.py
# → http://localhost:5000
```

依赖：`python ≥ 3.11`，`pip install flask openpyxl`

---

## 十一、已知问题

1. **GBK 终端编码**：Windows 下 `print()` 含 emoji 会报 `UnicodeEncodeError`。已在 `app.py` 启动日志中去掉 emoji。
2. **阅读理解自然度**：模板拼接法生成的短文可能不连贯，因为原句来自不同美剧场景。当前是 MVP 状态。
3. **词根表为空**：`word_roots` 和 `word_root_map` 表已建但无数据。需要手动或通过脚本填充。
4. **没有用户系统**：单用户本地使用，所有进度存在 `vocab.db`。
5. **没有 Docker**：做 Docker 化的收益不高（依赖只有 Python 标准库 + flask）。
