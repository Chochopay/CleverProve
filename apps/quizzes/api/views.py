import json

from django.core.exceptions import PermissionDenied, ValidationError
from django.http import JsonResponse, QueryDict
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.quizzes.api.permissions import api_login_required, api_organizer_required
from apps.quizzes.api.serializers import (
    serialize_attempt_result,
    serialize_attempt_start,
    serialize_leaderboard_row,
    serialize_quiz_detail,
    serialize_quiz_summary,
)
from apps.quizzes.forms import QuizForm
from apps.quizzes.models import Quiz, QuizAttempt
from apps.quizzes.permissions import is_quiz_manager
from apps.quizzes.services import (
    create_quiz,
    get_global_leaderboard,
    get_published_quizzes,
    get_quiz_leaderboard,
    start_quiz_attempt,
    submit_quiz_attempt,
)


def _parse_json_body(request) -> tuple[dict | None, JsonResponse | None]:
    if not request.body:
        return {}, None
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None, JsonResponse({'detail': 'Некорректный формат JSON.'}, status=400)
    if not isinstance(data, dict):
        return None, JsonResponse({'detail': 'Ожидается JSON-объект.'}, status=400)
    return data, None


@require_http_methods(['GET', 'POST'])
def api_quiz_list_or_create(request):
    """
    GET  /api/v1/quizzes/ — список опубликованных викторин с фильтрацией (?q=, ?difficulty=).
    POST /api/v1/quizzes/ — создание новой викторины (только организатор/администратор).
    """
    if request.method == 'GET':
        search_query = request.GET.get('q', '').strip()
        difficulty = request.GET.get('difficulty', '').strip()
        quizzes = get_published_quizzes(search_query=search_query, difficulty_filter=difficulty)
        results = [serialize_quiz_summary(q) for q in quizzes]
        return JsonResponse({'count': len(results), 'results': results}, status=200)

    return _handle_quiz_create(request)


@api_organizer_required
def _handle_quiz_create(request):
    payload, err = _parse_json_body(request)
    if err:
        return err

    form = QuizForm(data=payload)
    if not form.is_valid():
        return JsonResponse({'detail': 'Ошибка валидации.', 'errors': form.errors}, status=400)

    quiz = create_quiz(request.user, form)
    return JsonResponse(serialize_quiz_summary(quiz), status=201)


@require_GET
def api_quiz_detail(request, slug):
    """
    GET /api/v1/quizzes/<slug>/ — детали викторины с вопросами без утечки правильных ответов.
    """
    quiz = get_object_or_404(Quiz.objects.select_related('author'), slug=slug)
    if quiz.status != Quiz.Status.PUBLISHED:
        if not request.user.is_authenticated:
            return JsonResponse({'detail': 'Требуется аутентификация.'}, status=401)
        if not is_quiz_manager(request.user, quiz):
            return JsonResponse({'detail': 'Эта викторина недоступна.'}, status=403)

    return JsonResponse(serialize_quiz_detail(quiz), status=200)


@require_POST
@api_login_required
def api_start_attempt(request, slug):
    """
    POST /api/v1/quizzes/<slug>/start/ — старт попытки с серверным таймером.
    """
    quiz = get_object_or_404(Quiz, slug=slug)
    try:
        attempt, is_resumed = start_quiz_attempt(quiz, request.user)
    except ValidationError as exc:
        return JsonResponse({'detail': exc.message}, status=400)

    status_code = 200 if is_resumed else 201
    return JsonResponse(serialize_attempt_start(attempt, is_resumed), status=status_code)


@require_POST
@api_login_required
def api_submit_attempt(request, attempt_id):
    """
    POST /api/v1/attempts/<attempt_id>/submit/ — отправка ответов и подсчёт баллов на сервере.
    Формат тела: {"answers": {"<question_id>": [<choice_id>, ...]}}
    """
    payload, err = _parse_json_body(request)
    if err:
        return err

    attempt = get_object_or_404(QuizAttempt, pk=attempt_id)
    if attempt.user_id != request.user.id:
        return JsonResponse({'detail': 'Вы не можете отправлять чужую попытку.'}, status=403)

    raw_answers = payload.get('answers', {})
    if not isinstance(raw_answers, dict):
        return JsonResponse({'detail': 'Поле answers должно быть объектом.'}, status=400)

    qd = QueryDict('', mutable=True)
    for q_id, choice_ids in raw_answers.items():
        if isinstance(choice_ids, list):
            qd.setlist(f'question_{q_id}', [str(cid) for cid in choice_ids])
        elif choice_ids is not None:
            qd.setlist(f'question_{q_id}', [str(choice_ids)])

    try:
        finished = submit_quiz_attempt(attempt.id, request.user, qd)
    except PermissionDenied as exc:
        return JsonResponse({'detail': str(exc)}, status=403)

    return JsonResponse(serialize_attempt_result(finished), status=200)


@require_GET
def api_quiz_leaderboard(request, slug):
    """
    GET /api/v1/quizzes/<slug>/leaderboard/ — рейтинг по конкретной викторине.
    """
    quiz = get_object_or_404(Quiz, slug=slug, status=Quiz.Status.PUBLISHED)
    search_query = request.GET.get('q', '').strip()
    rows = get_quiz_leaderboard(quiz, search_query=search_query)
    return JsonResponse(
        {
            'quiz': quiz.slug,
            'title': quiz.title,
            'results': [serialize_leaderboard_row(r, is_quiz=True) for r in rows],
        },
        status=200,
    )


@require_GET
def api_global_leaderboard(request):
    """
    GET /api/v1/leaderboard/ — глобальный рейтинг участников платформы.
    """
    search_query = request.GET.get('q', '').strip()
    rows = get_global_leaderboard(search_query=search_query)
    return JsonResponse(
        {
            'results': [serialize_leaderboard_row(r, is_quiz=False) for r in rows],
        },
        status=200,
    )
