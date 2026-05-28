"""SM-2 间隔重复算法 (Anki 同款)"""

from datetime import datetime, timedelta
from config import SRS_STARTING_EASE, SRS_MIN_EASE, SRS_MAX_EASE


def sm2_update(up, quality):
    """
    根据用户评分更新 SRS 参数。

    quality: 0=完全忘记, 1=困难, 2=犹豫但正确, 3=轻松正确

    返回更新后的 user_progress dict
    """
    up = dict(up)
    ease = up.get("ease_factor", SRS_STARTING_EASE)
    interval = up.get("interval", 0)
    lapses = up.get("lapses", 0)
    correct_cnt = up.get("correct_cnt", 0)

    if quality < 2:
        # 忘记或困难 → 重置间隔，增加遗忘计数
        interval = 1
        lapses += 1
        correct_cnt = 0
        status = "learning"
    else:
        # 正确回答
        correct_cnt += 1
        if interval == 0:
            interval = 1
        elif interval == 1:
            interval = 6
        else:
            interval = round(interval * ease)

        if interval >= 21 and correct_cnt >= 3:
            status = "review"
        elif interval > 0:
            status = "learning"
        else:
            status = "new"

    # 更新 ease factor
    ease = ease + (0.1 - (2 - quality) * (0.08 + (2 - quality) * 0.02))
    ease = max(SRS_MIN_EASE, min(ease, SRS_MAX_EASE))

    # 下次复习时间
    next_review = (datetime.now() + timedelta(days=interval)).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    return {
        "status": status,
        "ease_factor": round(ease, 2),
        "interval": interval,
        "next_review": next_review,
        "lapses": lapses,
        "correct_cnt": correct_cnt,
    }
