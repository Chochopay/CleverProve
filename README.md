# CleverProve — Платформа интеллектуальных викторин

Веб-платформа для создания, проведения и прохождения интеллектуальных викторин с серверным контролем времени, нативным JS-таймером, автоматическим подсчётом баллов, системой ролей и рейтингом участников (Leaderboard).

---

## 1. Описание проекта, ролей и бизнес-логики

### Роли пользователей
1. **Гость (анонимный пользователь)** — просмотр каталога опубликованных викторин, глобального и локального рейтингов, регистрация и вход.
2. **Участник (`participant`)** — прохождение опубликованных викторин, просмотр истории попыток и детального разбора ответов.
3. **Организатор (`organizer`)** — создание, редактирование, публикация и удаление **собственных** викторин, управление вопросами и вариантами ответа.
4. **Администратор (`admin`)** — полный доступ ко всем викторинам, ролям пользователей и панели Django Admin.

### Ключевая бизнес-логика (`apps/quizzes/services.py`)
- **Серверный и клиентский таймер**: при старте попытки сервер фиксирует `started_at` и `expires_at = started_at + time_limit_seconds`. На клиенте нативный скрипт `static/js/timer.js` отображает обратный отсчёт, меняет цвет при остатке `< 40%` и `< 20%` и автоматически отправляет форму при `00:00`. При отправке ответов сервер проверяет `timezone.now() <= expires_at` — просроченная попытка переводится в статус `timed_out`, а накрутка баллов после истечения времени невозможна.
- **Подсчёт баллов**:
  - `single` (один вариант): выбран ровно 1 правильный вариант → начисляются полные `question.points`.
  - `multiple` (несколько вариантов): точное совпадение множества выбранных вариантов со множеством правильных → начисляются полные `question.points`.
- **Рейтинг (Leaderboard)**:
  - **По конкретной викторине**: учитывается лучшая завершённая попытка каждого участника (сортировка по убыванию баллов, затем по меньшему затраченному времени).
  - **Глобальный рейтинг**: сумма лучших результатов каждого участника по всем опубликованным викторинам.

---

## 2. Модели и связи базы данных

1. **`UserProfile`** (`apps.accounts.models`) — `OneToOneField` к `User`, поля `role` (`participant`, `organizer`, `admin`), `bio`, `created_at`.
2. **`Quiz`** (`apps.quizzes.models`) — `author` (`ForeignKey -> User`), `title`, `slug` (уникальный), `description`, `time_limit_seconds` (`>= 10`), `status` (`draft`, `published`, `archived`), `max_attempts`, `created_at`, `updated_at`.
3. **`Question`** (`apps.quizzes.models`) — `quiz` (`ForeignKey -> Quiz`), `text`, `question_type` (`single`, `multiple`), `difficulty` (`easy`, `medium`, `hard`), `points` (`>= 1`), `order` (уникальный в рамках викторины).
4. **`Choice`** (`apps.quizzes.models`) — `question` (`ForeignKey -> Question`), `text`, `is_correct`.
5. **`QuizAttempt`** (`apps.quizzes.models`) — `quiz` (`ForeignKey -> Quiz`), `user` (`ForeignKey -> User`), `started_at`, `expires_at`, `finished_at`, `status` (`in_progress`, `completed`, `timed_out`), `score`, `max_possible_score`.
6. **`UserAnswer`** (`apps.quizzes.models`) — `attempt` (`ForeignKey -> QuizAttempt`), `question` (`ForeignKey -> Question`), `selected_choices` (`ManyToManyField -> Choice`), `is_correct`, `awarded_points`, `answered_at` (уникальность пары `(attempt, question)`).

---

## 3. Запуск проекта (2 способа)

### Способ 1. Локальный запуск (Python + venv)

#### Шаг 1. Клонирование и создание виртуального окружения

Windows (PowerShell):
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Linux / macOS:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

#### Шаг 2. Установка зависимостей
```bash
pip install -r requirements.txt
```

#### Шаг 3. Настройка переменных окружения (`.env`)
Скопируйте `.env.example` в `.env` и при необходимости задайте свой `DJANGO_SECRET_KEY`:
```powershell
Copy-Item .env.example .env
```

#### Шаг 4. Применение миграций и заполнение тестовыми данными (`seed_data`)
```bash
python manage.py migrate
python manage.py seed_data
```

#### Шаг 5. Запуск сервера разработки
```bash
python manage.py runserver
```
Приложение будет доступно по адресу `http://127.0.0.1:8000/`, панель администратора — `http://127.0.0.1:8000/admin/`.

#### Шаг 6. Запуск автоматизированных тестов
```bash
python manage.py test
```

---

### Способ 2. Запуск через Docker Compose

Предварительно установите Docker и Docker Compose (Docker Desktop на Windows/macOS).

#### Шаг 1. Сборка и запуск контейнера
```bash
docker compose up --build
```
При старте контейнер автоматически:
1. Применит миграции (`python manage.py migrate --noinput`).
2. Заполнит базу тестовыми данными (`python manage.py seed_data`).
3. Запустит сервер Django на `http://127.0.0.1:8000/`.

База данных SQLite и важные данные приложения сохраняются в именованных Docker-томах (`volumes`) и не пропадают при перезапуске контейнера:
- `sqlite_data` (`/app/data/db.sqlite3`) — база данных SQLite;
- `media_data` (`/app/media`) — загружаемые медиафайлы;
- `static_data` (`/app/staticfiles`) — собранная статика.

#### Шаг 2. Запуск тестов внутри контейнера
```bash
docker compose exec web python manage.py test
```

