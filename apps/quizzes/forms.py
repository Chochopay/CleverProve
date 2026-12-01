from django import forms
from django.forms import BaseInlineFormSet, inlineformset_factory

from apps.accounts.forms import BootstrapFormMixin
from apps.quizzes.models import Choice, Question, Quiz


class QuizForm(BootstrapFormMixin, forms.ModelForm):
    slug = forms.SlugField(
        required=False,
        label='URL-идентификатор (необязательно)',
        help_text='Оставьте пустым для автоматической генерации из названия.',
    )

    class Meta:
        model = Quiz
        fields = (
            'title',
            'slug',
            'description',
            'time_limit_seconds',
            'status',
            'max_attempts',
        )
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap_classes()

    def clean_time_limit_seconds(self):
        seconds = self.cleaned_data.get('time_limit_seconds')
        if seconds is None or seconds < 10:
            raise forms.ValidationError(
                'Лимит времени должен быть не менее 10 секунд (нельзя указать 0 или отрицательное значение).'
            )
        return seconds

    def clean_slug(self):
        slug = self.cleaned_data.get('slug', '').strip()
        if slug:
            qs = Quiz.objects.filter(slug=slug)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError('Викторина с таким URL-идентификатором уже существует.')
        return slug


class QuestionForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Question
        fields = ('order', 'text', 'question_type', 'difficulty', 'points')
        widgets = {
            'text': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, quiz=None, **kwargs):
        self.quiz = quiz
        super().__init__(*args, **kwargs)
        self._apply_bootstrap_classes()

    def clean_points(self):
        points = self.cleaned_data.get('points')
        if points is None or points < 1:
            raise forms.ValidationError('Количество баллов за вопрос должно быть не меньше 1.')
        return points

    def clean_order(self):
        order = self.cleaned_data.get('order')
        if order is None or order < 1:
            raise forms.ValidationError('Порядковый номер вопроса должен быть не меньше 1.')
        if self.quiz is not None:
            qs = Question.objects.filter(quiz=self.quiz, order=order)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise forms.ValidationError(
                    f'Вопрос с порядковым номером {order} уже существует в этой викторине.'
                )
        return order


class ChoiceForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Choice
        fields = ('text', 'is_correct')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap_classes()


class ChoiceBaseInlineFormSet(BaseInlineFormSet):
    """Валидирует наличие минимум двух вариантов и хотя бы одного правильного ответа."""

    def __init__(self, *args, question_type: str | None = None, **kwargs):
        self.question_type = question_type
        super().__init__(*args, **kwargs)

    def clean(self):
        super().clean()
        if any(self.errors):
            return

        valid_choices = []
        correct_count = 0

        for form in self.forms:
            if not form.cleaned_data:
                continue
            if form.cleaned_data.get('DELETE'):
                continue
            text = (form.cleaned_data.get('text') or '').strip()
            if not text:
                continue
            valid_choices.append(form)
            if form.cleaned_data.get('is_correct'):
                correct_count += 1

        if len(valid_choices) < 2:
            raise forms.ValidationError('У вопроса должно быть минимум 2 варианта ответа.')

        if correct_count == 0:
            raise forms.ValidationError('Нельзя сохранить вопрос без правильного варианта ответа.')

        q_type = self.question_type or getattr(self.instance, 'question_type', None)
        if q_type == Question.QuestionType.SINGLE and correct_count != 1:
            raise forms.ValidationError(
                'Для вопроса с типом «Один вариант» должен быть отмечен ровно 1 правильный ответ.'
            )


ChoiceInlineFormSet = inlineformset_factory(
    Question,
    Choice,
    form=ChoiceForm,
    formset=ChoiceBaseInlineFormSet,
    extra=4,
    max_num=8,
    can_delete=True,
)
