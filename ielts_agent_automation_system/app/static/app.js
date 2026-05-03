const $ = (id) => document.getElementById(id);

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status}: ${text}`);
  }
  return res.json();
}

function jsonBody(obj) {
  return { method: "POST", body: JSON.stringify(obj) };
}

function skillName(skill) {
  const map = {
    listening: "听力",
    reading: "阅读",
    writing_task1: "写作 Task 1",
    writing_task2: "写作 Task 2",
    speaking: "口语",
    vocabulary: "词汇",
    grammar: "语法",
  };
  return map[skill] || skill;
}

async function loadDashboard() {
  const data = await api("/api/dashboard");
  $("targetBand").value = data.profile.target_band;
  $("minutesPerDay").value = data.profile.minutes_per_day;
  if (data.profile.exam_date) $("examDate").value = data.profile.exam_date;

  renderSkills(data.skills);
  renderTasks(data.today_tasks);
  $("planSummary").textContent =
    `今日任务 ${data.today_tasks.length} 个，未完成 ${data.open_task_count} 个，到期单词 ${data.due_vocab_count} 个。`;
}

function renderSkills(skills) {
  $("skills").innerHTML = skills.map(s => `
    <div class="skill">
      <span class="badge">${skillName(s.skill)}</span>
      <strong>${Number(s.band).toFixed(2)}</strong>
      <span class="small">confidence: ${Number(s.confidence).toFixed(2)}</span>
    </div>
  `).join("");
}

function renderTasks(tasks) {
  if (!tasks || !tasks.length) {
    $("tasks").innerHTML = `<p class="small">还没有今日任务。点击“生成今日计划”。</p>`;
    return;
  }
  $("tasks").innerHTML = tasks.map(t => `
    <div class="task ${t.status === "done" ? "done" : ""}">
      <h3>${t.priority}. ${t.title}</h3>
      <p>
        <span class="badge">${skillName(t.skill)}</span>
        <span class="badge">${t.task_type}</span>
        <span class="badge">${t.duration_min} 分钟</span>
        <span class="badge">${t.status}</span>
      </p>
      <p>${t.description}</p>
      ${t.status !== "done" ? `<button onclick="completeTask(${t.id})">标记完成</button>` : ""}
    </div>
  `).join("");
}

async function completeTask(id) {
  await api(`/api/tasks/${id}/complete`, { method: "POST" });
  await loadDashboard();
}

async function saveProfile() {
  await api("/api/profile", jsonBody({
    target_band: Number($("targetBand").value),
    exam_date: $("examDate").value || null,
    minutes_per_day: Number($("minutesPerDay").value),
  }));
  await loadDashboard();
}

async function diagnostic() {
  await api("/api/diagnostic", jsonBody({
    listening_correct: Number($("listeningCorrect").value),
    reading_correct: Number($("readingCorrect").value),
    writing_self_band: Number($("writingSelf").value),
    speaking_self_band: Number($("speakingSelf").value),
    vocab_self_band: Number($("vocabSelf").value),
    grammar_self_band: Number($("grammarSelf").value),
  }));
  await loadDashboard();
}

async function planToday() {
  const data = await api("/api/plan/today", { method: "POST" });
  $("planSummary").textContent = data.summary;
  renderTasks(data.tasks);
}

async function evaluate(kind) {
  $("evalResult").textContent = "评估中...";
  const data = await api(`/api/evaluate/${kind}`, jsonBody({
    task_id: null,
    prompt: $("evalPrompt").value,
    content: $("evalContent").value,
  }));
  $("evalResult").textContent = JSON.stringify(data.feedback, null, 2);
  await loadDashboard();
}

async function addVocab() {
  await api("/api/vocab", jsonBody({
    word: $("word").value,
    meaning: $("meaning").value,
    example: $("example").value || null,
  }));
  $("word").value = "";
  $("meaning").value = "";
  $("example").value = "";
  await loadDueVocab();
}

async function loadDueVocab() {
  const data = await api("/api/vocab/due");
  if (!data.cards.length) {
    $("vocabDue").innerHTML = `<p class="small">没有到期单词。</p>`;
    return;
  }
  $("vocabDue").innerHTML = data.cards.map(c => `
    <div class="vocab">
      <h3>${c.word}</h3>
      <p>${c.meaning}</p>
      ${c.example ? `<p class="small">${c.example}</p>` : ""}
      <p class="small">interval: ${c.interval_days} days | ease: ${c.ease} | reps: ${c.reps}</p>
      <div class="row">
        ${[0,1,2,3,4,5].map(q => `<button onclick="reviewVocab(${c.id}, ${q})">${q}</button>`).join("")}
      </div>
    </div>
  `).join("");
}

async function reviewVocab(id, quality) {
  await api(`/api/vocab/${id}/review`, jsonBody({ quality }));
  await loadDueVocab();
}

$("refreshBtn").onclick = loadDashboard;
$("saveProfileBtn").onclick = saveProfile;
$("diagnosticBtn").onclick = diagnostic;
$("planBtn").onclick = planToday;
$("evalWritingBtn").onclick = () => evaluate("writing");
$("evalSpeakingBtn").onclick = () => evaluate("speaking");
$("addVocabBtn").onclick = addVocab;
$("loadDueBtn").onclick = loadDueVocab;

loadDashboard().catch(err => {
  console.error(err);
  alert(err.message);
});
