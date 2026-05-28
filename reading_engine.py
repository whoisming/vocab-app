"""阅读理解生成引擎"""

import re
import random
from config import READING_DEFAULT_WORD_COUNT, READING_MAX_WORDS


# 场景标题模板
TITLES = [
    "A New Experience",
    "My Daily Life",
    "An Interesting Story",
    "Learning Journey",
    "A Memorable Day",
    "The World Around Us",
    "Thoughts and Ideas",
    "A Simple Truth",
    "Moments in Life",
    "Finding Balance",
]

# 过渡短语池
TRANSITIONS = [
    ("First,", "首先，"),
    ("Then,", "然后，"),
    ("After that,", "在那之后，"),
    ("However,", "然而，"),
    ("Moreover,", "此外，"),
    ("In addition,", "另外，"),
    ("Later,", "后来，"),
    ("Meanwhile,", "与此同时，"),
    ("As a result,", "结果，"),
    ("Finally,", "最后，"),
    ("In the end,", "最终，"),
    ("Suddenly,", "突然，"),
    ("Of course,", "当然，"),
    ("On the other hand,", "另一方面，"),
    ("To my surprise,", "让我惊讶的是，"),
    ("Without a doubt,", "毫无疑问，"),
    ("Before long,", "不久之后，"),
    ("At first,", "起初，"),
    ("In fact,", "事实上，"),
]

# 开头句模板
OPENERS = [
    "Today was an interesting day.",
    "The other day, something happened.",
    "Let me share a story with you.",
    "Here's a little story about life.",
    "I'd like to tell you about something.",
    "Have you ever noticed how things change?",
    "Life is full of little moments.",
    "Sometimes the simplest things matter most.",
]


