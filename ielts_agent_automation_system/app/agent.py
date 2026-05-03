from __future__ import annotations

from datetime import date, datetime
from math import ceil
from typing import Any

from . import db

SKILL_LABELS = {
    "listening": "听力",
    "reading": "阅读",
    "writing_task1": "写作 Task 1",
    "writing_task2": "写作 Task 2",
    "speaking": "口语",
    "vocabulary": "词汇",
    "grammar": "语法",
}


def listening_reading_correct_to_band(correct: int) -> float:
    """
    粗略换算。真实换算会按考试难度浮动；这里用于学习系统画像，不用于正式出分。
    """
    if correct >= 39:
        return 9.0
    if correct >= 37:
        return 8.5
    if correct >= 35:
        return 8.0
    if correct >= 32:
        return 7.5
    if correct >= 30:
        return 7.0
    if correct >= 26:
        return 6.5
    if correct >= 23:
        return 6.0
    if correct >= 18:
        return 5.5
    if correct >= 16:
        return 5.0
    if correct >= 13:
        return 4.5
    return 4.0


def update_diagnostic(data: dict[str, Any]) -> dict[str, Any]:
    scores = {
        "listening": listening_reading_correct_to_band(int(data["listening_correct"])),
        "reading": listening_reading_correct_to_band(int(data["reading_correct"])),
        "writing_task1": float(data["writing_self_band"]),
        "writing_task2": float(data["writing_self_band"]),
        "speaking": float(data["speaking_self_band"]),
        "vocabulary": float(data["vocab_self_band"]),
        "grammar": float(data["grammar_self_band"]),
    }
    for skill, band in scores.items():
        db.execute(
            """
            INSERT INTO skill_scores (skill, band, confidence, updated_at)
            VALUES (?, ?, 0.65, CURRENT_TIMESTAMP)
            ON CONFLICT(skill) DO UPDATE SET
                band=excluded.band,
                confidence=excluded.confidence,
                updated_at=CURRENT_TIMESTAMP
            """,
            (skill, band),
        )
    return {"updated_scores": scores, "message": "诊断已更新；下一次生成计划会优先补短板。"}


def get_profile() -> dict[str, Any]:
    profile = db.query_one("SELECT * FROM profile WHERE id = 1")
    if not profile:
        raise RuntimeError("profile not initialized")
    return profile


def get_skill_scores() -> list[dict[str, Any]]:
    return db.query_all("SELECT * FROM skill_scores ORDER BY band ASC, confidence DESC")


def weakness_score(skill_row: dict[str, Any], target_band: float, days_left: int | None) -> float:
    gap = max(0.0, target_band - float(skill_row["band"]))
    confidence = float(skill_row["confidence"])
    urgency = 1.0
    if days_left is not None:
        if days_left <= 30:
            urgency = 1.5
        elif days_left <= 60:
            urgency = 1.25
    strategic_weight = {
        "writing_task2": 1.35,
        "speaking": 1.2,
        "reading": 1.05,
        "listening": 1.0,
        "writing_task1": 1.0,
        "vocabulary": 0.9,
        "grammar": 0.9,
    }.get(skill_row["skill"], 1.0)
    return (gap * 2.0 + (1.0 - confidence) * 0.6) * urgency * strategic_weight


def days_until_exam(exam_date: str | None) -> int | None:
    if not exam_date:
        return None
    try:
        d = datetime.strptime(exam_date, "%Y-%m-%d").date()
    except ValueError:
        return None
    return max(0, (d - date.today()).days)


def task_templates(skill: str, target_band: float) -> list[dict[str, Any]]:
    hard = target_band >= 7.0

    templates = {
        "listening": [
            {
                "type": "drill",
                "title": "听力精听 + 错因归类",
                "description": "做一篇 Section 3/4。第一遍限时，第二遍逐句听写 8-12 句。记录错因：定位失败、同义替换、数字拼写、复数、干扰项。",
                "duration": 35,
            },
            {
                "type": "review",
                "title": "听力同义替换复盘",
                "description": "整理今天材料里的 10 个同义替换表达，写出原文表达、题干表达、中文含义，并造句。",
                "duration": 20,
            },
        ],
        "reading": [
            {
                "type": "drill",
                "title": "阅读定位速度训练",
                "description": "完成一篇 Passage。先用 4 分钟扫读段落功能，再做题。每道错题写明定位句、干扰项、正确答案依据。",
                "duration": 40,
            },
            {
                "type": "review",
                "title": "阅读错题反推",
                "description": "挑 5 道错题，不看解析，回到原文找证据句。总结题型：T/F/NG、匹配、填空、选择。",
                "duration": 25,
            },
        ],
        "writing_task1": [
            {
                "type": "production",
                "title": "Task 1 图表作文限时写作",
                "description": "20 分钟写一篇 Task 1。必须包含 overview，主体段只写最显著趋势和关键对比，不堆数字。",
                "duration": 35,
            },
            {
                "type": "upgrade",
                "title": "Task 1 句型升级",
                "description": "重写 5 个描述趋势/对比的句子，要求使用准确数据、比较结构和多样动词。",
                "duration": 20,
            },
        ],
        "writing_task2": [
            {
                "type": "production",
                "title": "Task 2 立场展开训练",
                "description": "40 分钟写一篇 Task 2。先列 thesis、两个 topic sentence、每段解释链。写完检查：有没有空泛观点、例子是否服务论点。",
                "duration": 55,
            },
            {
                "type": "upgrade",
                "title": "Task 2 论证链重写",
                "description": "选一个主体段重写，按 Claim → Reason → Example → Consequence 写满逻辑链，避免模板废话。",
                "duration": 25,
            },
        ],
        "speaking": [
            {
                "type": "production",
                "title": "口语 Part 2 录音训练",
                "description": "选一个 Part 2 题，准备 1 分钟，说 2 分钟并录音。回听后标记停顿、语法错误、重复词和跑题处。",
                "duration": 30,
            },
            {
                "type": "upgrade",
                "title": "口语 Part 3 深度回答",
                "description": "回答 5 个 Part 3 问题。每题使用 Point → Explain → Example → Contrast，避免只给一句答案。",
                "duration": 25,
            },
        ],
        "vocabulary": [
            {
                "type": "srs",
                "title": "高频主题词 SRS 复习",
                "description": "复习到期单词；新增 8 个主题词。每个词必须有英文释义、例句、同义替换。",
                "duration": 20,
            }
        ],
        "grammar": [
            {
                "type": "drill",
                "title": "语法错误清理",
                "description": "从自己的作文/口语稿里找 10 个错误，归类为时态、冠词、单复数、从句、介词、主谓一致，并重写。",
                "duration": 25,
            }
        ],
    }

    if hard and skill == "writing_task2":
        templates[skill][0]["description"] += " 目标 7+：每段必须有清晰限定条件，不能写人人都知道的废话。"
    return templates[skill]


