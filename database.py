"""数据库连接 + schema 管理"""

import sqlite3
import os
from config import DB_PATH


def get_conn():
    """获取数据库连接（每次调用都创建新连接，线程安全）"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """初始化所有表。如果表已存在则跳过。"""
    conn = get_conn()
    c = conn.cursor()

    c.executescript("""
        -- 1. 核心词表
        CREATE TABLE IF NOT EXISTS words (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            rank        INTEGER NOT NULL,
            frequency   INTEGER NOT NULL,
            word        TEXT NOT NULL,
            phonetic    TEXT DEFAULT '',
            meaning     TEXT DEFAULT '',
            example_raw TEXT DEFAULT '',
            tier        TEXT NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_words_tier ON words(tier);
        CREATE INDEX IF NOT EXISTS idx_words_freq ON words(frequency DESC);
        CREATE INDEX IF NOT EXISTS idx_words_word ON words(word);

        -- 2. 学习进度 (每词一条, 导入时自动创建)
        CREATE TABLE IF NOT EXISTS user_progress (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id      INTEGER NOT NULL UNIQUE,
            status       TEXT NOT NULL DEFAULT 'new',
            ease_factor  REAL NOT NULL DEFAULT 2.5,
            interval     INTEGER NOT NULL DEFAULT 0,
            next_review  DATETIME,
            lapses       INTEGER NOT NULL DEFAULT 0,
            correct_cnt  INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (word_id) REFERENCES words(id)
        );

        -- 3. 复习日志
        CREATE TABLE IF NOT EXISTS review_log (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id      INTEGER NOT NULL,
            reviewed_at  DATETIME NOT NULL DEFAULT (datetime('now','localtime')),
            quality      INTEGER NOT NULL CHECK(quality BETWEEN 0 AND 3),
            FOREIGN KEY (word_id) REFERENCES words(id)
        );
        CREATE INDEX IF NOT EXISTS idx_review_log_word ON review_log(word_id);
        CREATE INDEX IF NOT EXISTS idx_review_log_date ON review_log(reviewed_at);

        -- 4. 词根词缀库
        CREATE TABLE IF NOT EXISTS word_roots (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            root          TEXT NOT NULL UNIQUE,
            origin        TEXT DEFAULT '',
            meaning       TEXT DEFAULT '',
            example_words TEXT DEFAULT ''
        );

        -- 5. 单词↔词根关联
        CREATE TABLE IF NOT EXISTS word_root_map (
            word_id INTEGER NOT NULL,
            root_id INTEGER NOT NULL,
            PRIMARY KEY (word_id, root_id),
            FOREIGN KEY (word_id) REFERENCES words(id),
            FOREIGN KEY (root_id) REFERENCES word_roots(id)
        );

        -- 6. 用户造句
        CREATE TABLE IF NOT EXISTS user_sentences (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id    INTEGER NOT NULL,
            sentence   TEXT NOT NULL,
            created_at DATETIME NOT NULL DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (word_id) REFERENCES words(id)
        );
        CREATE INDEX IF NOT EXISTS idx_sentences_word ON user_sentences(word_id);

        -- 7. 测验答题记录 (新增)
        CREATE TABLE IF NOT EXISTS quiz_results (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id         INTEGER NOT NULL,
            sentence_index  INTEGER NOT NULL,   -- 0/1/2 对应第几句例句
            is_correct      INTEGER NOT NULL,   -- 0=错 1=对
            answered_at     DATETIME NOT NULL DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (word_id) REFERENCES words(id)
        );

        -- 8. 通过验证的词 (新增)
        CREATE TABLE IF NOT EXISTS verified_words (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id     INTEGER NOT NULL UNIQUE,
            verified_at DATETIME NOT NULL DEFAULT (datetime('now','localtime')),
            FOREIGN KEY (word_id) REFERENCES words(id)
        );
    """)

    conn.commit()
    conn.close()


def get_tier(frequency):
    """根据频次返回层级标签 T1~T5"""
    if frequency >= 1000:
        return "T1"
    elif frequency >= 100:
        return "T2"
    elif frequency >= 30:
        return "T3"
    elif frequency >= 10:
        return "T4"
    else:
        return "T5"


def word_count():
    """返回数据库中单词总数"""
    conn = get_conn()
    cnt = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    conn.close()
    return cnt


def is_db_populated():
    """检查数据库是否已有数据"""
    conn = get_conn()
    cnt = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
    conn.close()
    return cnt > 0
