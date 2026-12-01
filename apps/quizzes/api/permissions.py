from functools import wraps

from django.http import JsonResponse

from apps.quizzes.permissions import is_organizer


def api_login_required(view_func):
    """Возвращает JSON 401 вместо редиректа на страницу входа для неавторизованных запросов."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse(
                {'detail': 'Требуется аутентификация.'},
                status=401,
            )
        return view_func(request, *args, **kwargs)

    return _wrapped


def api_organizer_required(view_func):
    """Возвращает 401 для анонимов и 403 для пользователей без роли организатора/админа."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse(
                {'detail': 'Требуется аутентификация.'},
                status=401,
            )
        if not is_organizer(request.user):
            return JsonResponse(
                {'detail': 'Доступ разрешён только организаторам и администраторам.'},
                status=403,
            )
        return view_func(request, *args, **kwargs)

    return _wrapped
