from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, LogoutView
from django.shortcuts import redirect, render

from apps.accounts.forms import ProfileUpdateForm, UserLoginForm, UserRegisterForm
from apps.accounts.services import assign_user_role
from apps.quizzes.models import QuizAttempt


class CustomLoginView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = UserLoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        messages.success(self.request, f'Добро пожаловать, {form.get_user().username}!')
        return super().form_valid(form)


class CustomLogoutView(LogoutView):
    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            messages.info(request, 'Вы вышли из системы.')
        return super().dispatch(request, *args, **kwargs)


def register_view(request):
    if request.user.is_authenticated:
        return redirect('quizzes:quiz_list')

    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            role = form.cleaned_data['role']
            assign_user_role(user, role)
            login(request, user)
            messages.success(request, 'Регистрация прошла успешно! Добро пожаловать на платформу.')
            return redirect('quizzes:quiz_list')
    else:
        form = UserRegisterForm()

    return render(request, 'accounts/register.html', {'form': form})


@login_required
def profile_view(request):
    profile = request.user.profile
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Профиль обновлён.')
            return redirect('accounts:profile')
    else:
        form = ProfileUpdateForm(instance=profile)

    attempts = (
        QuizAttempt.objects.filter(user=request.user)
        .select_related('quiz')
        .order_by('-started_at')[:20]
    )
    return render(
        request,
        'accounts/profile.html',
        {
            'profile': profile,
            'form': form,
            'attempts': attempts,
        },
    )
