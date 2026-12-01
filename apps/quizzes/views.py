from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Max
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.quizzes.forms import ChoiceInlineFormSet, QuestionForm, QuizForm
from apps.quizzes.models import Question, Quiz, QuizAttempt
from apps.quizzes.permissions import is_quiz_manager, organizer_required
from apps.quizzes.services import (
    create_quiz,
    delete_question,
    delete_quiz,
    get_global_leaderboard,
    get_organizer_quizzes,
    get_published_quizzes,
    get_quiz_leaderboard,
    save_question_with_choices,
    start_quiz_attempt,
    submit_quiz_attempt,
    update_quiz,
)


def quiz_list_view(request):
    search_query = request.GET.get('q', '').strip()
    difficulty = request.GET.get('difficulty', '').strip()
    quizzes = get_published_quizzes(search_query=search_query, difficulty_filter=difficulty)
    return render(
        request,
        'quizzes/quiz_list.html',
        {
            'quizzes': quizzes,
            'search_query': search_query,
            'difficulty': difficulty,
            'difficulty_choices': Question.Difficulty.choices,
        },
    )


def quiz_detail_view(request, slug):
    quiz = get_object_or_404(Quiz.objects.select_related('author'), slug=slug)
    if quiz.status != Quiz.Status.PUBLISHED and not is_quiz_manager(request.user, quiz):
        raise PermissionDenied('Эта викторина ещё не опубликована.')

    user_attempts = []
    if request.user.is_authenticated:
        user_attempts = QuizAttempt.objects.filter(
            quiz=quiz,
            user=request.user,
        ).order_by('-started_at')

    return render(
        request,
        'quizzes/quiz_detail.html',
        {
            'quiz': quiz,
            'questions_count': quiz.questions.count(),
            'total_points': quiz.total_points,
            'user_attempts': user_attempts,
            'can_manage': is_quiz_manager(request.user, quiz),
        },
    )


@login_required
@require_POST
def start_attempt_view(request, slug):
    quiz = get_object_or_404(Quiz, slug=slug)
    try:
        attempt, is_resumed = start_quiz_attempt(quiz, request.user)
    except ValidationError as exc:
        messages.error(request, exc.message)
        return redirect('quizzes:quiz_detail', slug=quiz.slug)

    if is_resumed:
        messages.info(request, 'Продолжаем вашу незавершённую попытку.')
    else:
        messages.success(request, 'Таймер запущен! Удачи в прохождении.')
    return redirect('quizzes:attempt_runner', attempt_id=attempt.id)


@login_required
def attempt_runner_view(request, attempt_id):
    attempt = get_object_or_404(
        QuizAttempt.objects.select_related('quiz', 'user'),
        pk=attempt_id,
    )
    if attempt.user_id != request.user.id:
        raise PermissionDenied('Вы не можете просматривать чужую попытку.')

    if attempt.status != QuizAttempt.Status.IN_PROGRESS:
        return redirect('quizzes:attempt_result', attempt_id=attempt.id)

    if request.method == 'POST':
        finished_attempt = submit_quiz_attempt(attempt.id, request.user, request.POST)
        if finished_attempt.status == QuizAttempt.Status.TIMED_OUT:
            messages.warning(
                request,
                'Время на прохождение вышло! Попытка завершена по истечении таймера.',
            )
        else:
            messages.success(request, 'Ответы приняты! Попытка успешно завершена.')
        return redirect('quizzes:attempt_result', attempt_id=finished_attempt.id)

    questions = attempt.quiz.questions.prefetch_related('choices').order_by('order', 'id')
    return render(
        request,
        'quizzes/quiz_attempt.html',
        {
            'attempt': attempt,
            'quiz': attempt.quiz,
            'questions': questions,
            'expires_at_iso': attempt.expires_at.isoformat(),
        },
    )


