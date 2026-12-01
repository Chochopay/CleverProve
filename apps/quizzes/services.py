from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.utils.text import slugify

from apps.quizzes.models import Question, Quiz, QuizAttempt, UserAnswer
from apps.quizzes.permissions import is_organizer, is_quiz_manager

_CYRILLIC_MAP = {
    'а': 'a', 'б': 'b', 'в': 'v', 'г': 'g', 'д': 'd', 'е': 'e', 'ё': 'yo',
    'ж': 'zh', 'з': 'z', 'и': 'i', 'й': 'y', 'к': 'k', 'л': 'l', 'м': 'm',
    'н': 'n', 'о': 'o', 'п': 'p', 'р': 'r', 'с': 's', 'т': 't', 'у': 'u',
    'ф': 'f', 'х': 'kh', 'ц': 'ts', 'ч': 'ch', 'ш': 'sh', 'щ': 'shch',
    'ъ': '', 'ы': 'y', 'ь': '', 'э': 'e', 'ю': 'yu', 'я': 'ya',
}


def _transliterate(text: str) -> str:
    return ''.join(_CYRILLIC_MAP.get(ch, ch) for ch in text.lower())


def generate_unique_slug(title: str, exclude_pk: int | None = None) -> str:
    """Генерирует уникальный slug на основе названия викторины."""
    base_slug = slugify(_transliterate(title)) or 'quiz'
    slug = base_slug
    counter = 1
    qs = Quiz.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(slug=slug).exists():
        slug = f'{base_slug}-{counter}'
        counter += 1
    return slug


# ---------------------------------------------------------------------------
# Фильтрация и поиск викторин
# ---------------------------------------------------------------------------

def get_published_quizzes(search_query: str = '', difficulty_filter: str = ''):
    """Возвращает опубликованные викторины с подсчётом вопросов и баллов."""
    qs = (
        Quiz.objects.filter(status=Quiz.Status.PUBLISHED)
        .select_related('author')
        .annotate(
            questions_count=Count('questions', distinct=True),
            total_points_sum=Sum('questions__points'),
        )
        .order_by('-created_at')
    )
    if search_query:
        qs = qs.filter(
            Q(title__icontains=search_query)
            | Q(description__icontains=search_query)
            | Q(author__username__icontains=search_query)
        )
    if difficulty_filter:
        qs = qs.filter(questions__difficulty=difficulty_filter).distinct()
    return qs


def get_organizer_quizzes(user, search_query: str = '', status_filter: str = ''):
    """Возвращает викторины организатора (или все для администратора)."""
    if not is_organizer(user):
        raise PermissionDenied('Доступ разрешён только организаторам и администраторам.')

    if user.profile.is_admin_role:
        qs = Quiz.objects.all()
    else:
        qs = Quiz.objects.filter(author=user)

    qs = qs.select_related('author').annotate(
        questions_count=Count('questions', distinct=True),
        attempts_count=Count('attempts', distinct=True),
    )
    if search_query:
        qs = qs.filter(Q(title__icontains=search_query) | Q(description__icontains=search_query))
    if status_filter:
        qs = qs.filter(status=status_filter)
    return qs.order_by('-created_at')


# ---------------------------------------------------------------------------
# CRUD для викторин, вопросов и вариантов ответа
# ---------------------------------------------------------------------------

def create_quiz(author, form) -> Quiz:
    if not is_organizer(author):
        raise PermissionDenied('Создавать викторины могут только организаторы и администраторы.')
    quiz = form.save(commit=False)
    quiz.author = author
    if not quiz.slug:
        quiz.slug = generate_unique_slug(quiz.title)
    quiz.save()
    return quiz


def update_quiz(quiz: Quiz, user, form) -> Quiz:
    if not is_quiz_manager(user, quiz):
        raise PermissionDenied('Вы не можете редактировать чужую викторину.')
    updated = form.save(commit=False)
    if not updated.slug:
        updated.slug = generate_unique_slug(updated.title, exclude_pk=quiz.pk)
    updated.save()
    return updated


def delete_quiz(quiz: Quiz, user) -> None:
    if not is_quiz_manager(user, quiz):
        raise PermissionDenied('Вы не можете удалить чужую викторину.')
    quiz.delete()


