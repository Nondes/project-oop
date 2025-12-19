from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse

from .config import settings
from .sources.excel import ExcelSource
from .calendar_client import GoogleCalendarClient
from .sync_service import SyncService


app = FastAPI(title="Excel → Google Calendar Sync", version="1.0.0")


# --- JSON-safe error handler for API routes ---
@app.exception_handler(Exception)
async def api_exception_handler(request: Request, exc: Exception):
    """
    Главное: чтобы фронт не пытался парсить HTML как JSON.
    Для /api/* и /sync/* возвращаем JSON даже при 500.
    """
    path = request.url.path or ""
    if path.startswith("/api/") or path.startswith("/sync/"):
        return JSONResponse(
            status_code=500,
            content={"ok": False, "error": f"{type(exc).__name__}: {exc}"},
        )
    # для главной страницы оставим обычное поведение (пусть FastAPI покажет ошибку),
    # но можно и HTML выдать — сейчас не обязательно.
    return JSONResponse(
        status_code=500,
        content={"ok": False, "error": f"{type(exc).__name__}: {exc}"},
    )


def make_sync() -> SyncService:
    gcal = GoogleCalendarClient(
        credentials_file=settings.GOOGLE_CREDENTIALS_FILE,
        token_file=settings.GOOGLE_TOKEN_FILE,
        calendar_id=settings.GOOGLE_CALENDAR_ID,
        timezone=settings.GOOGLE_TIMEZONE,
    )
    return SyncService(gcal=gcal)


