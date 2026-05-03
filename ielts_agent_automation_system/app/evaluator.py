from __future__ import annotations

import json
import os
import re
from typing import Any

from . import db


def _safe_json_loads(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except Exception:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except Exception:
                pass
    return {}


def word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text))


def sentence_count(text: str) -> int:
    parts = re.split(r"[.!?。！？]+", text)
    return len([p for p in parts if p.strip()])


def local_writing_eval(prompt: str, content: str) -> dict[str, Any]:
    wc = word_count(content)
    sc = max(1, sentence_count(content))
    avg_sentence = wc / sc
    paragraphs = [p for p in content.split("\n") if p.strip()]
    lower = content.lower()

    connectors = [
        "however",
        "therefore",
        "moreover",
        "furthermore",
        "nevertheless",
        "consequently",
        "in contrast",
        "for example",
        "as a result",
        "on the other hand",
    ]
    connector_hits = sum(1 for c in connectors if c in lower)

    band = 5.0
    if wc >= 250:
        band += 0.5
    if wc >= 280:
        band += 0.2
    if len(paragraphs) >= 4:
        band += 0.4
    if connector_hits >= 4:
        band += 0.4
    if 14 <= avg_sentence <= 28:
        band += 0.3
    if re.search(r"\b(I think|In my opinion)\b", content, re.I):
        band += 0.1

    # 惩罚明显问题
    if wc < 220:
        band -= 0.8
    if len(paragraphs) < 3:
        band -= 0.5
    if avg_sentence > 35:
        band -= 0.4
    if len(set(re.findall(r"\b[a-zA-Z]{4,}\b", lower))) < max(30, wc * 0.25):
        band -= 0.3

    band = max(4.0, min(8.0, round(band * 2) / 2))

    feedback = {
        "band_estimate": band,
        "mode": "local_heuristic",
        "metrics": {
            "word_count": wc,
            "sentence_count": sc,
            "avg_sentence_length": round(avg_sentence, 1),
            "paragraph_count": len(paragraphs),
            "connector_hits": connector_hits,
        },
        "criteria": {
            "task_response": "检查你的主体段是否真正回答题目，而不是只写泛泛而谈的社会常识。",
            "coherence_cohesion": "段落结构要清楚：立场、主题句、解释、例子、结果。连接词不是越多越好。",
            "lexical_resource": "替换重复词，但不要为了高级词牺牲准确性。",
            "grammar_range_accuracy": "优先减少硬伤：主谓一致、冠词、单复数、从句断裂。",
        },
        "next_actions": [
            "重写最弱的一个主体段，补完整解释链。",
            "标出每个段落的 topic sentence；没有 topic sentence 的段落直接重写。",
            "从全文挑 5 个重复词，替换为准确同义表达。",
        ],
        "warning": "本地评分只能做学习反馈，不能替代真实 IELTS examiner 或校准过的评分模型。",
    }
    return feedback


def local_speaking_eval(prompt: str, content: str) -> dict[str, Any]:
    wc = word_count(content)
    lower = content.lower()
    filler_count = len(re.findall(r"\b(um|uh|like|you know|actually|basically)\b", lower))
    discourse = sum(
        1
        for x in [
            "first",
            "second",
            "because",
            "for example",
            "however",
            "although",
            "compared with",
            "as a result",
        ]
        if x in lower
    )

    band = 5.0
    if wc >= 120:
        band += 0.4
    if wc >= 180:
        band += 0.3
    if discourse >= 4:
        band += 0.4
    if filler_count <= 3:
        band += 0.2
    if len(set(re.findall(r"\b[a-zA-Z]{4,}\b", lower))) >= 45:
        band += 0.3
    if wc < 80:
        band -= 0.6
    if filler_count > 8:
        band -= 0.4

    band = max(4.0, min(8.0, round(band * 2) / 2))

    return {
        "band_estimate": band,
        "mode": "local_heuristic",
        "metrics": {
            "word_count": wc,
            "filler_count": filler_count,
            "discourse_marker_hits": discourse,
        },
        "criteria": {
            "fluency_coherence": "回答要连续展开，不要一问一答式挤牙膏。",
            "lexical_resource": "用具体名词和动词，不要反复 good, bad, important。",
            "grammar_range_accuracy": "尝试复合句，但不要让从句把句子拖垮。",
            "pronunciation": "此版本未接入音频识别，无法判断发音；这里只评估文字稿。",
        },
        "next_actions": [
            "把一个 30 秒答案扩展成 90 秒，加入例子和对比。",
            "录音后转写，删除 filler，再重新说一遍。",
            "准备 10 个个人经历素材，用于 Part 2 迁移。",
        ],
    }


async def llm_eval(kind: str, prompt: str, content: str) -> dict[str, Any] | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None

    try:
        from openai import AsyncOpenAI
    except Exception:
        return None

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    client = AsyncOpenAI(api_key=api_key)

    system = (
        "You are a strict IELTS examiner and learning coach. "
        "Return JSON only. Estimate band in 0.5 increments. "
        "Do not flatter. Give specific weaknesses and next actions."
    )
    user = {
        "kind": kind,
        "prompt": prompt,
        "candidate_response": content,
        "required_json_schema": {
            "band_estimate": "number",
            "criteria": {
                "task_response_or_fluency": "string",
                "coherence": "string",
                "lexical_resource": "string",
                "grammar": "string",
            },
            "top_weaknesses": ["string"],
            "specific_fixes": ["string"],
            "rewritten_sample": "string",
        },
    }

    try:
        resp = await client.chat.completions.create(
            model=model,
            temperature=0.2,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": json.dumps(user, ensure_ascii=False)},
            ],
            response_format={"type": "json_object"},
        )
        raw = resp.choices[0].message.content or "{}"
        result = _safe_json_loads(raw)
        if not result:
            return None
        result["mode"] = f"llm:{model}"
        result["band_estimate"] = float(result.get("band_estimate", 5.0))
        return result
    except Exception as exc:
        return {
            "band_estimate": local_writing_eval(prompt, content)["band_estimate"],
            "mode": "llm_failed_local_fallback",
            "error": str(exc),
            "fallback": local_writing_eval(prompt, content),
        }


async def evaluate_and_store(kind: str, task_id: int | None, prompt: str, content: str) -> dict[str, Any]:
    if kind == "writing":
        result = await llm_eval("writing", prompt, content) or local_writing_eval(prompt, content)
        skill = "writing_task2"
    elif kind == "speaking":
        result = await llm_eval("speaking", prompt, content) or local_speaking_eval(prompt, content)
        skill = "speaking"
    else:
        raise ValueError("kind must be writing or speaking")

    band = float(result.get("band_estimate", 5.0))
    sub_id = db.execute(
        """
        INSERT INTO submissions (task_id, skill, prompt, content, band_estimate, feedback_json)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (task_id, skill, prompt, content, band, json.dumps(result, ensure_ascii=False)),
    )

    # 用提交结果回写技能画像；新估计占 35%，旧画像占 65%，避免一次波动毁掉计划。
    old = db.query_one("SELECT * FROM skill_scores WHERE skill = ?", (skill,))
    if old:
        new_band = round(float(old["band"]) * 0.65 + band * 0.35, 2)
        new_conf = min(0.95, float(old["confidence"]) + 0.05)
        db.execute(
            """
            UPDATE skill_scores
            SET band = ?, confidence = ?, updated_at = CURRENT_TIMESTAMP
            WHERE skill = ?
            """,
            (new_band, new_conf, skill),
        )

    return {"submission_id": sub_id, "feedback": result}