#### Шаг 3. Остановка контейнеров
```bash
docker compose down
```
Для полной очистки базы данных (удаление тома `sqlite_data`):
```bash
docker compose down -v
```

---

### Тестовые учётные записи (`seed_data`)
- **Администратор**: `admin` / `admin12345`
- **Организаторы**: `organizer_ivan` / `org12345`, `organizer_elena` / `org12345`
- **Участники**: `alice`, `bob`, `charlie`, `diana`, `evgeniy` / `user12345`

---

## 4. Документация по REST API (`/api/v1/`)

| Метод и URL | Назначение | Доступ |
| :--- | :--- | :--- |
| `GET /api/v1/quizzes/?q=&difficulty=` | Список опубликованных викторин с фильтрацией | Все |
| `POST /api/v1/quizzes/` | Создание викторины | Организатор / Админ (`401` / `403`) |
| `GET /api/v1/quizzes/<slug>/` | Детали викторины с вопросами (без `is_correct`) | Все (черновик — только автор/админ) |
| `POST /api/v1/quizzes/<slug>/start/` | Старт попытки с серверным таймером | Авторизованный (`401`) |
| `POST /api/v1/attempts/<id>/submit/` | Отправка ответов и расчёт баллов | Владелец попытки (`401` / `403`) |
| `GET /api/v1/quizzes/<slug>/leaderboard/` | Рейтинг по конкретной викторине | Все |
| `GET /api/v1/leaderboard/` | Глобальный рейтинг платформы | Все |

### Примеры запросов и ответов

**1. Получение списка викторин:**
`GET /api/v1/quizzes/?q=Python`
```json
{
  "count": 1,
  "results": [
    {
      "id": 1,
      "title": "Основы Python и алгоритмов",
      "slug": "python-basics-and-algorithms",
      "author": "organizer_ivan",
      "status": "published",
      "time_limit_seconds": 300,
      "questions_count": 5,
      "total_points": 80
    }
  ]
}
```

**2. Старт попытки и отправка ответов:**
`POST /api/v1/attempts/10/submit/` (с заголовком `X-CSRFToken`)
```json
{
  "answers": {
    "1": [1],
    "2": [5, 7]
  }
}
```
Ответ `200 OK`:
```json
{
  "attempt_id": 10,
  "quiz_slug": "python-basics-and-algorithms",
  "user": "alice",
  "status": "completed",
  "score": 30,
  "max_possible_score": 80,
  "duration_seconds": 42
}
```

---

## 5. Таблица тестовых сценариев (для пояснительной записки)

| № | Тестовый сценарий | Входные данные | Ожидаемый результат | Фактический результат |
| :- | :--- | :--- | :--- | :--- |
| 1 | Создание викторины и вопроса с вариантами (CRUD — Create) | Организатор отправляет форму создания викторины (`time_limit_seconds=240`) и вопроса с 2 вариантами | Записи `Quiz`, `Question`, `Choice` созданы в БД, редирект `302` | Пройден (`OK`) |
| 2 | Поиск викторины и просмотр рейтинга (CRUD — Read) | `GET /?q=Тестовая` и `GET /quizzes/<slug>/leaderboard/` | Найдена викторина и отображён участник в таблице рейтинга (`200 OK`) | Пройден (`OK`) |
| 3 | Валидация некорректного таймера викторины | `QuizForm` с `time_limit_seconds=0` | Форма невалидна, ошибка у поля `time_limit_seconds` | Пройден (`OK`) |
| 4 | Валидация вопроса без правильного варианта ответа | `ChoiceInlineFormSet` с 2 вариантами без `is_correct=True` | Формсет невалиден, ошибка в `non_form_errors` | Пройден (`OK`) |
| 5 | Редактирование и удаление викторины (CRUD — Update/Delete) | Организатор меняет название/таймер своей викторины, затем отправляет POST на удаление | Поля обновлены в БД, после удаления запись отсутствует (`exists() == False`) | Пройден (`OK`) |
| 6 | Разграничение прав и ролей (403 Forbidden) | Участник открывает `/organizer/quizzes/`; другой организатор открывает редактирование чужой викторины | Отказ в доступе с кодом `403` | Пройден (`OK`) |
| 7 | Прохождение викторины и подсчёт баллов (`single` + `multiple`) | Участник стартует попытку и отправляет верные ответы на 2 вопроса (10 + 20 б.) | Статус `completed`, `score == 30` | Пройден (`OK`) |
| 8 | Защита от накрутки баллов после истечения таймера | Отправка ответов по попытке, у которой `expires_at` в прошлом | Статус `timed_out`, `score == 0`, поздние ответы не засчитаны | Пройден (`OK`) |
| 9 | REST API: получение деталей без утечки ответов | `GET /api/v1/quizzes/<slug>/` | `200 OK`, в массиве `choices` отсутствует поле `is_correct` | Пройден (`OK`) |
| 10 | REST API: права при создании викторины | `POST /api/v1/quizzes/` от анонима, участника и организатора | `401` для анонима, `403` для участника, `201` для организатора | Пройден (`OK`) |
| 11 | REST API: защита от IDOR при отправке попытки и рейтинг | Отправка чужой попытки другим пользователем; затем отправка владельцем и запрос рейтинга | `403` для чужого пользователя, `200` для владельца, `200` на leaderboard | Пройден (`OK`) |
| 12 | Проверка CSRF-защиты | POST-запрос на `/api/v1/quizzes/<slug>/start/` без CSRF-токена | Запрос отклонён с кодом `403` | Пройден (`OK`) |
