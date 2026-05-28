"""VocabLift 配置"""

import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "vocab.db")

# SRS (SM-2) 默认参数
SRS_STARTING_EASE = 2.5
SRS_MIN_EASE = 1.3
SRS_MAX_EASE = 2.5
SRS_INTERVALS = [0, 1, 6]  # 第0次→第1次→第6天

# 学习目标
DAILY_NEW_WORDS = 20
DAILY_REVIEW_LIMIT = 100

# Tier 频次阈值
TIER_BOUNDARIES = [
    ("T1", 1000),
    ("T2", 100),
    ("T3", 30),
    ("T4", 10),
    ("T5", 0),
]

# 测验参数
QUIZ_QUESTIONS_PER_SESSION = 30
QUIZ_VERIFY_THRESHOLD = 3  # 同一词需要答对几次不同例句才算通过

# 阅读理解参数
READING_DEFAULT_WORD_COUNT = 15
READING_MAX_WORDS = 200

# Excel 源文件路径
EXCEL_PATH = r"E:\download\一个能记一万单词的excel表-脑洞部长.xlsx"
