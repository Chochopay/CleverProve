from django.urls import path

from apps.quizzes.api import views

app_name = 'quizzes_api'

urlpatterns = [
    path('quizzes/', views.api_quiz_list_or_create, name='quiz_list_or_create'),
    path('quizzes/<slug:slug>/', views.api_quiz_detail, name='quiz_detail'),
    path('quizzes/<slug:slug>/start/', views.api_start_attempt, name='start_attempt'),
    path('quizzes/<slug:slug>/leaderboard/', views.api_quiz_leaderboard, name='quiz_leaderboard'),
    path('attempts/<int:attempt_id>/submit/', views.api_submit_attempt, name='submit_attempt'),
    path('leaderboard/', views.api_global_leaderboard, name='global_leaderboard'),
]
