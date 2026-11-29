"""按自然日汇总学习活动，不与市场积分兑换。"""
from datetime import date, timedelta


def record_quiz_day(user, day):
    days = user.setdefault("quizStudyDays", [])
    if day not in days:
        days.append(day)


def study_light(db, uid, today):
    raw = set((db.get("users", {}).get(uid) or {}).get("quizStudyDays") or [])
    for plan in db.get("plans", []):
        if plan.get("uid") == uid:
            raw.update(c.get("date") for c in plan.get("checkins", []) if c.get("passed"))
    days = set()
    for value in raw:
        if isinstance(value, str):
            try:
                day = date.fromisoformat(value)
            except ValueError:
                continue
            if day <= today:
                days.add(day)
    week = [today - timedelta(days=n) for n in range(6, -1, -1)]
    last = today if today in days else today - timedelta(days=1)
    streak = 0
    while last in days:
        streak += 1
        last -= timedelta(days=1)
    return {"today": today.isoformat(), "totalDays": len(days), "streak": streak,
            "week": [{"date": day.isoformat(), "lit": day in days} for day in week]}
