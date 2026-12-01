from datetime import timedelta

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Quiz(models.Model):
    """Интеллектуальная викторина."""

    class Status(models.TextChoices):
        DRAFT = 'draft', 'Черновик'
        PUBLISHED = 'published', 'Опубликована'
        ARCHIVED = 'archived', 'В архиве'

    title = models.CharField(
        max_length=200,
        verbose_name='Название',
    )
    slug = models.SlugField(
        max_length=220,
        unique=True,
        verbose_name='URL-идентификатор',
    )
    description = models.TextField(
        blank=True,
        verbose_name='Описание',
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='created_quizzes',
        verbose_name='Автор',
    )
    time_limit_seconds = models.PositiveIntegerField(
        default=300,
        validators=[MinValueValidator(10)],
        verbose_name='Лимит времени (сек.)',
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
        verbose_name='Статус',
    )
    max_attempts = models.PositiveSmallIntegerField(
        default=0,
        verbose_name='Максимум попыток (0 — без ограничений)',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата создания',
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Дата обновления',
    )

    class Meta:
        verbose_name = 'Викторина'
        verbose_name_plural = 'Викторины'
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.title} ({self.get_status_display()})'

    @property
    def total_points(self) -> int:
        return self.questions.aggregate(total=models.Sum('points'))['total'] or 0


class Question(models.Model):
    """Вопрос в рамках викторины."""

    class QuestionType(models.TextChoices):
        SINGLE = 'single', 'Один вариант'
        MULTIPLE = 'multiple', 'Несколько вариантов'

    class Difficulty(models.TextChoices):
        EASY = 'easy', 'Лёгкий'
        MEDIUM = 'medium', 'Средний'
        HARD = 'hard', 'Сложный'

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name='questions',
        verbose_name='Викторина',
    )
    text = models.TextField(
        verbose_name='Текст вопроса',
    )
    question_type = models.CharField(
        max_length=20,
        choices=QuestionType.choices,
        default=QuestionType.SINGLE,
        verbose_name='Тип вопроса',
    )
    difficulty = models.CharField(
        max_length=10,
        choices=Difficulty.choices,
        default=Difficulty.MEDIUM,
        verbose_name='Сложность',
    )
    points = models.PositiveIntegerField(
        default=10,
        validators=[MinValueValidator(1)],
        verbose_name='Баллы',
    )
    order = models.PositiveIntegerField(
        default=1,
        verbose_name='Порядок',
    )

    class Meta:
        verbose_name = 'Вопрос'
        verbose_name_plural = 'Вопросы'
        ordering = ['quiz', 'order', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['quiz', 'order'],
                name='unique_question_order_per_quiz',
            ),
        ]

    def __str__(self) -> str:
        short = self.text[:60] + ('...' if len(self.text) > 60 else '')
        return f'[{self.quiz.title}] #{self.order}: {short}'


class Choice(models.Model):
    """Вариант ответа на вопрос."""

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='choices',
        verbose_name='Вопрос',
    )
    text = models.CharField(
        max_length=300,
        verbose_name='Текст варианта',
    )
    is_correct = models.BooleanField(
        default=False,
        verbose_name='Правильный ответ',
    )

    class Meta:
        verbose_name = 'Вариант ответа'
        verbose_name_plural = 'Варианты ответа'
        ordering = ['id']

    def __str__(self) -> str:
        mark = '✓' if self.is_correct else '✗'
        return f'{mark} {self.text}'


class QuizAttempt(models.Model):
    """Попытка прохождения викторины пользователем."""

    class Status(models.TextChoices):
        IN_PROGRESS = 'in_progress', 'В процессе'
        COMPLETED = 'completed', 'Завершена'
        TIMED_OUT = 'timed_out', 'Время вышло'

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name='attempts',
        verbose_name='Викторина',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='quiz_attempts',
        verbose_name='Участник',
    )
    started_at = models.DateTimeField(
        default=timezone.now,
        verbose_name='Время старта',
    )
    expires_at = models.DateTimeField(
        verbose_name='Срок окончания',
    )
    finished_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Время завершения',
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
        db_index=True,
        verbose_name='Статус',
    )
    score = models.PositiveIntegerField(
        default=0,
        verbose_name='Набранные баллы',
    )
    max_possible_score = models.PositiveIntegerField(
        default=0,
        verbose_name='Максимум баллов',
    )

    class Meta:
        verbose_name = 'Попытка прохождения'
        verbose_name_plural = 'Попытки прохождения'
        ordering = ['-started_at']
        indexes = [
            models.Index(fields=['quiz', 'status', '-score']),
            models.Index(fields=['user', 'quiz']),
        ]

    def __str__(self) -> str:
        return (
            f'{self.user.username} — {self.quiz.title} '
            f'({self.score}/{self.max_possible_score})'
        )

    def save(self, *args, **kwargs):
        if not self.expires_at and self.quiz_id:
            self.expires_at = self.started_at + timedelta(
                seconds=self.quiz.time_limit_seconds
            )
        super().save(*args, **kwargs)

    @property
    def duration_seconds(self) -> int | None:
        if not self.finished_at:
            return None
        return max(0, int((self.finished_at - self.started_at).total_seconds()))


class UserAnswer(models.Model):
    """Ответ участника на конкретный вопрос в рамках попытки."""

    attempt = models.ForeignKey(
        QuizAttempt,
        on_delete=models.CASCADE,
        related_name='answers',
        verbose_name='Попытка',
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='user_answers',
        verbose_name='Вопрос',
    )
    selected_choices = models.ManyToManyField(
        Choice,
        blank=True,
        related_name='user_answers',
        verbose_name='Выбранные варианты',
    )
    is_correct = models.BooleanField(
        default=False,
        verbose_name='Верно',
    )
    awarded_points = models.PositiveIntegerField(
        default=0,
        verbose_name='Начисленные баллы',
    )
    answered_at = models.DateTimeField(
        auto_now=True,
        verbose_name='Время ответа',
    )

    class Meta:
        verbose_name = 'Ответ участника'
        verbose_name_plural = 'Ответы участников'
        ordering = ['attempt', 'question__order']
        constraints = [
            models.UniqueConstraint(
                fields=['attempt', 'question'],
                name='unique_answer_per_question_in_attempt',
            ),
        ]

    def __str__(self) -> str:
        return f'Попытка #{self.attempt_id} — Вопрос #{self.question.order}'
