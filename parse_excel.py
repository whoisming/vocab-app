"""从 Excel 解析词表并导入 SQLite"""

import sys
import os

# 确保能找到同级模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import EXCEL_PATH
from database import get_conn, get_tier, init_db


def parse_example(raw):
    """将例句拆成句子列表，每句保留中英文"""
    if not raw or not raw.strip():
        return []
    lines = raw.strip().split("\n")
    sentences = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        # 去除开头的序号如 "1. " "2. "
        import re
        line = re.sub(r"^\d+\.\s*", "", line)
        if line.strip():
            sentences.append(line.strip())
    return sentences


def import_excel():
    """主导入函数"""
    try:
        import openpyxl
    except ImportError:
        print("请先安装 openpyxl: pip install openpyxl")
        sys.exit(1)

    print(f"正在读取: {EXCEL_PATH}")
    wb = openpyxl.load_workbook(EXCEL_PATH, read_only=True, data_only=True)
    ws = wb.active

    conn = get_conn()
    c = conn.cursor()

    # 清空旧数据
    for table in [
        "verified_words", "quiz_results", "user_sentences",
        "review_log", "user_progress", "word_root_map",
        "word_roots", "words"
    ]:
        c.execute(f"DELETE FROM {table}")

    # 逐行插入
    inserted = 0
    for i, row in enumerate(ws.iter_rows(min_row=2, values_only=True)):
        if len(row) < 5:
            continue
        freq_str, word, phonetic, meaning, example_raw = row[:5]
        if not freq_str or not word:
            continue

        frequency = int(str(freq_str).replace(",", "").strip())
        word = str(word).strip()
        tier = get_tier(frequency)

        c.execute("""
            INSERT INTO words (rank, frequency, word, phonetic, meaning, example_raw, tier)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (i, frequency, word, str(phonetic or ""), str(meaning or ""), str(example_raw or ""), tier))

        word_id = c.lastrowid

        # 初始化学习进度
        c.execute("""
            INSERT INTO user_progress (word_id, status, ease_factor, interval, next_review)
            VALUES (?, 'new', 2.5, 0, NULL)
        """, (word_id,))

        inserted += 1
        if inserted % 1000 == 0:
            print(f"  已导入 {inserted} 词...")

    conn.commit()
    conn.close()
    wb.close()
    print(f"\n✅ 导入完成! 共 {inserted} 个单词")


if __name__ == "__main__":
    init_db()
    import_excel()
