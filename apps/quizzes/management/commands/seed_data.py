from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import UserProfile
from apps.accounts.services import assign_user_role
from apps.quizzes.models import Choice, Question, Quiz, QuizAttempt, UserAnswer

User = get_user_model()


class Command(BaseCommand):
    help = 'Заполняет базу данных тестовыми пользователями, викторинами, вопросами и попытками для рейтинга.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--flush',
            action='store_true',
            help='Удалить существующие викторины и попытки перед заполнением.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options['flush']:
            QuizAttempt.objects.all().delete()
            Quiz.objects.all().delete()
            self.stdout.write(self.style.WARNING('Существующие викторины и попытки удалены.'))

        users = self._create_users()
        quizzes = self._create_quizzes(users)
        self._create_attempts(users, quizzes)

        self.stdout.write(self.style.SUCCESS('База данных успешно заполнена тестовыми данными!'))

    def _create_users(self) -> dict[str, User]:
        users_spec = [
            ('admin', 'admin@cleverprove.local', 'admin12345', UserProfile.Role.ADMIN, 'Администратор платформы'),
            ('organizer_ivan', 'ivan@cleverprove.local', 'org12345', UserProfile.Role.ORGANIZER, 'Преподаватель Python и алгоритмов'),
            ('organizer_elena', 'elena@cleverprove.local', 'org12345', UserProfile.Role.ORGANIZER, 'Архитектор веб-приложений'),
            ('alice', 'alice@cleverprove.local', 'user12345', UserProfile.Role.PARTICIPANT, 'Студентка 3 курса'),
            ('bob', 'bob@cleverprove.local', 'user12345', UserProfile.Role.PARTICIPANT, 'Любитель бэкенда'),
            ('charlie', 'charlie@cleverprove.local', 'user12345', UserProfile.Role.PARTICIPANT, 'Fullstack-разработчик'),
            ('diana', 'diana@cleverprove.local', 'user12345', UserProfile.Role.PARTICIPANT, 'Участница олимпиад'),
            ('evgeniy', 'evgeniy@cleverprove.local', 'user12345', UserProfile.Role.PARTICIPANT, 'Начинающий разработчик'),
        ]
        created_users = {}
        for username, email, password, role, bio in users_spec:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={'email': email},
            )
            if created:
                user.set_password(password)
                user.save()
            profile = assign_user_role(user, role)
            if bio and profile.bio != bio:
                profile.bio = bio
                profile.save(update_fields=['bio'])
            created_users[username] = user

        self.stdout.write(f'Пользователей подготовлено: {len(created_users)}')
        return created_users

    def _create_quizzes(self, users: dict[str, User]) -> dict[str, Quiz]:
        quizzes_data = [
            {
                'slug': 'python-basics-and-algorithms',
                'title': 'Основы Python и алгоритмов',
                'description': 'Проверка знаний структур данных, сложности алгоритмов и особенностей языка Python.',
                'author': users['organizer_ivan'],
                'time_limit_seconds': 300,
                'status': Quiz.Status.PUBLISHED,
                'max_attempts': 3,
                'questions': [
                    {
                        'order': 1,
                        'text': 'Какая временная сложность поиска элемента по ключу в dict (в среднем)?',
                        'question_type': Question.QuestionType.SINGLE,
                        'difficulty': Question.Difficulty.EASY,
                        'points': 10,
                        'choices': [
                            ('O(1)', True),
                            ('O(log n)', False),
                            ('O(n)', False),
                            ('O(n log n)', False),
                        ],
                    },
                    {
                        'order': 2,
                        'text': 'Какие из перечисленных типов данных в Python являются неизменяемыми (immutable)?',
                        'question_type': Question.QuestionType.MULTIPLE,
                        'difficulty': Question.Difficulty.MEDIUM,
                        'points': 20,
                        'choices': [
                            ('tuple', True),
                            ('list', False),
                            ('str', True),
                            ('frozenset', True),
                            ('dict', False),
                        ],
                    },
                    {
                        'order': 3,
                        'text': 'Что вернёт выражение bool([]) в Python?',
                        'question_type': Question.QuestionType.SINGLE,
                        'difficulty': Question.Difficulty.EASY,
                        'points': 10,
                        'choices': [
                            ('False', True),
                            ('True', False),
                            ('None', False),
                            ('TypeError', False),
                        ],
                    },
                    {
                        'order': 4,
                        'text': 'Какой алгоритм сортировки гарантирует сложность O(n log n) в худшем случае?',
                        'question_type': Question.QuestionType.SINGLE,
                        'difficulty': Question.Difficulty.HARD,
                        'points': 25,
                        'choices': [
                            ('Сортировка слиянием (Merge Sort)', True),
                            ('Быстрая сортировка (Quick Sort)', False),
                            ('Пузырьковая сортировка (Bubble Sort)', False),
                            ('Сортировка вставками (Insertion Sort)', False),
                        ],
                    },
                    {
                        'order': 5,
                        'text': 'Какие ключевые слова используются для создания генератора или корутины?',
                        'question_type': Question.QuestionType.MULTIPLE,
                        'difficulty': Question.Difficulty.MEDIUM,
                        'points': 15,
                        'choices': [
                            ('yield', True),
                            ('async def', True),
                            ('return', False),
                            ('lambda', False),
                        ],
                    },
                ],
            },
            {
                'slug': 'django-and-web-architecture',
                'title': 'Веб-архитектура и Django',
                'description': 'Вопросы по Django ORM, HTTP-протоколу, REST API и безопасности веб-приложений.',
                'author': users['organizer_elena'],
                'time_limit_seconds': 240,
                'status': Quiz.Status.PUBLISHED,
                'max_attempts': 0,
                'questions': [
                    {
                        'order': 1,
                        'text': 'Какой метод QuerySet позволяет избежать проблемы N+1 при выборке ForeignKey?',
                        'question_type': Question.QuestionType.SINGLE,
                        'difficulty': Question.Difficulty.MEDIUM,
                        'points': 15,
                        'choices': [
                            ('select_related()', True),
                            ('only()', False),
                            ('defer()', False),
                            ('values_list()', False),
                        ],
                    },
                    {
                        'order': 2,
                        'text': 'Какие HTTP-методы по стандарту считаются идемпотентными?',
                        'question_type': Question.QuestionType.MULTIPLE,
                        'difficulty': Question.Difficulty.HARD,
                        'points': 25,
                        'choices': [
                            ('GET', True),
                            ('PUT', True),
                            ('DELETE', True),
                            ('POST', False),
                        ],
                    },
                    {
                        'order': 3,
                        'text': 'Какой код состояния HTTP означает «Ресурс успешно создан»?',
                        'question_type': Question.QuestionType.SINGLE,
                        'difficulty': Question.Difficulty.EASY,
                        'points': 10,
                        'choices': [
                            ('201 Created', True),
                            ('200 OK', False),
                            ('204 No Content', False),
                            ('302 Found', False),
                        ],
                    },
                    {
                        'order': 4,
                        'text': 'Для чего в Django используется тег {% csrf_token %} в HTML-формах?',
                        'question_type': Question.QuestionType.SINGLE,
                        'difficulty': Question.Difficulty.EASY,
                        'points': 10,
                        'choices': [
                            ('Защита от межсайтовой подделки запросов (CSRF)', True),
                            ('Шифрование пароля в базе данных', False),
                            ('Сжатие HTTP-ответа', False),
                            ('Кэширование шаблона', False),
                        ],
                    },
                ],
            },
            {
                'slug': 'sql-and-databases-draft',
                'title': 'Базы данных и SQL (Черновик)',
                'description': 'Подготовительная викторина по нормализации БД, индексам и транзакциям.',
                'author': users['organizer_ivan'],
                'time_limit_seconds': 180,
                'status': Quiz.Status.DRAFT,
                'max_attempts': 2,
                'questions': [
                    {
                        'order': 1,
                        'text': 'Какое свойство ACID гарантирует, что транзакция выполняется целиком или не выполняется вовсе?',
                        'question_type': Question.QuestionType.SINGLE,
                        'difficulty': Question.Difficulty.EASY,
                        'points': 10,
                        'choices': [
                            ('Atomicity (Атомарность)', True),
                            ('Consistency (Согласованность)', False),
                            ('Isolation (Изолированность)', False),
                            ('Durability (Долговечность)', False),
                        ],
                    },
                    {
                        'order': 2,
                        'text': 'Какой оператор SQL используется для фильтрации сгруппированных строк после GROUP BY?',
                        'question_type': Question.QuestionType.SINGLE,
                        'difficulty': Question.Difficulty.MEDIUM,
                        'points': 15,
                        'choices': [
                            ('HAVING', True),
                            ('WHERE', False),
                            ('ORDER BY', False),
                            ('DISTINCT', False),
                        ],
                    },
                ],
            },
        ]

        created_quizzes = {}
        for q_data in quizzes_data:
            quiz, _ = Quiz.objects.update_or_create(
                slug=q_data['slug'],
                defaults={
                    'title': q_data['title'],
                    'description': q_data['description'],
                    'author': q_data['author'],
                    'time_limit_seconds': q_data['time_limit_seconds'],
                    'status': q_data['status'],
                    'max_attempts': q_data['max_attempts'],
                },
            )
            for item in q_data['questions']:
                question, _ = Question.objects.update_or_create(
                    quiz=quiz,
                    order=item['order'],
                    defaults={
                        'text': item['text'],
                        'question_type': item['question_type'],
                        'difficulty': item['difficulty'],
                        'points': item['points'],
                    },
                )
                if not question.choices.exists():
                    Choice.objects.bulk_create([
                        Choice(question=question, text=c_text, is_correct=is_corr)
                        for c_text, is_corr in item['choices']
                    ])
            created_quizzes[quiz.slug] = quiz

        self.stdout.write(f'Викторин подготовлено: {len(created_quizzes)}')
        return created_quizzes

    def _create_attempts(self, users: dict[str, User], quizzes: dict[str, Quiz]):
        if QuizAttempt.objects.exists():
            self.stdout.write('Попытки прохождения уже существуют, пропускаем генерацию.')
            return

        now = timezone.now()
        py_quiz = quizzes['python-basics-and-algorithms']
        dj_quiz = quizzes['django-and-web-architecture']

        # Формат: (user, quiz, duration_sec, status, correct_question_orders)
        scenarios = [
            (users['alice'], py_quiz, 115, QuizAttempt.Status.COMPLETED, [1, 2, 3, 4, 5]),
            (users['diana'], py_quiz, 130, QuizAttempt.Status.COMPLETED, [1, 2, 3, 4]),
            (users['bob'], py_quiz, 160, QuizAttempt.Status.COMPLETED, [1, 3, 4]),
            (users['charlie'], py_quiz, 210, QuizAttempt.Status.COMPLETED, [1, 2, 3]),
            (users['evgeniy'], py_quiz, 300, QuizAttempt.Status.TIMED_OUT, [1, 3]),
            (users['diana'], dj_quiz, 90, QuizAttempt.Status.COMPLETED, [1, 2, 3, 4]),
            (users['alice'], dj_quiz, 105, QuizAttempt.Status.COMPLETED, [1, 2, 3]),
            (users['charlie'], dj_quiz, 140, QuizAttempt.Status.COMPLETED, [1, 3, 4]),
            (users['bob'], dj_quiz, 180, QuizAttempt.Status.COMPLETED, [3, 4]),
        ]

        created_count = 0
        for idx, (user, quiz, duration_sec, status, correct_orders) in enumerate(scenarios):
            started_at = now - timedelta(hours=12 - idx)
            expires_at = started_at + timedelta(seconds=quiz.time_limit_seconds)
            finished_at = started_at + timedelta(seconds=duration_sec)
            questions = list(quiz.questions.prefetch_related('choices').order_by('order'))
            max_score = sum(q.points for q in questions)

            attempt = QuizAttempt.objects.create(
                quiz=quiz,
                user=user,
                started_at=started_at,
                expires_at=expires_at,
                finished_at=finished_at,
                status=status,
                score=0,
                max_possible_score=max_score,
            )

            total_score = 0
            for question in questions:
                is_right = question.order in correct_orders
                if is_right:
                    chosen = list(question.choices.filter(is_correct=True))
                    points = question.points
                else:
                    wrong = question.choices.filter(is_correct=False).first()
                    chosen = [wrong] if wrong else []
                    points = 0

                answer = UserAnswer.objects.create(
                    attempt=attempt,
                    question=question,
                    is_correct=is_right,
                    awarded_points=points,
                )
                if chosen:
                    answer.selected_choices.set(chosen)
                total_score += points

            attempt.score = total_score
            attempt.save(update_fields=['score'])
            created_count += 1

        self.stdout.write(f'Попыток прохождения создано: {created_count}')
