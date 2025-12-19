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

2) Запуск сервера
python -m uvicorn app.main:app --reload


Открыть в браузере:
http://127.0.0.1:8000/

Как пользоваться

Добавьте/измените задачу через форму → "Сохранить (в Excel)"

Нажмите "Запустить синхронизацию" → события появятся в Google Calendar

Примечание по авторизации Google

При первом запуске синхронизации откроется окно браузера Google OAuth.
После входа появится файл token.json в корне проекта.


---

## 3) Команды PowerShell (всё, что вводить перед преподом)

### А. Быстрая проверка, что ты в нужной папке и файлы на месте
```powershell
cd C:\programs\project

Test-Path .\credentials.json
Test-Path .\tasks.xlsx


Оба должны вывести True.

B. (Если окружение уже есть) запуск
cd C:\programs\project
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload

C. (Если окружения нет или нужно “с нуля”)
cd C:\programs\project

py -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install -U pip
pip install -r requirements.txt

python -m uvicorn app.main:app --reload

D. Открыть сайт

В браузере:

http://127.0.0.1:8000/

E. Если препод попросит показать API (Swagger)
http://127.0.0.1:8000/docs

F. Если препод попросит “проверить синхронизацию” без кнопки

(через терминал)

curl -Method POST http://127.0.0.1:8000/sync/poll