def generate_daily_plan() -> dict[str, Any]:
    profile = get_profile()
    target = float(profile["target_band"])
    minutes = int(profile["minutes_per_day"])
    days_left = days_until_exam(profile.get("exam_date"))
    today = date.today().isoformat()

    existing = db.query_all("SELECT * FROM tasks WHERE date = ? ORDER BY priority ASC, id ASC", (today,))
    if existing:
        return {
            "date": today,
            "already_exists": True,
            "tasks": existing,
            "summary": plan_summary(existing, target, days_left),
        }

    skills = get_skill_scores()
    ranked = sorted(skills, key=lambda s: weakness_score(s, target, days_left), reverse=True)

    tasks: list[dict[str, Any]] = []
    remaining = minutes
    priority = 1

    # 至少覆盖一个输出项，避免只刷输入题造成虚假进步。
    preferred = []
    for s in ranked:
        if s["skill"] in ("writing_task2", "speaking", "reading", "listening"):
            preferred.append(s)
    for s in ranked:
        if s not in preferred:
            preferred.append(s)

    for skill_row in preferred:
        if remaining < 20:
            break
        skill = skill_row["skill"]
        templates = task_templates(skill, target)
        for tpl in templates[:1]:
            duration = min(int(tpl["duration"]), remaining)
            if duration < 15:
                continue
            task_id = db.execute(
                """
                INSERT INTO tasks (date, skill, task_type, title, description, duration_min, priority)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    today,
                    skill,
                    tpl["type"],
                    tpl["title"],
                    tpl["description"],
                    duration,
                    priority,
                ),
            )
            task = db.query_one("SELECT * FROM tasks WHERE id = ?", (task_id,))
            if task:
                tasks.append(task)
            remaining -= duration
            priority += 1
            break

    # 时间还有剩余时，补复盘任务，而不是继续盲刷。
    if remaining >= 20:
        weakest = ranked[0]["skill"]
        db.execute(
            """
            INSERT INTO tasks (date, skill, task_type, title, description, duration_min, priority)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                today,
                weakest,
                "review",
                f"{SKILL_LABELS.get(weakest, weakest)}错题/反馈复盘",
                "复盘今天所有错误，写出：错误原因、正确依据、下次避免策略。没有复盘，刷题等于制造幻觉。",
                remaining,
                priority,
            ),
        )

    tasks = db.query_all("SELECT * FROM tasks WHERE date = ? ORDER BY priority ASC, id ASC", (today,))
    return {
        "date": today,
        "already_exists": False,
        "tasks": tasks,
        "summary": plan_summary(tasks, target, days_left),
    }


def plan_summary(tasks: list[dict[str, Any]], target: float, days_left: int | None) -> str:
    total = sum(int(t["duration_min"]) for t in tasks)
    skills = "、".join(SKILL_LABELS.get(t["skill"], t["skill"]) for t in tasks)
    deadline = "未设置考试日期" if days_left is None else f"距离考试 {days_left} 天"
    return f"今日 {total} 分钟，目标 {target}，{deadline}。重点：{skills}。"


def complete_task(task_id: int) -> dict[str, Any]:
    task = db.query_one("SELECT * FROM tasks WHERE id = ?", (task_id,))
    if not task:
        raise ValueError("Task not found")
    db.execute(
        "UPDATE tasks SET status = 'done', completed_at = CURRENT_TIMESTAMP WHERE id = ?",
        (task_id,),
    )
    return db.query_one("SELECT * FROM tasks WHERE id = ?", (task_id,)) or {}
