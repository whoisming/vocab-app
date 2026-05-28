"""测验出题引擎"""

import re
import random
from config import QUIZ_QUESTIONS_PER_SESSION


def generate_quiz(conn):
    """
    从 'mastered' 且 '未通过验证' 的词中抽题。
    每词从 3 条例句中选一句，抠掉目标词，生成 4 个选项。
    """
    # 获取待测词池
    rows = conn.execute(
        """SELECT w.id, w.word, w.example_raw, w.tier
           FROM words w
           JOIN user_progress up ON up.word_id = w.id
           WHERE up.status='mastered'
           AND w.id NOT IN (SELECT word_id FROM verified_words)
           ORDER BY RANDOM()
           LIMIT ?""",
        (QUIZ_QUESTIONS_PER_SESSION,),
    ).fetchall()

    if not rows:
        return []

    questions = []
    for row in rows:
        word_id = row["id"]
        word = row["word"]
        example_raw = row["example_raw"] or ""
        tier = row["tier"]

        sentences = parse_sentences(example_raw)
        if not sentences:
            continue

        # 找含目标词的句子（整个词独立出现，不是作为子串）
        valid_sentences = []
        for idx, sent in enumerate(sentences):
            # 检查 word 是否在句子中作为独立词出现
            if re.search(rf"\b{re.escape(word)}\b", sent, re.IGNORECASE):
                valid_sentences.append((idx, sent))

        if not valid_sentences:
            continue

        # 选一条（尽量选还没答对过的）
        best_sentence = None
        for idx, sent in valid_sentences:
            already_correct = conn.execute(
                """SELECT COUNT(*) FROM quiz_results
                   WHERE word_id=? AND sentence_index=? AND is_correct=1""",
                (word_id, idx),
            ).fetchone()[0]
            if already_correct == 0:
                best_sentence = (idx, sent)
                break

        if not best_sentence:
            # 如果都答对过了，随机选一条
            best_sentence = random.choice(valid_sentences)

        sent_idx, sentence = best_sentence

        # 生成上下文（用 ____ 替换目标词）
        context = re.sub(rf"\b{re.escape(word)}\b", "_____", sentence, flags=re.IGNORECASE)

        # 提取中文翻译（如果有的话）
        translation = ""
        zh_match = re.search(r"[\u4e00-\u9fff].*$", sentence)
        if zh_match:
            # Try to extract the Chinese part
            # Many sentences have format: "English sentence 中文翻译"
            parts = re.split(r"(?<=[a-z.])\s+(?=[\u4e00-\u9fff])", sentence)
            if len(parts) > 1:
                translation = parts[-1][:50]
                # Clean the English part for context display
                en_part = re.sub(rf"\b{re.escape(word)}\b", "_____", parts[0], flags=re.IGNORECASE)
                context = en_part.strip()
            else:
                context = re.sub(rf"\b{re.escape(word)}\b", "_____", sentence, flags=re.IGNORECASE)
                context = context[:100]

        # 生成 3 个干扰选项
        distractors = generate_distractors(conn, word, tier)
        if not distractors:
            continue

        options = [word] + distractors
        random.shuffle(options)

        questions.append({
            "word_id": word_id,
            "word": word,
            "context": context.strip(),
            "translation": translation.strip(),
            "sentence_index": sent_idx,
            "options": options,
            "correct_answer": word,
        })

    return questions


def parse_sentences(example_raw):
    """解析例句字段，返回句子列表（保留中英文）"""
    if not example_raw or not example_raw.strip():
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


def generate_distractors(conn, correct_word, tier):
    """
    从同 tier 中选取 3 个长度接近的词作为干扰项。
    避免与正确答案相同。
    """
    correct_len = len(correct_word)
    lower = max(2, correct_len - 2)
    upper = correct_len + 2

    rows = conn.execute(
        """SELECT word FROM words
           WHERE tier=? AND LENGTH(word) BETWEEN ? AND ?
           AND word != ?
           ORDER BY RANDOM()
           LIMIT 6""",
        (tier, lower, upper, correct_word),
    ).fetchall()

    words = [r["word"] for r in rows if r["word"].lower() != correct_word.lower()]
    # 去除一模一样的（包括大小写）
    words = [w for w in words if w.lower() != correct_word.lower()]
    # 选前 3 个
    return words[:3]
