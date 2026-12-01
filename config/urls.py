from django.contrib import admin
from django.shortcuts import render
from django.urls import include, path

admin.site.site_header = 'Платформа интеллектуальных викторин — Администрирование'
admin.site.site_title = 'CleverProve Admin'
admin.site.index_title = 'Управление платформой'


def custom_permission_denied_view(request, exception=None):
    return render(request, '403.html', status=403)


def custom_page_not_found_view(request, exception=None):
    return render(request, '404.html', status=404)


handler403 = custom_permission_denied_view
handler404 = custom_page_not_found_view

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('apps.accounts.urls')),
    path('api/v1/', include('apps.quizzes.api.urls')),
    path('', include('apps.quizzes.urls')),
]
