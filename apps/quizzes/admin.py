from django.contrib import admin

from apps.quizzes.models import Choice, Question, Quiz, QuizAttempt, UserAnswer


class ChoiceInline(admin.TabularInline):
    model = Choice
    extra = 2
    min_num = 2
    fields = ('text', 'is_correct')


class QuestionInline(admin.TabularInline):
    model = Question
    extra = 1
    fields = ('order', 'text', 'question_type', 'difficulty', 'points')
    show_change_link = True
    ordering = ('order',)


class UserAnswerInline(admin.TabularInline):
    model = UserAnswer
    extra = 0
    fields = ('question', 'is_correct', 'awarded_points', 'answered_at')
    readonly_fields = ('question', 'is_correct', 'awarded_points', 'answered_at')
    can_delete = False


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'author',
        'status',
        'time_limit_seconds',
        'max_attempts',
        'questions_count',
        'created_at',
    )
    list_filter = ('status', 'created_at', 'author')
    search_fields = ('title', 'description', 'slug', 'author__username')
    prepopulated_fields = {'slug': ('title',)}
    readonly_fields = ('created_at', 'updated_at')
    inlines = (QuestionInline,)

    @admin.display(description='Вопросов')
    def questions_count(self, obj):
        return obj.questions.count()


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = (
        'short_text',
        'quiz',
        'order',
        'question_type',
        'difficulty',
        'points',
        'choices_count',
    )
    list_filter = ('quiz', 'question_type', 'difficulty')
    search_fields = ('text', 'quiz__title')
    ordering = ('quiz', 'order')
    inlines = (ChoiceInline,)

    @admin.display(description='Текст вопроса')
    def short_text(self, obj):
        return obj.text[:70] + ('...' if len(obj.text) > 70 else '')

    @admin.display(description='Вариантов')
    def choices_count(self, obj):
        return obj.choices.count()


@admin.register(Choice)
class ChoiceAdmin(admin.ModelAdmin):
    list_display = ('text', 'question', 'is_correct')
    list_filter = ('is_correct', 'question__quiz')
    search_fields = ('text', 'question__text')


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = (
        'user',
        'quiz',
        'status',
        'score',
        'max_possible_score',
        'duration_display',
        'started_at',
        'finished_at',
    )
    list_filter = ('status', 'quiz', 'started_at')
    search_fields = ('user__username', 'quiz__title')
    readonly_fields = ('started_at',)
    inlines = (UserAnswerInline,)

    @admin.display(description='Длительность (сек.)')
    def duration_display(self, obj):
        duration = obj.duration_seconds
        return f'{duration} с' if duration is not None else '—'


@admin.register(UserAnswer)
class UserAnswerAdmin(admin.ModelAdmin):
    list_display = ('attempt', 'question', 'is_correct', 'awarded_points', 'answered_at')
    list_filter = ('is_correct', 'attempt__quiz')
    search_fields = ('attempt__user__username', 'question__text')
    readonly_fields = ('answered_at',)
