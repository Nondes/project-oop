from __future__ import annotations

from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .config import settings
from .sources.excel import ExcelSource
from .calendar_client import GoogleCalendarClient
from .sync_service import SyncService


app = FastAPI(title="Excel → Google Calendar Sync", version="1.0.0")

DT_FMT = "%Y-%m-%d %H:%M"


class TaskIn(BaseModel):
    uid: str
    title: str
    start: str  # YYYY-MM-DD HH:MM
    end: str    # YYYY-MM-DD HH:MM
    description: str | None = ""
    location: str | None = ""


class TaskOut(TaskIn):
    duration_minutes: int


def calc_duration_minutes(start: str, end: str) -> int:
    s = datetime.strptime(start, DT_FMT)
    e = datetime.strptime(end, DT_FMT)
    return max(0, int((e - s).total_seconds() // 60))


def make_sync() -> SyncService:
    gcal = GoogleCalendarClient(
        credentials_file=settings.GOOGLE_CREDENTIALS_FILE,
        token_file=settings.GOOGLE_TOKEN_FILE,
        calendar_id=settings.GOOGLE_CALENDAR_ID,
    )
    return SyncService(gcal=gcal)


@app.get("/", response_class=HTMLResponse)
def home():
    src = ExcelSource(settings.EXCEL_PATH, settings.EXCEL_SHEET)
    excel_ok = src.health()[0]
    google_ok = settings.google_is_configured()

    def badge(ok: bool):
        return "<span class='ok'>OK</span>" if ok else "<span class='bad'>НЕ НАСТРОЕНО</span>"

    html = f"""
<!doctype html>
<html>
<head>
<meta charset="utf-8"/>
<title>Excel → Google Calendar</title>
<style>
body {{ font-family: Arial, sans-serif; margin:0; background:#f4f6f8; }}
nav {{ background:#1f2937; padding:14px; color:#fff; position:sticky; top:0; }}
nav a {{ color:#fff; margin-right:18px; text-decoration:none; font-weight:600; }}
main {{ max-width:1100px; margin:24px auto; padding:20px; }}
.card {{ background:#fff; border-radius:12px; padding:20px; margin-bottom:20px; box-shadow:0 4px 14px rgba(0,0,0,.08); }}
.ok {{ color:#0a7b34; font-weight:700; }}
.bad {{ color:#b00020; font-weight:700; }}
button {{ padding:10px 14px; border-radius:10px; border:none; cursor:pointer; font-size:14px; }}
.primary {{ background:#2563eb; color:#fff; }}
.secondary {{ background:#e5e7eb; }}
.danger {{ background:#ef4444; color:#fff; }}
input, textarea {{ width:100%; padding:10px; border-radius:10px; border:1px solid #d1d5db; font-size:14px; }}
label {{ font-weight:600; font-size:13px; display:block; margin:10px 0 6px; }}
.grid {{ display:grid; grid-template-columns: 1fr 1fr; gap:14px; }}
table {{ width:100%; border-collapse:collapse; }}
th, td {{ padding:10px; border-bottom:1px solid #e5e7eb; vertical-align:top; font-size:14px; }}
th {{ text-align:left; background:#f9fafb; position:sticky; top:52px; }}
.small {{ color:#6b7280; font-size:12px; }}
pre {{ background:#111; color:#eee; padding:14px; border-radius:10px; overflow:auto; }}
code {{ background:#eee; padding:2px 6px; border-radius:6px; }}
.actions button {{ margin-right:8px; }}
.rowerr {{ color:#b00020; font-size:12px; }}
</style>
</head>
<body>

<nav>
  <a href="/">🏠 Главная</a>
  <a href="#tasks">🧾 Задачи</a>
  <a href="#sync">🔄 Синхронизация</a>
  <a href="/docs">📄 Swagger</a>
</nav>

<main>

<div class="card">
  <h2>Статус</h2>
  <p>Google: {badge(google_ok)} (нужен файл <code>credentials.json</code>)</p>
  <p>Excel: {badge(excel_ok)} (нужен файл <code>{settings.EXCEL_PATH}</code>, лист <code>{settings.EXCEL_SHEET}</code>)</p>
  <p class="small">Формат даты: <code>YYYY-MM-DD HH:MM</code></p>
</div>

<div class="card" id="tasks">
  <h2>Задачи (редактирование → сохраняется в Excel)</h2>

  <div class="grid">
    <div>
      <label>UID (уникальный ключ)</label>
      <input id="f_uid" placeholder="task-1" />
    </div>
    <div>
      <label>Название</label>
      <input id="f_title" placeholder="Встреча / Дедлайн / ..." />
    </div>
    <div>
      <label>Начало</label>
      <input id="f_start" placeholder="2025-12-19 10:00" />
    </div>
    <div>
      <label>Конец</label>
      <input id="f_end" placeholder="2025-12-19 11:30" />
    </div>
    <div>
      <label>Локация</label>
      <input id="f_location" placeholder="Офис / Zoom / ..." />
    </div>
    <div>
      <label>Описание</label>
      <input id="f_description" placeholder="Короткое описание" />
    </div>
  </div>

  <div style="margin-top:14px;">
    <button class="primary" onclick="saveTask()">💾 Сохранить (в Excel)</button>
    <button class="secondary" onclick="clearForm()">Очистить</button>
    <span id="formMsg" class="small" style="margin-left:12px;"></span>
  </div>

  <hr style="margin:18px 0; border:none; border-top:1px solid #e5e7eb;" />

  <div style="display:flex; gap:10px; align-items:center; margin-bottom:12px;">
    <button class="secondary" onclick="loadTasks()">🔄 Обновить список</button>
    <input id="q" placeholder="Поиск по названию/описанию..." style="max-width:360px;" oninput="renderTable()" />
  </div>

  <div style="overflow:auto; max-height:520px; border:1px solid #e5e7eb; border-radius:12px;">
    <table>
      <thead>
        <tr>
          <th>UID</th>
          <th>Название</th>
          <th>Начало</th>
          <th>Конец</th>
          <th>Длительность</th>
          <th>Локация / Описание</th>
          <th>Действия</th>
        </tr>
      </thead>
      <tbody id="tbody"></tbody>
    </table>
  </div>
</div>

<div class="card" id="sync">
  <h2>Синхронизация в Google Calendar</h2>
  <button class="primary" onclick="runSync()">🔄 Запустить синхронизацию</button>
  <p id="syncStatus" class="small"></p>
  <pre id="syncResult">Результат появится здесь</pre>
</div>

<div class="card">
  <h2>Что должно быть в корне проекта</h2>
  <ul>
    <li><code>credentials.json</code> — Google OAuth</li>
    <li><code>token.json</code> — появится автоматически после входа</li>
    <li><code>{settings.EXCEL_PATH}</code> — Excel с задачами</li>
  </ul>
</div>

</main>

<script>
let TASKS = [];

function esc(s) {{
  return String(s ?? "").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
}}

async function loadTasks() {{
  const r = await fetch("/api/tasks");
  if (!r.ok) {{
    const t = await r.text();
    alert("Ошибка загрузки задач: " + t);
    return;
  }}
  TASKS = await r.json();
  renderTable();
}}

function renderTable() {{
  const q = document.getElementById("q").value.toLowerCase().trim();
  const items = q
    и? TASKS.filter(t => (
      (t.title||"").toLowerCase().includes(q) ||
      (t.description||"").toLowerCase().includes(q) ||
      (t.location||"").toLowerCase().includes(q) ||
      (t.uid||"").toLowerCase().includes(q)
    ))
    : TASKS;

  const tb = document.getElementById("tbody");
  tb.innerHTML = "";

  for (const t of items) {{
    const dur = t.duration_minutes ?? 0;
    const hh = Math.floor(dur/60);
    const mm = dur % 60;
    const durTxt = (hh>0 ? (hh+"ч ") : "") + mm + "м";

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><code>${{esc(t.uid)}}</code></td>
      <td>${{esc(t.title)}}</td>
      <td>${{esc(t.start)}}</td>
      <td>${{esc(t.end)}}</td>
      <td>${{esc(durTxt)}}</td>
      <td>
        <div><b>${{esc(t.location)}}</b></div>
        <div class="small">${{esc(t.description)}}</div>
      </td>
      <td class="actions">
        <button class="secondary" onclick="editTask('${{esc(t.uid)}}')">Ред.</button>
        <button class="danger" onclick="delTask('${{esc(t.uid)}}')">Удал.</button>
      </td>
    `;
    tb.appendChild(tr);
  }}
}}

function editTask(uid) {{
  const t = TASKS.find(x => x.uid === uid);
  if (!t) return;
  document.getElementById("f_uid").value = t.uid || "";
  document.getElementById("f_title").value = t.title || "";
  document.getElementById("f_start").value = t.start || "";
  document.getElementById("f_end").value = t.end || "";
  document.getElementById("f_location").value = t.location || "";
  document.getElementById("f_description").value = t.description || "";
  document.getElementById("formMsg").innerText = "Загружено для редактирования";
  window.location.hash = "#tasks";
}}

function clearForm() {{
  for (const id of ["f_uid","f_title","f_start","f_end","f_location","f_description"]) {{
    document.getElementById(id).value = "";
  }}
  document.getElementById("formMsg").innerText = "";
}}

async function saveTask() {{
  const payload = {{
    uid: document.getElementById("f_uid").value.trim(),
    title: document.getElementById("f_title").value.trim(),
    start: document.getElementById("f_start").value.trim(),
    end: document.getElementById("f_end").value.trim(),
    location: document.getElementById("f_location").value.trim(),
    description: document.getElementById("f_description").value.trim(),
  }};

  if (!payload.uid || !payload.title || !payload.start || !payload.end) {{
    alert("Нужно заполнить: uid, title, start, end");
    return;
  }}

  const r = await fetch("/api/tasks", {{
    method: "POST",
    headers: {{ "Content-Type": "application/json" }},
    body: JSON.stringify(payload),
  }});

  if (!r.ok) {{
    const j = await r.json().catch(() => null);
    alert("Ошибка сохранения: " + (j?.detail ?? (await r.text())));
    return;
  }}

  document.getElementById("formMsg").innerText = "Сохранено в Excel ✅";
  await loadTasks();
}}

async function delTask(uid) {{
  if (!confirm("Удалить задачу " + uid + " из Excel?")) return;
  const r = await fetch("/api/tasks/" + encodeURIComponent(uid), {{ method: "DELETE" }});
  if (!r.ok) {{
    alert("Ошибка удаления: " + await r.text());
    return;
  }}
  await loadTasks();
}}

async function runSync() {{
  document.getElementById("syncStatus").innerText = "Выполняется...";
  try {{
    const r = await fetch("/sync/poll", {{ method: "POST" }});
    const j = await r.json();
    document.getElementById("syncStatus").innerText = "Готово";
    document.getElementById("syncResult").innerText = JSON.stringify(j, null, 2);
  }} catch(e) {{
    document.getElementById("syncStatus").innerText = "Ошибка";
    document.getElementById("syncResult").innerText = String(e);
  }}
}}

loadTasks();
</script>

</body>
</html>
"""
    return html


@app.get("/api/tasks", response_model=list[TaskOut])
def api_tasks():
    src = ExcelSource(settings.EXCEL_PATH, settings.EXCEL_SHEET)
    ok, msg = src.health()
    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    out: list[TaskOut] = []
    for t in src.fetch():
        out.append(TaskOut(
            uid=t.uid,
            title=t.title,
            start=t.start,
            end=t.end,
            description=t.description or "",
            location=t.location or "",
            duration_minutes=calc_duration_minutes(t.start, t.end),
        ))
    return out


@app.post("/api/tasks")
def api_task_upsert(task: TaskIn):
    src = ExcelSource(settings.EXCEL_PATH, settings.EXCEL_SHEET)
    ok, msg = src.health()
    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    try:
        datetime.strptime(task.start, DT_FMT)
        datetime.strptime(task.end, DT_FMT)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Bad datetime format. Use {DT_FMT}")

    created, updated = src.upsert(task.model_dump())
    return {"ok": True, "created": created, "updated": updated}


@app.delete("/api/tasks/{uid}")
def api_task_delete(uid: str):
    src = ExcelSource(settings.EXCEL_PATH, settings.EXCEL_SHEET)
    ok, msg = src.health()
    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    deleted = src.delete(uid)
    return {"ok": True, "deleted": deleted}


@app.post("/sync/poll")
def sync_poll():
    src = ExcelSource(settings.EXCEL_PATH, settings.EXCEL_SHEET)
    ok, msg = src.health()
    if not ok:
        return {"ok": False, "error": msg}

    tasks = list(src.fetch())
    if not tasks:
        return {"ok": True, "created": 0, "updated": 0, "errors": [], "note": "No tasks found in Excel"}

    if not settings.google_is_configured():
        return {"ok": False, "error": "Google is not configured. Put credentials.json in project root."}

    sync = make_sync()
    return sync.sync_tasks(tasks)