def generate_reading(conn):
    """
    从已掌握的词汇中选一批，提取例句拼接成短文。
    """
    # 获取已掌握的词
    rows = conn.execute(
        """SELECT w.id, w.word, w.example_raw, w.meaning
           FROM words w
           JOIN user_progress up ON up.word_id = w.id
           WHERE up.status IN ('mastered', 'review')
           AND LENGTH(w.word) > 2
           ORDER BY RANDOM()
           LIMIT ?""",
        (READING_DEFAULT_WORD_COUNT,),
    ).fetchall()

    if len(rows) < 5:
        return {
            "error": "已掌握的词汇还不够多（至少需要 5 个）。先去学习吧！",
            "content": "",
            "focus_words": [],
            "word_count": 0,
        }

    # 对每个词提取含该词的短句（英文+中文翻译）
    used_sentences = []   # 英文句子（已加粗）
    used_translations = []  # 中文翻译
    focus_words = []

    for row in rows:
        word = row["word"]
        example_raw = row["example_raw"] or ""

        sentences = parse_sentences(example_raw)
        if not sentences:
            continue

        # 找含目标词的句子
        valid = []
        for s in sentences:
            if re.search(rf"\b{re.escape(word)}\b", s, re.IGNORECASE):
                en_part = extract_english(s, word)
                zh_part = extract_chinese(s)
                if en_part and len(en_part.split()) <= 20:
                    valid.append((en_part, zh_part))

        if valid:
            chosen_en, chosen_zh = random.choice(valid)
            # 英文目标词加粗
            bolded = re.sub(
                rf"\b{re.escape(word)}\b",
                f"**{word}**",
                chosen_en,
                flags=re.IGNORECASE,
            )
            used_sentences.append(bolded)
            used_translations.append(chosen_zh)
            focus_words.append(word)

    if len(used_sentences) < 3:
        return {
            "error": "无法生成足够的例句连接。请先掌握更多词汇。",
            "content": "",
            "focus_words": [],
            "word_count": 0,
        }

    # 同时打乱英文和中文，保持配对
    paired = list(zip(used_sentences, used_translations))
    random.shuffle(paired)
    used_sentences, used_translations = zip(*paired) if paired else ([], [])
    used_sentences = list(used_sentences)
    used_translations = list(used_translations)

    # 过渡短语（英文 + 对应中文）
    opener = random.choice(OPENERS)
    openers_zh = [
        "今天是个有趣的日子。",
        "前几天发生了一件事。",
        "让我跟你分享一个故事。",
        "这是一个关于生活的小故事。",
        "我想跟你聊聊一件事。",
        "你有没有注意到事情是怎么变化的？",
        "生活充满了小瞬间。",
        "有时候最简单的事情最重要。",
    ]
    opener_idx = OPENERS.index(opener)
    paragraphs = [opener]
    paragraphs_zh = [openers_zh[opener_idx]]

    for i, (sent, sent_zh) in enumerate(zip(used_sentences, used_translations)):
        if i < len(TRANSITIONS):
            t_en, t_zh = random.choice(TRANSITIONS)
            prefix = (t_en + " ") if i > 0 else ""
            paragraphs.append(prefix + sent)
            prefix_zh = (t_zh) if i > 0 else ""
            if sent_zh:
                paragraphs_zh.append(prefix_zh + sent_zh)
            else:
                paragraphs_zh.append(prefix_zh)
        else:
            paragraphs.append(sent)
            if sent_zh:
                paragraphs_zh.append(sent_zh)

    # 添加结尾
    closers = [
        "That's how it went.",
        "And that's the story.",
        "Life is full of such moments.",
        "It was a meaningful experience.",
        "This is something I'll remember.",
    ]
    closers_zh = [
        "事情大概就是这样。",
        "这就是整个故事。",
        "生活就是由这样的瞬间组成的。",
        "这是一次有意义的经历。",
        "这是我不会忘记的事。",
    ]
    closer = random.choice(closers)
    closer_idx = closers.index(closer)
    paragraphs.append(closer)
    paragraphs_zh.append(closers_zh[closer_idx])

    full_text = " ".join(paragraphs)
    full_zh = " ".join(paragraphs_zh)

    # 控制字数
    words = full_text.split()
    if len(words) > READING_MAX_WORDS:
        full_text = " ".join(words[:READING_MAX_WORDS])
        # 确保最后一个句子完整
        last_period = full_text.rfind(".")
        if last_period > 0:
            full_text = full_text[: last_period + 1]

    title = random.choice(TITLES)
    word_count = len(full_text.split())

    # 对中文部分也做加粗处理（保持跟英文对应词的粗体标记对应位置）
    translation_html = full_zh

    # 处理 Markdown 加粗 → 在前端会显示为 <strong>
    content_html = full_text.replace("**", "<strong>", 1)
    # 交替替换剩余的 **
    content_html = content_html.replace("**", "</strong>", 1)
    # 如果还有残留就全替换
    while "**" in content_html:
        content_html = content_html.replace("**", "<strong>", 1)
        if "**" in content_html:
            content_html = content_html.replace("**", "</strong>", 1)

    return {
        "title": title,
        "content": content_html,
        "translation": translation_html,
        "focus_words": list(set(focus_words)),
        "word_count": word_count,
    }


def parse_sentences(example_raw):
    """解析例句为句子列表"""
    if not example_raw:
        return []
    lines = example_raw.strip().split("\n")
    sentences = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        line = re.sub(r"^\d+\.\s*", "", line)
        if line.strip():
            sentences.append(line.strip())
    return sentences


def extract_english(sentence, word):
    """从 中英混合的句子中提取英文部分（含目标词）"""
    match = re.match(
        r"^([A-Za-z0-9\s,.'\"!?;:()-]+)([\u4e00-\u9fff].*)?$", sentence
    )
    if match:
        en_part = match.group(1).strip()
        if word.lower() in en_part.lower():
            return en_part
    return sentence


def extract_chinese(sentence):
    """从 中英混合的句子中提取中文翻译部分"""
    # 找到最后一个非中文字符后的中文字符串
    match = re.search(r"[\u4e00-\u9fff].*$", sentence)
    if match:
        zh = match.group(0).strip()
        # 如果中文部分太长（超过80字），可能是整段，截取合理长度
        if len(zh) > 80:
            zh = zh[:80] + "…"
        return zh
    return ""
