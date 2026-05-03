from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from . import db
from .agent import complete_task, generate_daily_plan, get_profile, get_skill_scores, update_diagnostic
from .evaluator import evaluate_and_store
from .schemas import DiagnosticIn, ProfileIn, ReviewIn, SubmissionIn, VocabIn
from .srs import SRSState, review_card

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="IELTS Agent 学习自动化系统",
    description="自动诊断、自动规划、自动评估、间隔复习的雅思学习系统 MVP。",
    version="1.0.0",
)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


@app.on_event("startup")
def startup() -> None:
    db.init_db()


@app.get("/", response_class=HTMLResponse)
def home() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/profile")
def api_get_profile() -> dict[str, Any]:
    return {"profile": get_profile(), "skills": get_skill_scores()}


@app.post("/api/profile")
def api_update_profile(payload: ProfileIn) -> dict[str, Any]:
    db.execute(
        """
        UPDATE profile
        SET target_band = ?, exam_date = ?, minutes_per_day = ?, updated_at = CURRENT_TIMESTAMP
        WHERE id = 1
        """,
        (payload.target_band, payload.exam_date, payload.minutes_per_day),
    )
    return api_get_profile()


@app.post("/api/diagnostic")
def api_diagnostic(payload: DiagnosticIn) -> dict[str, Any]:
    return update_diagnostic(payload.model_dump())


@app.post("/api/plan/today")
def api_plan_today() -> dict[str, Any]:
    return generate_daily_plan()


@app.get("/api/tasks/today")
def api_tasks_today() -> dict[str, Any]:
    today = date.today().isoformat()
    tasks = db.query_all("SELECT * FROM tasks WHERE date = ? ORDER BY priority ASC, id ASC", (today,))
    return {"date": today, "tasks": tasks}


@app.get("/api/tasks")
def api_tasks(limit: int = 50) -> dict[str, Any]:
    limit = min(max(limit, 1), 200)
    tasks = db.query_all("SELECT * FROM tasks ORDER BY date DESC, priority ASC, id DESC LIMIT ?", (limit,))
    return {"tasks": tasks}


@app.post("/api/tasks/{task_id}/complete")
def api_complete_task(task_id: int) -> dict[str, Any]:
    try:
        return {"task": complete_task(task_id)}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/evaluate/writing")
async def api_evaluate_writing(payload: SubmissionIn) -> dict[str, Any]:
    return await evaluate_and_store("writing", payload.task_id, payload.prompt, payload.content)


@app.post("/api/evaluate/speaking")
async def api_evaluate_speaking(payload: SubmissionIn) -> dict[str, Any]:
    return await evaluate_and_store("speaking", payload.task_id, payload.prompt, payload.content)


@app.get("/api/submissions")
def api_submissions(limit: int = 20) -> dict[str, Any]:
    limit = min(max(limit, 1), 100)
    rows = db.query_all(
        """
        SELECT id, task_id, skill, prompt, band_estimate, feedback_json, created_at
        FROM submissions
        ORDER BY id DESC
        LIMIT ?
        """,
        (limit,),
    )
    return {"submissions": rows}


@app.post("/api/vocab")
def api_add_vocab(payload: VocabIn) -> dict[str, Any]:
    try:
        card_id = db.execute(
            """
            INSERT INTO vocab_cards (word, meaning, example, due_date)
            VALUES (?, ?, ?, ?)
            """,
            (
                payload.word.strip(),
                payload.meaning.strip(),
                payload.example.strip() if payload.example else None,
                date.today().isoformat(),
            ),
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not add vocab card: {exc}")

    return {"card": db.query_one("SELECT * FROM vocab_cards WHERE id = ?", (card_id,))}


@app.get("/api/vocab/due")
def api_due_vocab(limit: int = 50) -> dict[str, Any]:
    limit = min(max(limit, 1), 200)
    rows = db.query_all(
        """
        SELECT * FROM vocab_cards
        WHERE due_date <= ?
        ORDER BY due_date ASC, id ASC
        LIMIT ?
        """,
        (date.today().isoformat(), limit),
    )
    return {"cards": rows}


@app.post("/api/vocab/{card_id}/review")
def api_review_vocab(card_id: int, payload: ReviewIn) -> dict[str, Any]:
    card = db.query_one("SELECT * FROM vocab_cards WHERE id = ?", (card_id,))
    if not card:
        raise HTTPException(status_code=404, detail="Vocab card not found")

    result = review_card(
        SRSState(
            interval_days=int(card["interval_days"]),
            ease=float(card["ease"]),
            reps=int(card["reps"]),
            lapses=int(card["lapses"]),
        ),
        payload.quality,
    )

    db.execute(
        """
        UPDATE vocab_cards
        SET interval_days = ?, ease = ?, reps = ?, lapses = ?,
            due_date = ?, last_reviewed = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (
            result.interval_days,
            result.ease,
            result.reps,
            result.lapses,
            result.due_date,
            card_id,
        ),
    )
    db.execute(
        """
        INSERT INTO reviews (vocab_card_id, quality, next_due_date)
        VALUES (?, ?, ?)
        """,
        (card_id, payload.quality, result.due_date),
    )

    return {"card": db.query_one("SELECT * FROM vocab_cards WHERE id = ?", (card_id,))}


@app.get("/api/dashboard")
def api_dashboard() -> dict[str, Any]:
    today = date.today().isoformat()
    profile = get_profile()
    skills = get_skill_scores()
    today_tasks = db.query_all("SELECT * FROM tasks WHERE date = ? ORDER BY priority ASC", (today,))
    open_tasks = [t for t in today_tasks if t["status"] != "done"]
    due_vocab_count = db.query_one(
        "SELECT COUNT(*) AS n FROM vocab_cards WHERE due_date <= ?",
        (today,),
    )["n"]
    latest_submissions = db.query_all(
        """
        SELECT id, skill, band_estimate, created_at
        FROM submissions
        ORDER BY id DESC
        LIMIT 5
        """
    )
    return {
        "profile": profile,
        "skills": skills,
        "today_tasks": today_tasks,
        "open_task_count": len(open_tasks),
        "due_vocab_count": due_vocab_count,
        "latest_submissions": latest_submissions,
    }
