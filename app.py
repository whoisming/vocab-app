"""VocabLift — 本地词汇学习网站"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, render_template, request, jsonify, redirect, url_for
from database import get_conn, init_db, is_db_populated, word_count
from config import DAILY_NEW_WORDS

app = Flask(__name__)


# ── 首页仪表盘 ──
@app.route("/")
def index():
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]

    # 各层级统计
    tiers = conn.execute(
        "SELECT tier, COUNT(*) FROM words GROUP BY tier ORDER BY tier"
    ).fetchall()

    # 学习进度
    mastered = conn.execute(
        "SELECT COUNT(*) FROM user_progress WHERE status='mastered'"
    ).fetchone()[0]
    learning = conn.execute(
        "SELECT COUNT(*) FROM user_progress WHERE status='learning'"
    ).fetchone()[0]
    new_cnt = conn.execute(
        "SELECT COUNT(*) FROM user_progress WHERE status='new'"
    ).fetchone()[0]

    # 待复习
    pending_review = conn.execute(
        """SELECT COUNT(*) FROM user_progress
           WHERE status IN ('learning','review')
           AND next_review IS NOT NULL
           AND datetime(next_review) <= datetime('now','localtime')"""
    ).fetchone()[0]

    # 待测词 (已掌握但未通过测验验证)
    quiz_pool = conn.execute(
        """SELECT COUNT(*) FROM user_progress up
           JOIN words w ON w.id = up.word_id
           WHERE up.status='mastered'
           AND w.id NOT IN (SELECT word_id FROM verified_words)"""
    ).fetchone()[0]

    verified = conn.execute(
        "SELECT COUNT(*) FROM verified_words"
    ).fetchone()[0]

    # 今日已学 (今天学习过的词数)
    today_learned = conn.execute(
        """SELECT COUNT(*) FROM review_log
           WHERE date(reviewed_at) = date('now','localtime')"""
    ).fetchone()[0]

    conn.close()

    return render_template(
        "index.html",
        total=total,
        tiers=tiers,
        mastered=mastered,
        learning=learning,
        new_cnt=new_cnt,
        pending_review=pending_review,
        daily_new=DAILY_NEW_WORDS,
        today_learned=today_learned,
        quiz_pool=quiz_pool,
        verified=verified,
    )


# ── 词表浏览 ──
@app.route("/browse")
def browse():
    return render_template("browse.html")


@app.route("/browse/data")
def browse_data():
    conn = get_conn()
    page = request.args.get("page", 1, type=int)
    per_page = request.args.get("per_page", 50, type=int)
    tier = request.args.get("tier", "", type=str)
    search = request.args.get("search", "", type=str)

    conditions = []
    params = []

    if tier and tier in ("T1", "T2", "T3", "T4", "T5"):
        conditions.append("w.tier = ?")
        params.append(tier)

    if search:
        conditions.append("(w.word LIKE ? OR w.meaning LIKE ?)")
        params.extend([f"%{search}%", f"%{search}%"])

    where = " AND ".join(conditions) if conditions else "1=1"

    # 总数
    total = conn.execute(
        f"SELECT COUNT(*) FROM words w WHERE {where}", params
    ).fetchone()[0]

    # 分页数据
    offset = (page - 1) * per_page
    rows = conn.execute(
        f"""SELECT w.id, w.rank, w.word, w.phonetic, w.meaning,
                   w.frequency, w.tier, up.status
            FROM words w
            LEFT JOIN user_progress up ON up.word_id = w.id
            WHERE {where}
            ORDER BY w.rank
            LIMIT ? OFFSET ?""",
        params + [per_page, offset],
    ).fetchall()

    conn.close()
    return jsonify(
        {
            "words": [dict(r) for r in rows],
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": (total + per_page - 1) // per_page,
        }
    )


# ── 单词详情 ──
@app.route("/word/<int:word_id>")
def word_detail(word_id):
    conn = get_conn()
    word = conn.execute(
        """SELECT w.*, up.status, up.ease_factor, up.interval,
                  up.lapses, up.correct_cnt, up.next_review
           FROM words w
           LEFT JOIN user_progress up ON up.word_id = w.id
           WHERE w.id = ?""",
        (word_id,),
    ).fetchone()

    if not word:
        conn.close()
        return "单词不存在", 404

    # 例句解析
    example_sentences = []
    if word["example_raw"]:
        import re

        lines = word["example_raw"].strip().split("\n")
        for line in lines:
            line = line.strip()
            if not line:
                continue
            line = re.sub(r"^\d+\.\s*", "", line)
            if line.strip():
                example_sentences.append(line.strip())

    # 用户造句
    sentences = conn.execute(
        "SELECT * FROM user_sentences WHERE word_id = ? ORDER BY created_at DESC LIMIT 20",
        (word_id,),
    ).fetchall()

    # 词根关联
    roots = conn.execute(
        """SELECT wr.* FROM word_root_map wrm
           JOIN word_roots wr ON wr.id = wrm.root_id
           WHERE wrm.word_id = ?""",
        (word_id,),
    ).fetchall()

    # 是否已通过测验验证
    verified = conn.execute(
        "SELECT verified_at FROM verified_words WHERE word_id = ?", (word_id,)
    ).fetchone()

    conn.close()
    return render_template(
        "word_detail.html",
        word=dict(word),
        example_sentences=example_sentences,
        sentences=[dict(s) for s in sentences],
        roots=[dict(r) for r in roots],
        verified=verified,
    )


@app.route("/word/<int:word_id>/sentence", methods=["POST"])
def add_sentence(word_id):
    sentence = request.form.get("sentence", "").strip()
    if sentence:
        conn = get_conn()
        conn.execute(
            "INSERT INTO user_sentences (word_id, sentence) VALUES (?, ?)",
            (word_id, sentence),
        )
        conn.commit()
        conn.close()
    return redirect(url_for("word_detail", word_id=word_id))


# ── 闪卡学习 ──
@app.route("/learn")
def learn():
    return render_template("learn.html")


@app.route("/learn/card")
def learn_card():
    tier = request.args.get("tier", "T1", type=str)
    conn = get_conn()
    row = conn.execute(
        """SELECT w.id, w.word, w.phonetic, w.meaning, w.example_raw, w.tier
           FROM words w
           JOIN user_progress up ON up.word_id = w.id
           WHERE up.status='new' AND w.tier=?
           ORDER BY w.rank
           LIMIT 1""",
        (tier,),
    ).fetchone()

    if not row:
        # 当层已学完，找下一层
        row = conn.execute(
            """SELECT w.id, w.word, w.phonetic, w.meaning, w.example_raw, w.tier
               FROM words w
               JOIN user_progress up ON up.word_id = w.id
               WHERE up.status='new'
               ORDER BY w.rank
               LIMIT 1"""
        ).fetchone()

    conn.close()

    if not row:
        return jsonify({"done": True, "message": "🎉 所有单词已学完！"})

    d = dict(row)
    examples = []
    if d.get("example_raw"):
        for line in d["example_raw"].strip().split("\n"):
            line = line.strip()
            if line and line[0].isdigit():
                import re

                line = re.sub(r"^\d+\.\s*", "", line)
            if line.strip():
                examples.append(line.strip()[:100])
    d["examples"] = examples[:3]
    d["done"] = False
    return jsonify(d)


@app.route("/learn/rate", methods=["POST"])
def learn_rate():
    data = request.get_json()
    word_id = data["word_id"]
    quality = data["quality"]  # 0~3

    from srs import sm2_update

    conn = get_conn()
    up = conn.execute(
        "SELECT * FROM user_progress WHERE word_id = ?", (word_id,)
    ).fetchone()

    new_up = sm2_update(dict(up), quality)

    conn.execute(
        """UPDATE user_progress
           SET status=?, ease_factor=?, interval=?, next_review=?,
               lapses=?, correct_cnt=?
           WHERE word_id=?""",
        (
            new_up["status"],
            new_up["ease_factor"],
            new_up["interval"],
            new_up["next_review"],
            new_up["lapses"],
            new_up["correct_cnt"],
            word_id,
        ),
    )
    conn.execute(
        "INSERT INTO review_log (word_id, quality) VALUES (?, ?)",
        (word_id, quality),
    )
    conn.commit()
    conn.close()

    return jsonify({"ok": True})


# ── 复习 ──
@app.route("/review")
def review():
    return render_template("review.html")


@app.route("/review/card")
def review_card():
    conn = get_conn()
    row = conn.execute(
        """SELECT w.id, w.word, w.phonetic, w.meaning, w.example_raw, w.tier,
                  up.ease_factor, up.interval, up.lapses, up.correct_cnt
           FROM words w
           JOIN user_progress up ON up.word_id = w.id
           WHERE up.status IN ('learning','review')
           AND up.next_review IS NOT NULL
           AND datetime(up.next_review) <= datetime('now','localtime')
           ORDER BY up.next_review
           LIMIT 1"""
    ).fetchone()

    # 复习进度
    pending = conn.execute(
        """SELECT COUNT(*) FROM user_progress
           WHERE status IN ('learning','review')
           AND next_review IS NOT NULL
           AND datetime(next_review) <= datetime('now','localtime')"""
    ).fetchone()[0]

    total_due = conn.execute(
        """SELECT COUNT(*) FROM user_progress
           WHERE status IN ('learning','review')
           AND next_review IS NOT NULL
           AND datetime(next_review) <= datetime('now','localtime')"""
    ).fetchone()[0]

    done_cnt = total_due - pending if row else total_due - pending
    if not row:
        done_cnt = total_due

    conn.close()

    if not row:
        return jsonify({"done": True, "message": "🎉 今日复习已完成！"})

    d = dict(row)
    examples = []
    if d.get("example_raw"):
        for line in d["example_raw"].strip().split("\n"):
            line = line.strip()
            if line and line[0].isdigit():
                import re

                line = re.sub(r"^\d+\.\s*", "", line)
            if line.strip() and " " in line:
                examples.append(line.strip()[:120])
    d["examples"] = examples[:3]
    d["done"] = False
    d["total_due"] = total_due
    d["done_cnt"] = done_cnt
    return jsonify(d)


@app.route("/review/rate", methods=["POST"])
def review_rate():
    data = request.get_json()
    word_id = data["word_id"]
    quality = data["quality"]

    from srs import sm2_update

    conn = get_conn()
    up = conn.execute(
        "SELECT * FROM user_progress WHERE word_id = ?", (word_id,)
    ).fetchone()

    new_up = sm2_update(dict(up), quality)

    conn.execute(
        """UPDATE user_progress
           SET status=?, ease_factor=?, interval=?, next_review=?,
               lapses=?, correct_cnt=?
           WHERE word_id=?""",
        (
            new_up["status"],
            new_up["ease_factor"],
            new_up["interval"],
            new_up["next_review"],
            new_up["lapses"],
            new_up["correct_cnt"],
            word_id,
        ),
    )
    conn.execute(
        "INSERT INTO review_log (word_id, quality) VALUES (?, ?)",
        (word_id, quality),
    )
    conn.commit()
    conn.close()

    return jsonify({"ok": True})


# ── 测验模块 ──
@app.route("/quiz")
def quiz():
    return render_template("quiz.html")


@app.route("/quiz/new")
def quiz_new():
    from quiz_engine import generate_quiz

    conn = get_conn()
    questions = generate_quiz(conn)
    conn.close()
    return jsonify({"questions": questions, "total": len(questions)})


@app.route("/quiz/answer", methods=["POST"])
def quiz_answer():
    data = request.get_json()
    word_id = data["word_id"]
    sentence_index = data["sentence_index"]
    is_correct = data["is_correct"]

    conn = get_conn()
    conn.execute(
        "INSERT INTO quiz_results (word_id, sentence_index, is_correct) VALUES (?, ?, ?)",
        (word_id, sentence_index, 1 if is_correct else 0),
    )

    word_verified = False
    if is_correct:
        # 检查是否够 3 次不同句子的正确
        cnt = conn.execute(
            """SELECT COUNT(DISTINCT sentence_index) FROM quiz_results
               WHERE word_id=? AND is_correct=1""",
            (word_id,),
        ).fetchone()[0]

        if cnt >= 3:
            conn.execute(
                "INSERT OR IGNORE INTO verified_words (word_id) VALUES (?)",
                (word_id,),
            )
            word_verified = True

    conn.commit()
    conn.close()

    return jsonify({"correct": is_correct, "word_verified": word_verified})


@app.route("/quiz/verified")
def quiz_verified():
    conn = get_conn()
    rows = conn.execute(
        """SELECT w.word, w.phonetic, w.meaning, v.verified_at
           FROM verified_words v
           JOIN words w ON w.id = v.word_id
           ORDER BY v.verified_at DESC"""
    ).fetchall()
    conn.close()
    return render_template("quiz_verified.html", words=[dict(r) for r in rows])


# ── 阅读理解 ──
@app.route("/reading")
def reading():
    return render_template("reading.html")


@app.route("/reading/generate", methods=["POST"])
def reading_generate():
    from reading_engine import generate_reading

    conn = get_conn()
    result = generate_reading(conn)
    conn.close()
    return jsonify(result)


# ── 统计 ──
@app.route("/stats")
def stats():
    return render_template("stats.html")


@app.route("/stats/data")
def stats_data():
    conn = get_conn()

    # 层级分布
    tiers = conn.execute(
        """SELECT w.tier, COUNT(*) as total,
                  SUM(CASE WHEN up.status='mastered' THEN 1 ELSE 0 END) as mastered
           FROM words w
           LEFT JOIN user_progress up ON up.word_id = w.id
           GROUP BY w.tier ORDER BY w.tier"""
    ).fetchall()

    # 近 7 天学习量
    daily = conn.execute(
        """SELECT date(reviewed_at) as day, COUNT(*) as cnt
           FROM review_log
           WHERE reviewed_at >= datetime('now', '-7 days', 'localtime')
           GROUP BY date(reviewed_at)
           ORDER BY day"""
    ).fetchall()

    # 掌握总量
    total_mastered = conn.execute(
        "SELECT COUNT(*) FROM user_progress WHERE status='mastered'"
    ).fetchone()[0]

    total_learning = conn.execute(
        "SELECT COUNT(*) FROM user_progress WHERE status='learning'"
    ).fetchone()[0]

    total_new = conn.execute(
        "SELECT COUNT(*) FROM user_progress WHERE status='new'"
    ).fetchone()[0]

    verified = conn.execute("SELECT COUNT(*) FROM verified_words").fetchone()[0]

    # 总正确率 (复习)
    correct = conn.execute(
        "SELECT COUNT(*) FROM review_log WHERE quality >= 2"
    ).fetchone()[0]
    total_reviews = conn.execute("SELECT COUNT(*) FROM review_log").fetchone()[0]
    accuracy = round(correct / total_reviews * 100, 1) if total_reviews > 0 else 0

    conn.close()

    return jsonify(
        {
            "tiers": [dict(r) for r in tiers],
            "daily": [dict(r) for r in daily],
            "total_mastered": total_mastered,
            "total_learning": total_learning,
            "total_new": total_new,
            "verified": verified,
            "accuracy": accuracy,
            "total_reviews": total_reviews,
        }
    )


# ── 启动 ──
if __name__ == "__main__":
    init_db()
    status = "有数据" if is_db_populated() else "空, 请运行 parse_excel.py"
    print(f"VocabLift 启动!  数据库: {status}")
    print(f"访问 http://localhost:5000")
    app.run(debug=True, port=5000)
