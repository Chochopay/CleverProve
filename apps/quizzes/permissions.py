from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def is_organizer(user) -> bool:
    return (
        user.is_authenticated
        and hasattr(user, 'profile')
        and user.profile.is_organizer
    )


def is_quiz_manager(user, quiz) -> bool:
    if not user.is_authenticated or not hasattr(user, 'profile'):
        return False
    return quiz.author_id == user.id or user.profile.is_admin_role


def organizer_required(view_func):
    """Декоратор: доступ разрешён только организаторам и администраторам."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not is_organizer(request.user):
            raise PermissionDenied('Доступ разрешён только организаторам и администраторам.')
        return view_func(request, *args, **kwargs)

    return _wrapped
