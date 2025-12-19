# Excel → Google Calendar Sync (локально)

Локальное веб-приложение на FastAPI для:
- хранения задач в Excel (tasks.xlsx),
- редактирования задач через браузер,
- синхронизации задач в Google Calendar.

## Требования
- Windows 10/11
- Python 3.11+ (рекомендуется 3.11/3.12)
- PowerShell
- Google OAuth credentials (credentials.json)

## Структура проекта (минимальная)
- app/
  - main.py
  - config.py
  - calendar_client.py
  - sync_service.py
  - sources/
    - excel.py
    - base.py
    - __init__.py
- requirements.txt
- tasks.xlsx
- credentials.json
- token.json (создастся автоматически)

## Подготовка файлов
1) tasks.xlsx должен лежать в корне проекта и иметь лист `Tasks` с колонками:
`uid, title, start, end, description, location`
Дата в формате: `YYYY-MM-DD HH:MM`

2) credentials.json положить в корень проекта (Google OAuth Desktop Client).

3) (Опционально) .env в корне:
TZ=Europe/Moscow

## Установка и запуск
### 1) Виртуальное окружение
```powershell
cd C:\programs\project
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -r requirements.txt
