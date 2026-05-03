# 雅思 Agent 学习自动化系统

这是一个可直接运行的 IELTS 学习自动化 MVP，包含：

- 诊断档案：目标分数、考试日期、每日学习时长
- Agent 计划器：根据目标、剩余时间、技能短板自动生成每日任务
- 写作/口语评估：本地规则评分；配置 `OPENAI_API_KEY` 后自动使用 LLM 评估
- 任务系统：生成、查看、完成每日学习任务
- 单词 SRS：基于 SM-2 思路的间隔复习
- SQLite 数据库：本地持久化
- FastAPI 后端 + 简单 Web 前端

> 这不是“玩具脚本”。它是一个可运行的基础系统，你可以继续扩展成商业级产品：加登录、多用户、支付、题库、语音识别、错题本、数据看板等。

---

## 1. 启动

```bash
cd ielts_agent_automation_system
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

打开：

```text
http://127.0.0.1:8000
```

API 文档：

```text
http://127.0.0.1:8000/docs
```

---

## 2. 可选：启用 LLM 评估

不配置也能跑，系统会使用本地启发式评分。

```bash
export OPENAI_API_KEY="你的 key"
export OPENAI_MODEL="gpt-4o-mini"
```

---

## 3. 核心接口

### 初始化/修改档案

```bash
curl -X POST http://127.0.0.1:8000/api/profile \
  -H "Content-Type: application/json" \
  -d '{"target_band":7.0,"exam_date":"2026-08-20","minutes_per_day":120}'
```

### 生成今天学习任务

```bash
curl -X POST http://127.0.0.1:8000/api/plan/today
```

### 提交作文评估

```bash
curl -X POST http://127.0.0.1:8000/api/evaluate/writing \
  -H "Content-Type: application/json" \
  -d '{"task_id":1,"prompt":"Some people think...","content":"Nowadays, many people..."}'
```

### 添加单词卡

```bash
curl -X POST http://127.0.0.1:8000/api/vocab \
  -H "Content-Type: application/json" \
  -d '{"word":"mitigate","meaning":"to make something less severe","example":"Policies can mitigate climate risks."}'
```

---

## 4. 项目结构

```text
ielts_agent_automation_system/
  app/
    main.py          # FastAPI 入口
    db.py            # SQLite 数据访问
    schemas.py       # Pydantic 模型
    agent.py         # 学习计划 Agent
    evaluator.py     # 写作/口语评估 Agent
    srs.py           # 单词间隔复习算法
    static/
      index.html
      app.js
      style.css
  tests/
    test_srs.py
  requirements.txt
  README.md
```

---

## 5. 你应该继续扩展的地方

如果你认真做这个产品，下一步不是继续堆功能，而是补三件硬东西：

1. 题库数据：剑桥雅思真题、机经、听力/阅读材料索引。
2. 评分校准：用真实教师评分样本校准 writing/speaking 评分。
3. 学习闭环：每次错题/作文/口语都要回流到技能画像，而不是只生成任务。

当前版本已经给你“骨架 + 自动化闭环”。真正拉开差距的是数据质量和反馈质量。
