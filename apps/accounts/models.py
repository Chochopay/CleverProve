from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    """Профиль пользователя с ролью на платформе."""

    class Role(models.TextChoices):
        PARTICIPANT = 'participant', 'Участник'
        ORGANIZER = 'organizer', 'Организатор'
        ADMIN = 'admin', 'Администратор'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile',
        verbose_name='Пользователь',
    )
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.PARTICIPANT,
        db_index=True,
        verbose_name='Роль',
    )
    bio = models.TextField(
        blank=True,
        verbose_name='О себе',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name='Дата регистрации',
    )

    class Meta:
        verbose_name = 'Профиль пользователя'
        verbose_name_plural = 'Профили пользователей'
        ordering = ['-created_at']

    def __str__(self) -> str:
        return f'{self.user.username} ({self.get_role_display()})'

    @property
    def is_organizer(self) -> bool:
        return self.role in (self.Role.ORGANIZER, self.Role.ADMIN)

    @property
    def is_admin_role(self) -> bool:
        return self.role == self.Role.ADMIN or self.user.is_superuser
