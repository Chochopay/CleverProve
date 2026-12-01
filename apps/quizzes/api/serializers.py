from django.utils import timezone


def serialize_quiz_summary(quiz) -> dict:
    questions_count = getattr(quiz, 'questions_count', None)
    if questions_count is None:
        questions_count = quiz.questions.count()

    total_points = getattr(quiz, 'total_points_sum', None)
    if total_points is None:
        total_points = quiz.total_points

    return {
        'id': quiz.id,
        'title': quiz.title,
        'slug': quiz.slug,
        'description': quiz.description,
        'author': quiz.author.username,
        'status': quiz.status,
        'time_limit_seconds': quiz.time_limit_seconds,
        'max_attempts': quiz.max_attempts,
        'questions_count': questions_count,
        'total_points': total_points or 0,
        'created_at': quiz.created_at.isoformat(),
    }


def serialize_question_public(question) -> dict:
    """Сериализует вопрос и варианты ответа БЕЗ поля is_correct (защита от утечки)."""
    return {
        'id': question.id,
        'order': question.order,
        'text': question.text,
        'question_type': question.question_type,
        'difficulty': question.difficulty,
        'points': question.points,
        'choices': [
            {
                'id': choice.id,
                'text': choice.text,
            }
            for choice in question.choices.all()
        ],
    }


def serialize_quiz_detail(quiz) -> dict:
    data = serialize_quiz_summary(quiz)
    questions = quiz.questions.prefetch_related('choices').order_by('order', 'id')
    data['questions'] = [serialize_question_public(q) for q in questions]
    return data


def serialize_attempt_start(attempt, is_resumed: bool) -> dict:
    remaining = max(0, int((attempt.expires_at - timezone.now()).total_seconds()))
    questions = attempt.quiz.questions.prefetch_related('choices').order_by('order', 'id')
    return {
        'attempt_id': attempt.id,
        'quiz_slug': attempt.quiz.slug,
        'is_resumed': is_resumed,
        'status': attempt.status,
        'started_at': attempt.started_at.isoformat(),
        'expires_at': attempt.expires_at.isoformat(),
        'remaining_seconds': remaining,
        'max_possible_score': attempt.max_possible_score,
        'questions': [serialize_question_public(q) for q in questions],
    }


def serialize_attempt_result(attempt) -> dict:
    return {
        'attempt_id': attempt.id,
        'quiz_slug': attempt.quiz.slug,
        'user': attempt.user.username,
        'status': attempt.status,
        'score': attempt.score,
        'max_possible_score': attempt.max_possible_score,
        'duration_seconds': attempt.duration_seconds,
        'started_at': attempt.started_at.isoformat(),
        'finished_at': attempt.finished_at.isoformat() if attempt.finished_at else None,
    }


def serialize_leaderboard_row(row: dict, is_quiz: bool = False) -> dict:
    if is_quiz:
        return {
            'rank': row['rank'],
            'username': row['username'],
            'score': row['score'],
            'max_possible_score': row['max_possible_score'],
            'duration_seconds': row['duration_seconds'],
            'status': row['status_display'],
        }
    return {
        'rank': row['rank'],
        'username': row['username'],
        'total_score': row['total_score'],
        'quizzes_completed': row['quizzes_completed'],
        'total_duration_seconds': row['total_duration'],
    }
