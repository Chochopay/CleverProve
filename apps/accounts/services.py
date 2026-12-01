from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

from apps.accounts.models import UserProfile

ROLE_TO_GROUP_NAME = {
    UserProfile.Role.PARTICIPANT: 'Участники',
    UserProfile.Role.ORGANIZER: 'Организаторы',
    UserProfile.Role.ADMIN: 'Администраторы',
}

GROUP_PERMISSIONS = {
    'Участники': {
        'quizzes.quiz': ['view'],
        'quizzes.question': ['view'],
        'quizzes.choice': ['view'],
        'quizzes.quizattempt': ['add', 'view'],
        'quizzes.useranswer': ['add', 'change', 'view'],
    },
    'Организаторы': {
        'quizzes.quiz': ['add', 'change', 'delete', 'view'],
        'quizzes.question': ['add', 'change', 'delete', 'view'],
        'quizzes.choice': ['add', 'change', 'delete', 'view'],
        'quizzes.quizattempt': ['add', 'view'],
        'quizzes.useranswer': ['add', 'change', 'view'],
    },
    'Администраторы': {
        'quizzes.quiz': ['add', 'change', 'delete', 'view'],
        'quizzes.question': ['add', 'change', 'delete', 'view'],
        'quizzes.choice': ['add', 'change', 'delete', 'view'],
        'quizzes.quizattempt': ['add', 'change', 'delete', 'view'],
        'quizzes.useranswer': ['add', 'change', 'delete', 'view'],
        'accounts.userprofile': ['add', 'change', 'delete', 'view'],
    },
}


def ensure_role_groups() -> dict[str, Group]:
    """Создаёт группы Django и привязывает к ним права моделей."""
    groups: dict[str, Group] = {}
    for group_name, model_perms in GROUP_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=group_name)
        perms_to_set = []
        for model_label, actions in model_perms.items():
            app_label, model_name = model_label.split('.')
            ct = ContentType.objects.filter(
                app_label=app_label,
                model=model_name,
            ).first()
            if not ct:
                continue
            codenames = [f'{action}_{model_name}' for action in actions]
            perms_to_set.extend(
                Permission.objects.filter(content_type=ct, codename__in=codenames)
            )
        group.permissions.set(perms_to_set)
        groups[group_name] = group
    return groups


def assign_user_role(user, role: str) -> UserProfile:
    """Назначает роль в UserProfile и синхронизирует группы/флаги пользователя."""
    groups = ensure_role_groups()
    profile, _ = UserProfile.objects.get_or_create(user=user)
    profile.role = role
    profile.save(update_fields=['role'])

    target_group_name = ROLE_TO_GROUP_NAME[role]
    managed_groups = list(groups.values())
    user.groups.remove(*managed_groups)
    user.groups.add(groups[target_group_name])

    should_be_staff = role in (UserProfile.Role.ORGANIZER, UserProfile.Role.ADMIN)
    should_be_superuser = role == UserProfile.Role.ADMIN
    if user.is_staff != should_be_staff or user.is_superuser != should_be_superuser:
        user.is_staff = should_be_staff
        user.is_superuser = should_be_superuser
        user.save(update_fields=['is_staff', 'is_superuser'])

    return profile