@login_required
def attempt_result_view(request, attempt_id):
    attempt = get_object_or_404(
        QuizAttempt.objects.select_related('quiz', 'user'),
        pk=attempt_id,
    )
    if attempt.user_id != request.user.id and not is_quiz_manager(request.user, attempt.quiz):
        raise PermissionDenied('У вас нет доступа к результатам этой попытки.')

    if attempt.status == QuizAttempt.Status.IN_PROGRESS:
        return redirect('quizzes:attempt_runner', attempt_id=attempt.id)

    answers = (
        attempt.answers.select_related('question')
        .prefetch_related('selected_choices', 'question__choices')
        .order_by('question__order')
    )
    percentage = (
        round(attempt.score * 100 / attempt.max_possible_score)
        if attempt.max_possible_score > 0
        else 0
    )
    return render(
        request,
        'quizzes/attempt_result.html',
        {
            'attempt': attempt,
            'answers': answers,
            'percentage': percentage,
        },
    )


def leaderboard_view(request, slug=None):
    search_query = request.GET.get('q', '').strip()
    published_quizzes = Quiz.objects.filter(status=Quiz.Status.PUBLISHED).order_by('title')
    selected_quiz = None
    if slug:
        selected_quiz = get_object_or_404(Quiz, slug=slug, status=Quiz.Status.PUBLISHED)
        rows = get_quiz_leaderboard(selected_quiz, search_query=search_query)
    else:
        rows = get_global_leaderboard(search_query=search_query)

    return render(
        request,
        'quizzes/leaderboard.html',
        {
            'selected_quiz': selected_quiz,
            'published_quizzes': published_quizzes,
            'rows': rows,
            'search_query': search_query,
        },
    )


# ---------------------------------------------------------------------------
# Кабинет организатора (CRUD викторин и вопросов)
# ---------------------------------------------------------------------------

@organizer_required
def organizer_quiz_list_view(request):
    search_query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()
    quizzes = get_organizer_quizzes(
        request.user,
        search_query=search_query,
        status_filter=status_filter,
    )
    return render(
        request,
        'quizzes/organizer/quiz_list.html',
        {
            'quizzes': quizzes,
            'search_query': search_query,
            'status_filter': status_filter,
            'status_choices': Quiz.Status.choices,
        },
    )


@organizer_required
def organizer_quiz_create_view(request):
    if request.method == 'POST':
        form = QuizForm(request.POST)
        if form.is_valid():
            quiz = create_quiz(request.user, form)
            messages.success(request, f'Викторина «{quiz.title}» создана! Добавьте вопросы.')
            return redirect('quizzes:organizer_quiz_manage', slug=quiz.slug)
    else:
        form = QuizForm()

    return render(
        request,
        'quizzes/organizer/quiz_form.html',
        {'form': form, 'is_edit': False},
    )


@organizer_required
def organizer_quiz_edit_view(request, slug):
    quiz = get_object_or_404(Quiz, slug=slug)
    if not is_quiz_manager(request.user, quiz):
        raise PermissionDenied('Вы не можете редактировать чужую викторину.')

    if request.method == 'POST':
        form = QuizForm(request.POST, instance=quiz)
        if form.is_valid():
            updated = update_quiz(quiz, request.user, form)
            messages.success(request, f'Викторина «{updated.title}» обновлена.')
            return redirect('quizzes:organizer_quiz_manage', slug=updated.slug)
    else:
        form = QuizForm(instance=quiz)

    return render(
        request,
        'quizzes/organizer/quiz_form.html',
        {'form': form, 'quiz': quiz, 'is_edit': True},
    )


@organizer_required
def organizer_quiz_delete_view(request, slug):
    quiz = get_object_or_404(Quiz, slug=slug)
    if not is_quiz_manager(request.user, quiz):
        raise PermissionDenied('Вы не можете удалить чужую викторину.')

    if request.method == 'POST':
        title = quiz.title
        delete_quiz(quiz, request.user)
        messages.info(request, f'Викторина «{title}» удалена.')
        return redirect('quizzes:organizer_quiz_list')

    return render(request, 'quizzes/organizer/quiz_confirm_delete.html', {'quiz': quiz})