@transaction.atomic
def save_question_with_choices(quiz: Quiz, user, question_form, choice_formset) -> Question:
    if not is_quiz_manager(user, quiz):
        raise PermissionDenied('Вы не можете изменять вопросы чужой викторины.')
    question = question_form.save(commit=False)
    question.quiz = quiz
    question.save()

    choices = choice_formset.save(commit=False)
    for deleted_obj in choice_formset.deleted_objects:
        deleted_obj.delete()
    for choice in choices:
        choice.question = question
        choice.save()
    return question


def delete_question(question: Question, user) -> None:
    if not is_quiz_manager(user, question.quiz):
        raise PermissionDenied('Вы не можете удалять вопросы чужой викторины.')
    question.delete()


# ---------------------------------------------------------------------------
# Прохождение викторины, серверный таймер и подсчёт баллов
# ---------------------------------------------------------------------------

def _finalize_expired_attempts(quiz: Quiz, user) -> None:
    """Переводит истёкшие активные попытки пользователя в статус TIMED_OUT."""
    now = timezone.now()
    expired = QuizAttempt.objects.filter(
        quiz=quiz,
        user=user,
        status=QuizAttempt.Status.IN_PROGRESS,
        expires_at__lt=now,
    )
    for attempt in expired:
        attempt.status = QuizAttempt.Status.TIMED_OUT
        attempt.finished_at = attempt.expires_at
        attempt.score = attempt.answers.aggregate(total=Sum('awarded_points'))['total'] or 0
        attempt.save(update_fields=['status', 'finished_at', 'score'])


@transaction.atomic
def start_quiz_attempt(quiz: Quiz, user) -> tuple[QuizAttempt, bool]:
    """
    Запускает новую попытку прохождения или возвращает активную незавершённую.
    Возвращает кортеж (attempt, is_resumed).
    """
    if quiz.status != Quiz.Status.PUBLISHED and not is_quiz_manager(user, quiz):
        raise ValidationError('Эта викторина сейчас недоступна для прохождения.')

    questions = list(quiz.questions.all())
    if not questions:
        raise ValidationError('В викторине пока нет ни одного вопроса.')

    _finalize_expired_attempts(quiz, user)

    active_attempt = (
        QuizAttempt.objects.filter(
            quiz=quiz,
            user=user,
            status=QuizAttempt.Status.IN_PROGRESS,
        )
        .order_by('-started_at')
        .first()
    )
    if active_attempt:
        return active_attempt, True

    if quiz.max_attempts > 0:
        used_attempts = QuizAttempt.objects.filter(quiz=quiz, user=user).count()
        if used_attempts >= quiz.max_attempts:
            raise ValidationError(
                f'Вы уже использовали все доступные попытки ({quiz.max_attempts}) для этой викторины.'
            )

    now = timezone.now()
    max_possible = sum(q.points for q in questions)
    attempt = QuizAttempt.objects.create(
        quiz=quiz,
        user=user,
        started_at=now,
        expires_at=now + timedelta(seconds=quiz.time_limit_seconds),
        max_possible_score=max_possible,
    )
    return attempt, False


@transaction.atomic
def submit_quiz_attempt(attempt_id: int, user, post_data) -> QuizAttempt:
    """
    Проверяет серверное время, сохраняет ответы и рассчитывает итоговые баллы.
    Повторная отправка или отправка после истечения таймера не позволяет накрутить баллы.
    """
    attempt = (
        QuizAttempt.objects.select_for_update()
        .select_related('quiz')
        .get(pk=attempt_id)
    )
    if attempt.user_id != user.id:
        raise PermissionDenied('Вы не можете отправлять ответы за другого пользователя.')

    if attempt.status != QuizAttempt.Status.IN_PROGRESS:
        return attempt

    now = timezone.now()
    grace_period = timedelta(seconds=2)
    if now > attempt.expires_at + grace_period:
        attempt.status = QuizAttempt.Status.TIMED_OUT
        attempt.finished_at = attempt.expires_at
        attempt.score = attempt.answers.aggregate(total=Sum('awarded_points'))['total'] or 0
        attempt.save(update_fields=['status', 'finished_at', 'score'])
        return attempt

    questions = list(
        attempt.quiz.questions.prefetch_related('choices').order_by('order', 'id')
    )
    total_score = 0

    for question in questions:
        raw_ids = post_data.getlist(f'question_{question.id}')
        valid_choices_map = {c.id: c for c in question.choices.all()}
        selected_ids: set[int] = set()
        for raw_id in raw_ids:
            try:
                cid = int(raw_id)
            except (TypeError, ValueError):
                continue
            if cid in valid_choices_map:
                selected_ids.add(cid)

        correct_ids = {c.id for c in valid_choices_map.values() if c.is_correct}

        if question.question_type == Question.QuestionType.SINGLE:
            is_correct = len(selected_ids) == 1 and selected_ids == correct_ids
        else:
            is_correct = bool(correct_ids) and selected_ids == correct_ids

        awarded_points = question.points if is_correct else 0
        total_score += awarded_points

        user_answer, _ = UserAnswer.objects.update_or_create(
            attempt=attempt,
            question=question,
            defaults={
                'is_correct': is_correct,
                'awarded_points': awarded_points,
            },
        )
        user_answer.selected_choices.set(
            [valid_choices_map[cid] for cid in selected_ids]
        )

    attempt.score = total_score
    attempt.status = QuizAttempt.Status.COMPLETED
    attempt.finished_at = now
    attempt.save(update_fields=['score', 'status', 'finished_at'])
    return attempt


