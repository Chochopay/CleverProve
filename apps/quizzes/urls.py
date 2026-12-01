from django.urls import path

from apps.quizzes import views

app_name = 'quizzes'

urlpatterns = [
    path('', views.quiz_list_view, name='quiz_list'),
    path('leaderboard/', views.leaderboard_view, name='global_leaderboard'),
    path('quizzes/<slug:slug>/', views.quiz_detail_view, name='quiz_detail'),
    path('quizzes/<slug:slug>/start/', views.start_attempt_view, name='start_attempt'),
    path('quizzes/<slug:slug>/leaderboard/', views.leaderboard_view, name='quiz_leaderboard'),
    path('attempts/<int:attempt_id>/', views.attempt_runner_view, name='attempt_runner'),
    path('attempts/<int:attempt_id>/result/', views.attempt_result_view, name='attempt_result'),
    # Кабинет организатора
    path('organizer/quizzes/', views.organizer_quiz_list_view, name='organizer_quiz_list'),
    path('organizer/quizzes/create/', views.organizer_quiz_create_view, name='organizer_quiz_create'),
    path('organizer/quizzes/<slug:slug>/manage/', views.organizer_quiz_manage_view, name='organizer_quiz_manage'),
    path('organizer/quizzes/<slug:slug>/edit/', views.organizer_quiz_edit_view, name='organizer_quiz_edit'),
    path('organizer/quizzes/<slug:slug>/delete/', views.organizer_quiz_delete_view, name='organizer_quiz_delete'),
    path('organizer/quizzes/<slug:slug>/questions/create/', views.organizer_question_create_view, name='organizer_question_create'),
    path('organizer/quizzes/<slug:slug>/questions/<int:question_id>/edit/', views.organizer_question_edit_view, name='organizer_question_edit'),
    path('organizer/quizzes/<slug:slug>/questions/<int:question_id>/delete/', views.organizer_question_delete_view, name='organizer_question_delete'),
]