@organizer_required
def organizer_quiz_manage_view(request, slug):
    quiz = get_object_or_404(Quiz.objects.select_related('author'), slug=slug)
    if not is_quiz_manager(request.user, quiz):
        raise PermissionDenied('Вы не можете управлять чужой викториной.')

    questions = quiz.questions.prefetch_related('choices').order_by('order', 'id')
    return render(
        request,
        'quizzes/organizer/quiz_manage.html',
        {
            'quiz': quiz,
            'questions': questions,
            'total_points': quiz.total_points,
        },
    )


@organizer_required
def organizer_question_create_view(request, slug):
    quiz = get_object_or_404(Quiz, slug=slug)
    if not is_quiz_manager(request.user, quiz):
        raise PermissionDenied('Вы не можете добавлять вопросы в чужую викторину.')

    if request.method == 'POST':
        q_form = QuestionForm(request.POST, quiz=quiz)
        q_type = request.POST.get('question_type')
        c_formset = ChoiceInlineFormSet(request.POST, question_type=q_type)
        if q_form.is_valid() and c_formset.is_valid():
            save_question_with_choices(quiz, request.user, q_form, c_formset)
            messages.success(request, 'Вопрос и варианты ответа добавлены.')
            return redirect('quizzes:organizer_quiz_manage', slug=quiz.slug)
    else:
        next_order = (quiz.questions.aggregate(m=Max('order'))['m'] or 0) + 1
        q_form = QuestionForm(quiz=quiz, initial={'order': next_order})
        c_formset = ChoiceInlineFormSet()

    return render(
        request,
        'quizzes/organizer/question_form.html',
        {
            'quiz': quiz,
            'q_form': q_form,
            'c_formset': c_formset,
            'is_edit': False,
        },
    )


@organizer_required
def organizer_question_edit_view(request, slug, question_id):
    quiz = get_object_or_404(Quiz, slug=slug)
    if not is_quiz_manager(request.user, quiz):
        raise PermissionDenied('Вы не можете редактировать вопросы чужой викторины.')

    question = get_object_or_404(Question, pk=question_id, quiz=quiz)

    if request.method == 'POST':
        q_form = QuestionForm(request.POST, instance=question, quiz=quiz)
        q_type = request.POST.get('question_type', question.question_type)
        c_formset = ChoiceInlineFormSet(
            request.POST,
            instance=question,
            question_type=q_type,
        )
        if q_form.is_valid() and c_formset.is_valid():
            save_question_with_choices(quiz, request.user, q_form, c_formset)
            messages.success(request, 'Вопрос обновлён.')
            return redirect('quizzes:organizer_quiz_manage', slug=quiz.slug)
    else:
        q_form = QuestionForm(instance=question, quiz=quiz)
        c_formset = ChoiceInlineFormSet(instance=question)

    return render(
        request,
        'quizzes/organizer/question_form.html',
        {
            'quiz': quiz,
            'question': question,
            'q_form': q_form,
            'c_formset': c_formset,
            'is_edit': True,
        },
    )


@organizer_required
def organizer_question_delete_view(request, slug, question_id):
    quiz = get_object_or_404(Quiz, slug=slug)
    if not is_quiz_manager(request.user, quiz):
        raise PermissionDenied('Вы не можете удалять вопросы чужой викторины.')

    question = get_object_or_404(Question, pk=question_id, quiz=quiz)
    if request.method == 'POST':
        delete_question(question, request.user)
        messages.info(request, 'Вопрос удалён.')
        return redirect('quizzes:organizer_quiz_manage', slug=quiz.slug)

    return render(
        request,
        'quizzes/organizer/question_confirm_delete.html',
        {'quiz': quiz, 'question': question},
    )
