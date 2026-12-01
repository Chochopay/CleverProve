from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from apps.accounts.models import UserProfile

User = get_user_model()


class BootstrapFormMixin:
    """Добавляет классы Bootstrap 5 ко всем полям формы."""

    def _apply_bootstrap_classes(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, (forms.CheckboxInput,)):
                widget.attrs.setdefault('class', 'form-check-input')
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                widget.attrs.setdefault('class', 'form-select')
            else:
                widget.attrs.setdefault('class', 'form-control')


class UserLoginForm(BootstrapFormMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap_classes()


class UserRegisterForm(BootstrapFormMixin, UserCreationForm):
    email = forms.EmailField(
        required=True,
        label='Электронная почта',
    )
    first_name = forms.CharField(
        max_length=150,
        required=False,
        label='Имя',
    )
    last_name = forms.CharField(
        max_length=150,
        required=False,
        label='Фамилия',
    )
    role = forms.ChoiceField(
        choices=[
            (UserProfile.Role.PARTICIPANT, 'Участник — прохождение викторин'),
            (UserProfile.Role.ORGANIZER, 'Организатор — создание и проведение викторин'),
        ],
        initial=UserProfile.Role.PARTICIPANT,
        label='Роль на платформе',
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'first_name', 'last_name', 'role', 'password1', 'password2')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap_classes()

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Пользователь с такой электронной почтой уже зарегистрирован.')
        return email


class ProfileUpdateForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = UserProfile
        fields = ('bio',)
        widgets = {
            'bio': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Расскажите о себе...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._apply_bootstrap_classes()