# ---------------------------------------------------------------------------
# Формирование рейтинга (Leaderboard)
# ---------------------------------------------------------------------------

def get_quiz_leaderboard(quiz: Quiz, search_query: str = '') -> list[dict]:
    """Рейтинг по конкретной викторине: лучший результат каждого участника."""
    attempts = (
        QuizAttempt.objects.filter(
            quiz=quiz,
            status__in=[QuizAttempt.Status.COMPLETED, QuizAttempt.Status.TIMED_OUT],
        )
        .select_related('user')
        .order_by('user_id', '-score', 'finished_at')
    )

    best_by_user: dict[int, dict] = {}
    for att in attempts:
        duration = att.duration_seconds if att.duration_seconds is not None else quiz.time_limit_seconds
        candidate = {
            'user': att.user,
            'username': att.user.username,
            'score': att.score,
            'max_possible_score': att.max_possible_score,
            'duration_seconds': duration,
            'finished_at': att.finished_at,
            'status_display': att.get_status_display(),
        }
        prev = best_by_user.get(att.user_id)
        if prev is None:
            best_by_user[att.user_id] = candidate
        else:
            if (candidate['score'], -candidate['duration_seconds']) > (
                prev['score'],
                -prev['duration_seconds'],
            ):
                best_by_user[att.user_id] = candidate

    rows = sorted(
        best_by_user.values(),
        key=lambda r: (-r['score'], r['duration_seconds'], r['username'].lower()),
    )
    if search_query:
        q_lower = search_query.strip().lower()
        rows = [r for r in rows if q_lower in r['username'].lower()]

    for idx, row in enumerate(rows, start=1):
        row['rank'] = idx
    return rows


def get_global_leaderboard(search_query: str = '') -> list[dict]:
    """Глобальный рейтинг по сумме лучших результатов в опубликованных викторинах."""
    attempts = (
        QuizAttempt.objects.filter(
            quiz__status=Quiz.Status.PUBLISHED,
            status__in=[QuizAttempt.Status.COMPLETED, QuizAttempt.Status.TIMED_OUT],
        )
        .select_related('user', 'quiz')
    )

    best_per_user_quiz: dict[tuple[int, int], tuple[int, int, object]] = {}
    for att in attempts:
        key = (att.user_id, att.quiz_id)
        duration = att.duration_seconds if att.duration_seconds is not None else att.quiz.time_limit_seconds
        prev = best_per_user_quiz.get(key)
        if prev is None or (att.score, -duration) > (prev[0], -prev[1]):
            best_per_user_quiz[key] = (att.score, duration, att.user)

    aggregated: dict[int, dict] = {}
    for (user_id, _quiz_id), (score, duration, user_obj) in best_per_user_quiz.items():
        if user_id not in aggregated:
            aggregated[user_id] = {
                'user': user_obj,
                'username': user_obj.username,
                'total_score': 0,
                'quizzes_completed': 0,
                'total_duration': 0,
            }
        aggregated[user_id]['total_score'] += score
        aggregated[user_id]['quizzes_completed'] += 1
        aggregated[user_id]['total_duration'] += duration

    rows = sorted(
        aggregated.values(),
        key=lambda r: (-r['total_score'], r['total_duration'], r['username'].lower()),
    )
    if search_query:
        q_lower = search_query.strip().lower()
        rows = [r for r in rows if q_lower in r['username'].lower()]

    for idx, row in enumerate(rows, start=1):
        row['rank'] = idx
    return rows
