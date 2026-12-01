from datetime import timedelta
import json

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import UserProfile
from apps.accounts.services import assign_user_role
from apps.quizzes.forms import ChoiceInlineFormSet, QuizForm
from apps.quizzes.models import Choice, Question, Quiz, QuizAttempt

User = get_user_model()


class QuizPlatformTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username='org1', password='password123')
        assign_user_role(self.organizer, UserProfile.Role.ORGANIZER)

        self.other_organizer = User.objects.create_user(username='org2', password='password123')
        assign_user_role(self.other_organizer, UserProfile.Role.ORGANIZER)

        self.participant = User.objects.create_user(username='part1', password='password123')
        assign_user_role(self.participant, UserProfile.Role.PARTICIPANT)

        self.quiz = Quiz.objects.create(
            title='Тестовая викторина',
            slug='test-quiz',
            author=self.organizer,
            time_limit_seconds=120,
            status=Quiz.Status.PUBLISHED,
        )
        self.q1 = Question.objects.create(
            quiz=self.quiz,
            order=1,
            text='2 + 2 = ?',
            question_type=Question.QuestionType.SINGLE,
            points=10,
        )
        self.q1_c1 = Choice.objects.create(question=self.q1, text='4', is_correct=True)
        self.q1_c2 = Choice.objects.create(question=self.q1, text='5', is_correct=False)

        self.q2 = Question.objects.create(
            quiz=self.quiz,
            order=2,
            text='Выберите чётные числа',
            question_type=Question.QuestionType.MULTIPLE,
            points=20,
        )
        self.q2_c1 = Choice.objects.create(question=self.q2, text='2', is_correct=True)
        self.q2_c2 = Choice.objects.create(question=self.q2, text='4', is_correct=True)
        self.q2_c3 = Choice.objects.create(question=self.q2, text='3', is_correct=False)

    def test_crud_create_quiz_and_question_via_views(self):
        self.client.force_login(self.organizer)
        create_resp = self.client.post(
            reverse('quizzes:organizer_quiz_create'),
            data={
                'title': 'Алгоритмы на графах',
                'description': 'Поиск в ширину и глубину',
                'time_limit_seconds': 240,
                'status': Quiz.Status.PUBLISHED,
                'max_attempts': 2,
            },
        )
        self.assertEqual(create_resp.status_code, 302)
        new_quiz = Quiz.objects.get(title='Алгоритмы на графах')
        self.assertEqual(new_quiz.author, self.organizer)

        q_resp = self.client.post(
            reverse('quizzes:organizer_question_create', kwargs={'slug': new_quiz.slug}),
            data={
                'order': 1,
                'text': 'Какая структура данных используется в BFS?',
                'question_type': Question.QuestionType.SINGLE,
                'difficulty': Question.Difficulty.MEDIUM,
                'points': 15,
                'choices-TOTAL_FORMS': '2',
                'choices-INITIAL_FORMS': '0',
                'choices-MIN_NUM_FORMS': '0',
                'choices-MAX_NUM_FORMS': '8',
                'choices-0-text': 'Очередь (Queue)',
                'choices-0-is_correct': 'on',
                'choices-1-text': 'Стек (Stack)',
            },
        )
        self.assertEqual(q_resp.status_code, 302)
        self.assertEqual(new_quiz.questions.count(), 1)

    def test_crud_read_search_and_leaderboard(self):
        QuizAttempt.objects.create(
            quiz=self.quiz,
            user=self.participant,
            started_at=timezone.now() - timedelta(seconds=50),
            expires_at=timezone.now() + timedelta(seconds=70),
            finished_at=timezone.now(),
            status=QuizAttempt.Status.COMPLETED,
            score=30,
            max_possible_score=30,
        )
        search_resp = self.client.get(reverse('quizzes:quiz_list'), {'q': 'Тестовая'})
        self.assertEqual(search_resp.status_code, 200)
        self.assertContains(search_resp, 'Тестовая викторина')

        lb_resp = self.client.get(
            reverse('quizzes:quiz_leaderboard', kwargs={'slug': self.quiz.slug})
        )
        self.assertEqual(lb_resp.status_code, 200)
        self.assertContains(lb_resp, 'part1')

    def test_crud_update_and_delete_quiz(self):
        self.client.force_login(self.organizer)
        edit_resp = self.client.post(
            reverse('quizzes:organizer_quiz_edit', kwargs={'slug': self.quiz.slug}),
            data={
                'title': 'Обновлённая викторина',
                'slug': self.quiz.slug,
                'description': 'Новое описание',
                'time_limit_seconds': 180,
                'status': Quiz.Status.PUBLISHED,
                'max_attempts': 1,
            },
        )
        self.assertEqual(edit_resp.status_code, 302)
        self.quiz.refresh_from_db()
        self.assertEqual(self.quiz.title, 'Обновлённая викторина')
        self.assertEqual(self.quiz.time_limit_seconds, 180)

        del_resp = self.client.post(
            reverse('quizzes:organizer_quiz_delete', kwargs={'slug': self.quiz.slug})
        )
        self.assertEqual(del_resp.status_code, 302)
        self.assertFalse(Quiz.objects.filter(pk=self.quiz.pk).exists())

    def test_quiz_form_rejects_zero_or_negative_timer(self):
        form = QuizForm(
            data={
                'title': 'Плохой таймер',
                'time_limit_seconds': 0,
                'status': Quiz.Status.DRAFT,
                'max_attempts': 0,
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn('time_limit_seconds', form.errors)

    def test_choice_formset_rejects_question_without_correct_answer(self):
        formset = ChoiceInlineFormSet(
            data={
                'choices-TOTAL_FORMS': '2',
                'choices-INITIAL_FORMS': '0',
                'choices-MIN_NUM_FORMS': '0',
                'choices-MAX_NUM_FORMS': '8',
                'choices-0-text': 'Вариант А',
                'choices-1-text': 'Вариант Б',
            },
            question_type=Question.QuestionType.SINGLE,
        )
        self.assertFalse(formset.is_valid())
        self.assertTrue(formset.non_form_errors())

    def test_permissions_participant_and_other_organizer_get_403(self):
        self.client.force_login(self.participant)
        resp = self.client.get(reverse('quizzes:organizer_quiz_list'))
        self.assertEqual(resp.status_code, 403)

        self.client.force_login(self.other_organizer)
        resp = self.client.get(
            reverse('quizzes:organizer_quiz_edit', kwargs={'slug': self.quiz.slug})
        )
        self.assertEqual(resp.status_code, 403)

    def test_attempt_start_and_scoring(self):
        self.client.force_login(self.participant)
        start_resp = self.client.post(
            reverse('quizzes:start_attempt', kwargs={'slug': self.quiz.slug})
        )
        self.assertEqual(start_resp.status_code, 302)
        attempt = QuizAttempt.objects.get(user=self.participant, quiz=self.quiz)

        submit_resp = self.client.post(
            reverse('quizzes:attempt_runner', kwargs={'attempt_id': attempt.id}),
            data={
                f'question_{self.q1.id}': [str(self.q1_c1.id)],
                f'question_{self.q2.id}': [str(self.q2_c1.id), str(self.q2_c2.id)],
            },
        )
        self.assertEqual(submit_resp.status_code, 302)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, QuizAttempt.Status.COMPLETED)
        self.assertEqual(attempt.score, 30)

    def test_expired_attempt_cannot_farm_points(self):
        self.client.force_login(self.participant)
        attempt = QuizAttempt.objects.create(
            quiz=self.quiz,
            user=self.participant,
            started_at=timezone.now() - timedelta(minutes=10),
            expires_at=timezone.now() - timedelta(minutes=5),
            max_possible_score=30,
        )
        self.client.post(
            reverse('quizzes:attempt_runner', kwargs={'attempt_id': attempt.id}),
            data={
                f'question_{self.q1.id}': [str(self.q1_c1.id)],
                f'question_{self.q2.id}': [str(self.q2_c1.id), str(self.q2_c2.id)],
            },
        )
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, QuizAttempt.Status.TIMED_OUT)
        self.assertEqual(attempt.score, 0)


class QuizApiAndSecurityTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(username='api_org', password='password123')
        assign_user_role(self.organizer, UserProfile.Role.ORGANIZER)

        self.participant = User.objects.create_user(username='api_part', password='password123')
        assign_user_role(self.participant, UserProfile.Role.PARTICIPANT)

        self.other_user = User.objects.create_user(username='api_other', password='password123')
        assign_user_role(self.other_user, UserProfile.Role.PARTICIPANT)

        self.quiz = Quiz.objects.create(
            title='API Викторина',
            slug='api-quiz',
            author=self.organizer,
            time_limit_seconds=180,
            status=Quiz.Status.PUBLISHED,
        )
        self.q1 = Question.objects.create(
            quiz=self.quiz,
            order=1,
            text='Столица Франции?',
            question_type=Question.QuestionType.SINGLE,
            points=10,
        )
        self.c_ok = Choice.objects.create(question=self.q1, text='Париж', is_correct=True)
        self.c_bad = Choice.objects.create(question=self.q1, text='Лион', is_correct=False)

    def test_api_quiz_list_and_detail_without_answer_leak(self):
        list_resp = self.client.get(reverse('quizzes_api:quiz_list_or_create'))
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(list_resp.json()['count'], 1)

        detail_resp = self.client.get(
            reverse('quizzes_api:quiz_detail', kwargs={'slug': self.quiz.slug})
        )
        self.assertEqual(detail_resp.status_code, 200)
        data = detail_resp.json()
        for choice in data['questions'][0]['choices']:
            self.assertNotIn('is_correct', choice)

    def test_api_quiz_create_requires_auth_and_organizer_role(self):
        url = reverse('quizzes_api:quiz_list_or_create')
        payload = json.dumps({'title': 'Новая API', 'time_limit_seconds': 60, 'status': 'draft', 'max_attempts': 0})

        anon_resp = self.client.post(url, data=payload, content_type='application/json')
        self.assertEqual(anon_resp.status_code, 401)

        self.client.force_login(self.participant)
        part_resp = self.client.post(url, data=payload, content_type='application/json')
        self.assertEqual(part_resp.status_code, 403)

        self.client.force_login(self.organizer)
        org_resp = self.client.post(url, data=payload, content_type='application/json')
        self.assertEqual(org_resp.status_code, 201)
        self.assertEqual(org_resp.json()['title'], 'Новая API')

    def test_api_attempt_flow_and_idor_protection(self):
        self.client.force_login(self.participant)
        start_resp = self.client.post(
            reverse('quizzes_api:start_attempt', kwargs={'slug': self.quiz.slug})
        )
        self.assertEqual(start_resp.status_code, 201)
        attempt_id = start_resp.json()['attempt_id']

        # Другой пользователь не может отправить чужую попытку
        self.client.force_login(self.other_user)
        idor_resp = self.client.post(
            reverse('quizzes_api:submit_attempt', kwargs={'attempt_id': attempt_id}),
            data=json.dumps({'answers': {str(self.q1.id): [self.c_ok.id]}}),
            content_type='application/json',
        )
        self.assertEqual(idor_resp.status_code, 403)

        # Владелец успешно отправляет попытку
        self.client.force_login(self.participant)
        submit_resp = self.client.post(
            reverse('quizzes_api:submit_attempt', kwargs={'attempt_id': attempt_id}),
            data=json.dumps({'answers': {str(self.q1.id): [self.c_ok.id]}}),
            content_type='application/json',
        )
        self.assertEqual(submit_resp.status_code, 200)
        self.assertEqual(submit_resp.json()['score'], 10)

        # Проверка рейтинга
        lb_resp = self.client.get(
            reverse('quizzes_api:quiz_leaderboard', kwargs={'slug': self.quiz.slug})
        )
        self.assertEqual(lb_resp.status_code, 200)
        self.assertEqual(lb_resp.json()['results'][0]['username'], 'api_part')

    def test_csrf_protection_enforced_on_post(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.participant)
        resp = csrf_client.post(
            reverse('quizzes_api:start_attempt', kwargs={'slug': self.quiz.slug})
        )
        self.assertEqual(resp.status_code, 403)