def _duration_minutes(start: str, end: str) -> int | None:
    try:
        from datetime import datetime

        s = datetime.strptime(start, "%Y-%m-%d %H:%M")
        e = datetime.strptime(end, "%Y-%m-%d %H:%M")
        minutes = int((e - s).total_seconds() // 60)
        return max(minutes, 0)
    except Exception:
        return None


@app.get("/", response_class=HTMLResponse)
def home():
    google_ok = settings.google_is_configured()
    excel_ok = ExcelSource(settings.EXCEL_PATH, settings.EXCEL_SHEET).health()[0]

    def badge(ok: bool) -> str:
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
main {{ max-width:980px; margin:30px auto; padding:20px; }}
.card {{ background:#fff; border-radius:12px; padding:20px; margin-bottom:20px; box-shadow:0 4px 14px rgba(0,0,0,.08); }}
.ok {{ color:#0a7b34; font-weight:700; }}
.bad {{ color:#b00020; font-weight:700; }}

button {{ padding:10px 14px; border-radius:10px; border:none; cursor:pointer; font-size:14px; }}
.primary {{ background:#2563eb; color:#fff; }}
.secondary {{ background:#e5e7eb; color:#111; }}
.danger {{ background:#ef4444; color:#fff; }}

pre {{ background:#111; color:#eee; padding:14px; border-radius:10px; overflow:auto; }}
code {{ background:#eee; padding:2px 6px; border-radius:6px; }}

.grid {{ display:grid; grid-template-columns: 1fr 1fr; gap:12px; }}
label {{ display:block; font-size:12px; color:#374151; margin-bottom:6px; }}
input, textarea {{ width:100%; padding:10px; border:1px solid #d1d5db; border-radius:10px; font-size:14px; box-sizing:border-box; }}
textarea {{ min-height:80px; resize:vertical; }}

.tableWrap {{ overflow:auto; }}
table {{ width:100%; border-collapse:collapse; margin-top:12px; }}
th, td {{ padding:8px; border-bottom:1px solid #f1f5f9; text-align:left; white-space:nowrap; }}
td.desc {{ white-space:normal; }}
.small {{ font-size:12px; color:#6b7280; }}
.row {{ display:flex; gap:10px; align-items:center; flex-wrap:wrap; }}
</style>
</head>
<body>

<nav>
  <a href="/">🏠 Главная</a>
  <a href="#tasks">🗒️ Задачи</a>
  <a href="#sync">🔄 Синхронизация</a>
  <a href="#settings">⚙️ Настройки</a>
  <a href="/docs">📄 Swagger</a>
</nav>

<main>

<div class="card">
  <h2>Статус</h2>
  <p>Google: {badge(google_ok)} (нужен файл <code>{settings.GOOGLE_CREDENTIALS_FILE}</code>)</p>
  <p>Excel: {badge(excel_ok)} (нужен файл <code>{settings.EXCEL_PATH}</code>, лист <code>{settings.EXCEL_SHEET}</code>)</p>
  <p class="small">Формат даты: <code>YYYY-MM-DD HH:MM</code> · TZ: <code>{settings.GOOGLE_TIMEZONE}</code></p>
</div>

<div class="card" id="tasks">
  <h2>Задачи (редактирование → сохраняется в Excel)</h2>

  <div class="grid">
    <div>
      <label>UID (уникальный ключ)</label>
      <input name="uid" placeholder="task-1" />
    </div>
    <div>
      <label>Название</label>
      <input name="title" placeholder="Встреча / Дедлайн / ..." />
    </div>
  </div>

  <div class="grid">
    <div>
      <label>Начало</label>
      <input name="start" type="datetime-local" />
    </div>
    <div>
      <label>Конец</label>
      <input name="end" type="datetime-local" />
    </div>
  </div>

  <div class="grid">
    <div>
      <label>Локация</label>
      <input name="location" placeholder="Офис / Zoom / ..." />
    </div>
    <div>
      <label>Описание</label>
      <textarea name="description" placeholder="Короткое описание"></textarea>
    </div>
  </div>

  <div class="row" style="margin-top:10px;">
    <button class="primary" onclick="saveTask()">💾 Сохранить (в Excel)</button>
    <button class="secondary" onclick="clearForm()">Очистить</button>
    <span id="saveMsg" class="small"></span>
  </div>

  <hr style="border:none; border-top:1px solid #eef2f7; margin:16px 0;" />

  <div class="row">
    <button class="secondary" onclick="loadTasks()">🔄 Обновить список</button>
    <input id="q" placeholder="Поиск по названию/описанию..." style="max-width:320px;" oninput="renderFiltered()" />
    <span id="tasksHint" class="small"></span>
  </div>

  <div class="tableWrap">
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
      <tbody id="tasksBody"></tbody>
    </table>
  </div>
</div>

<div class="card" id="sync">
  <h2>Синхронизация в Google Calendar</h2>
  <button class="primary" onclick="runSync()">Запустить синхронизацию</button>
  <p id="syncStatus" class="small"></p>
  <pre id="syncResult">Результат появится здесь</pre>
</div>

<div class="card" id="settings">
  <h2>Что должно быть в корне проекта</h2>
  <ul>
    <li><code>{settings.GOOGLE_CREDENTIALS_FILE}</code> — Google OAuth</li>
    <li><code>{settings.GOOGLE_TOKEN_FILE}</code> — появится автоматически после входа</li>
    <li><code>{settings.EXCEL_PATH}</code> — Excel с задачами</li>
  </ul>
  <h3>Формат Excel</h3>
  <p>Лист: <code>{settings.EXCEL_SHEET}</code></p>
  <p>Колонки: <code>uid, title, start, end, description, location</code></p>
  <p>Дата: <code>YYYY-MM-DD HH:MM</code></p>
</div>

</main>

<script>
let TASKS_CACHE = [];

function esc(s) {{
  return String(s ?? "").replace(/[&<>"']/g, m => ({{
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#039;"
  }}[m]));
}}

function toLocalValue(s) {{
  if (!s) return "";
  return String(s).replace(" ", "T");
}}

function fromLocalValue(s) {{
  if (!s) return "";
  return String(s).replace("T", " ");
}}

function fillForm(t) {{
  document.querySelector('input[name="uid"]').value = t.uid || "";
  document.querySelector('input[name="title"]').value = t.title || "";
  document.querySelector('input[name="start"]').value = toLocalValue(t.start || "");
  document.querySelector('input[name="end"]').value   = toLocalValue(t.end || "");
  document.querySelector('input[name="location"]').value = t.location || "";
  document.querySelector('textarea[name="description"]').value = t.description || "";
  window.scrollTo({{ top: 0, behavior: "smooth" }});
}}

function clearForm() {{
  document.querySelector('input[name="uid"]').value = "";
  document.querySelector('input[name="title"]').value = "";
  document.querySelector('input[name="start"]').value = "";
  document.querySelector('input[name="end"]').value = "";
  document.querySelector('input[name="location"]').value = "";
  document.querySelector('textarea[name="description"]').value = "";
  document.getElementById("saveMsg").textContent = "";
}}

function renderTable(items) {{
  const body = document.getElementById("tasksBody");
  body.innerHTML = "";

  for (const t of items) {{
    const dur = (t.duration_minutes != null) ? `${{t.duration_minutes}} мин` : "";
    const locDesc = [t.location, t.description].filter(Boolean).join(" • ");

    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td>${{esc(t.uid)}}</td>
      <td>${{esc(t.title)}}</td>
      <td>${{esc(t.start)}}</td>
      <td>${{esc(t.end)}}</td>
      <td>${{esc(dur)}}</td>
      <td class="desc">${{esc(locDesc)}}</td>
      <td>
        <button class="secondary" onclick='fillForm(${{JSON.stringify(t)}})'>✏️</button>
        <button class="danger" onclick='deleteTask("${{esc(t.uid)}}")'>🗑️</button>
      </td>
    `;
    body.appendChild(tr);
  }}
}}

function renderFiltered() {{
  const q = (document.getElementById("q").value || "").trim().toLowerCase();
  if (!q) {{
    renderTable(TASKS_CACHE);
    return;
  }}
  const filtered = TASKS_CACHE.filter(t => {{
    const hay = `${{t.uid}} ${{t.title}} ${{t.description}} ${{t.location}}`.toLowerCase();
    return hay.includes(q);
  }});
  renderTable(filtered);
}}

async function readJsonOrText(resp) {{
  const ct = (resp.headers.get("content-type") || "").toLowerCase();
  if (ct.includes("application/json")) {{
    return await resp.json();
  }}
  const txt = await resp.text();
  return {{ ok: false, error: txt }};
}}

async function loadTasks() {{
  const hint = document.getElementById("tasksHint");
  hint.textContent = "Загрузка...";
  try {{
    const r = await fetch("/api/tasks");
    const data = await readJsonOrText(r);
    if (!r.ok) throw new Error(typeof data === "string" ? data : JSON.stringify(data));

    TASKS_CACHE = Array.isArray(data) ? data : [];
    hint.textContent = TASKS_CACHE.length ? `Задач: ${{TASKS_CACHE.length}}` : "Пока нет задач в Excel.";
    renderFiltered();
  }} catch (e) {{
    hint.textContent = "Ошибка загрузки: " + e;
    TASKS_CACHE = [];
    renderTable([]);
  }}
}}

async function saveTask() {{
  const msg = document.getElementById("saveMsg");
  msg.textContent = "Сохранение...";

  const payload = {{
    uid: (document.querySelector('input[name="uid"]').value || "").trim(),
    title: (document.querySelector('input[name="title"]').value || "").trim(),
    start: fromLocalValue(document.querySelector('input[name="start"]').value),
    end: fromLocalValue(document.querySelector('input[name="end"]').value),
    location: (document.querySelector('input[name="location"]').value || "").trim(),
    description: (document.querySelector('textarea[name="description"]').value || "").trim(),
  }};

  if (!payload.uid || !payload.title || !payload.start || !payload.end) {{
    msg.textContent = "Заполни uid, title, start, end";
    return;
  }}

  try {{
    const r = await fetch("/api/tasks", {{
      method: "POST",
      headers: {{ "Content-Type": "application/json" }},
      body: JSON.stringify(payload),
    }});
    const data = await readJsonOrText(r);
    if (!r.ok) {{
      msg.textContent = "Ошибка: " + JSON.stringify(data, null, 2);
      return;
    }}
    msg.textContent = "Сохранено ✅";
    await loadTasks();
  }} catch (e) {{
    msg.textContent = "Ошибка: " + e;
  }}
}}

async function deleteTask(uid) {{
  if (!confirm("Удалить " + uid + "?")) return;
  try {{
    const r = await fetch("/api/tasks/" + encodeURIComponent(uid), {{ method: "DELETE" }});
    const data = await readJsonOrText(r);
    if (!r.ok) {{
      alert("Ошибка удаления: " + JSON.stringify(data, null, 2));
      return;
    }}
    await loadTasks();
  }} catch (e) {{
    alert("Ошибка удаления: " + e);
  }}
}}

async function runSync() {{
  document.getElementById("syncStatus").innerText = "Выполняется...";
  try {{
    const r = await fetch("/sync/poll", {{ method: "POST" }});
    const data = await readJsonOrText(r);
    document.getElementById("syncStatus").innerText = r.ok ? "Готово" : "Ошибка";
    document.getElementById("syncResult").innerText = JSON.stringify(data, null, 2);
  }} catch(e) {{
    document.getElementById("syncStatus").innerText = "Ошибка";
    document.getElementById("syncResult").innerText = String(e);
  }}
}}

document.addEventListener("DOMContentLoaded", () => {{
  loadTasks();
}});
</script>

</body>
</html>
"""
    return html


# -------- API: tasks (Excel) --------

@app.get("/api/tasks")
def api_tasks():
    src = ExcelSource(settings.EXCEL_PATH, settings.EXCEL_SHEET)
    ok, msg = src.health()
    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    out = []
    for t in src.fetch():
        out.append(
            {
                "uid": t.uid,
                "title": t.title,
                "start": t.start,
                "end": t.end,
                "description": t.description,
                "location": t.location,
                "duration_minutes": _duration_minutes(t.start, t.end),
            }
        )
    return out


@app.post("/api/tasks")
def api_upsert_task(payload: dict):
    src = ExcelSource(settings.EXCEL_PATH, settings.EXCEL_SHEET)
    ok, msg = src.health()
    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    uid = str(payload.get("uid", "")).strip()
    title = str(payload.get("title", "")).strip()
    start = str(payload.get("start", "")).strip()
    end = str(payload.get("end", "")).strip()

    if not uid or not title or not start or not end:
        raise HTTPException(status_code=400, detail="uid, title, start, end are required")

    created, updated = src.upsert(
        {
            "uid": uid,
            "title": title,
            "start": start,
            "end": end,
            "description": str(payload.get("description", "") or "").strip(),
            "location": str(payload.get("location", "") or "").strip(),
        }
    )
    return {"ok": True, "created": created, "updated": updated}


@app.delete("/api/tasks/{uid}")
def api_delete_task(uid: str):
    src = ExcelSource(settings.EXCEL_PATH, settings.EXCEL_SHEET)
    ok, msg = src.health()
    if not ok:
        raise HTTPException(status_code=400, detail=msg)

    deleted = src.delete(uid)
    return {"ok": True, "deleted": deleted}


# -------- Sync: Excel -> Google Calendar --------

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
