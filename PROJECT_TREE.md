# Дерево проекта CleverProve

Актуальная структура файлов и модулей проекта **«Платформа интеллектуальных викторин»** (Django + SQLite + Native JS + Docker Compose), предназначенная для быстрой навигации разработчиков и LLM.

```text
CleverProve/
├── .dockerignore                          # Исключения для сборки Docker-образа
├── .env.example                           # Шаблон переменных окружения (.env)
├── .gitignore                             # Исключения Git (.env, db.sqlite3, .venv, __pycache__)
├── Dockerfile                             # Образ Python 3.13 + автозапуск миграций, сидера и сервера
├── docker-compose.yml                     # Сервис web + именованные тома (sqlite_data, media_data, static_data)
├── manage.py                              # Точка входа CLI Django
├── PROJECT_TREE.md                        # Данный файл со структурой проекта
├── README.md                              # Документация: архитектура, БД, запуск (локально и Docker), API, тесты
├── requirements.txt                       # Зафиксированные зависимости Python
│
├── config/                                # Конфигурация Django-проекта
│   ├── __init__.py
│   ├── settings.py                        # Настройки (.env, SQLite/DJANGO_DB_PATH, Auth, Security, Static/Media)
│   ├── urls.py                            # Корневой роутинг: /admin/, /accounts/, /api/v1/, quizzes + 403/404
│   └── wsgi.py                            # WSGI-точка входа
│
├── apps/
│   ├── __init__.py
│   │
│   ├── accounts/                          # Приложение пользователей, ролей и аутентификации
│   │   ├── __init__.py
│   │   ├── admin.py                       # CustomUserAdmin с UserProfileInline и UserProfileAdmin
│   │   ├── apps.py                        # Конфиг приложения (подключение signals.py)
│   │   ├── forms.py                       # BootstrapFormMixin, UserLoginForm, UserRegisterForm, ProfileUpdateForm
│   │   ├── models.py                      # UserProfile (роли: participant, organizer, admin)
│   │   ├── services.py                    # ensure_role_groups(), assign_user_role()
│   │   ├── signals.py                     # Автосоздание UserProfile при создании User
│   │   ├── urls.py                        # /accounts/login/, /logout/, /register/, /profile/
│   │   ├── views.py                       # CustomLoginView, CustomLogoutView, register_view, profile_view
│   │   └── migrations/
│   │       ├── __init__.py
│   │       └── 0001_initial.py
│   │
│   └── quizzes/                           # Основное приложение викторин, попыток и рейтинга
│       ├── __init__.py
│       ├── admin.py                       # QuizAdmin, QuestionAdmin (+ChoiceInline), ChoiceAdmin, QuizAttemptAdmin, UserAnswerAdmin
│       ├── apps.py                        # Конфиг приложения
│       ├── forms.py                       # QuizForm, QuestionForm, ChoiceForm, ChoiceInlineFormSet (валидация)
│       ├── models.py                      # Quiz, Question, Choice, QuizAttempt, UserAnswer
│       ├── permissions.py                 # is_organizer, is_quiz_manager, organizer_required
│       ├── services.py                    # CRUD, серверный таймер, подсчёт баллов, рейтинги (локальный и глобальный)
│       ├── tests.py                       # 12 автотестов (CRUD, валидация, права 403, таймер, REST API, CSRF)
│       ├── urls.py                        # HTML-маршруты каталога, прохождения, рейтинга и кабинета организатора
│       ├── views.py                       # HTML views (публичные, участника и организатора)
│       ├── api/                           # Выделенный пакет REST API (/api/v1/)
│       │   ├── __init__.py
│       │   ├── permissions.py             # api_login_required (401), api_organizer_required (401/403)
│       │   ├── serializers.py             # JSON-сериализация викторин (без is_correct), попыток и рейтинга
│       │   ├── urls.py                    # Маршруты API
│       │   └── views.py                   # JSON endpoints (quizzes, detail, start, submit, leaderboard)
│       ├── management/
│       │   ├── __init__.py
│       │   └── commands/
│       │       ├── __init__.py
│       │       └── seed_data.py           # Команда manage.py seed_data [--flush]
│       └── migrations/
│           ├── __init__.py
│           └── 0001_initial.py
│
├── static/                                # Статические файлы
│   ├── css/
│   │   └── main.css                       # Пользовательские стили поверх Bootstrap 5
│   └── js/
│       └── timer.js                       # Нативный JS-таймер обратного отсчёта и автоотправка формы
│
└── templates/                             # HTML-шаблоны (Django Templates + Bootstrap 5 CDN)
    ├── base.html                          # Базовый шаблон (навигация с учётом ролей, flash-сообщения)
    ├── 403.html                           # Кастомная страница ошибки 403
    ├── 404.html                           # Кастомная страница ошибки 404
    ├── accounts/
    │   ├── login.html
    │   ├── profile.html
    │   └── register.html
    └── quizzes/
        ├── attempt_result.html            # Итоги попытки и разбор ответов
        ├── leaderboard.html               # Глобальный и локальный рейтинги
        ├── quiz_attempt.html              # Интерфейс прохождения викторины с таймером
        ├── quiz_detail.html               # Карточка викторины и история попыток
        ├── quiz_list.html                 # Каталог опубликованных викторин с поиском/фильтрацией
        └── organizer/                     # Шаблоны кабинета организатора
            ├── question_confirm_delete.html
            ├── question_form.html
            ├── quiz_confirm_delete.html
            ├── quiz_form.html
            ├── quiz_list.html
            └── quiz_manage.html
```

## Ключевые точки входа для быстрого анализа

- **Бизнес-логика**: `apps/quizzes/services.py` (CRUD, таймер, начисление баллов, рейтинги) и `apps/accounts/services.py` (роли и группы).
- **Модели БД**: `apps/accounts/models.py` (`UserProfile`) и `apps/quizzes/models.py` (`Quiz`, `Question`, `Choice`, `QuizAttempt`, `UserAnswer`).
- **REST API**: `apps/quizzes/api/views.py`, `apps/quizzes/api/serializers.py`, `apps/quizzes/api/permissions.py`.
- **Тесты**: `apps/quizzes/tests.py` (запуск: `python manage.py test`).
