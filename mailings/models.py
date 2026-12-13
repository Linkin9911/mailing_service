from django.conf import settings
from django.db import models
from django.utils import timezone
from users.models import User


class Recipient(models.Model):
    """Получатель рассылки (клиент)."""

    email = models.EmailField(unique=True, verbose_name='Email')
    full_name = models.CharField(max_length=150, verbose_name='Ф. И. О.')
    comment = models.TextField(blank=True, verbose_name='Комментарий')
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True, blank=True,
        verbose_name='Владелец',
    )

    class Meta:
        verbose_name = 'Получатель рассылки'
        verbose_name_plural = 'Получатели рассылки'

    def __str__(self):
        return f'{self.full_name} ({self.email})'


class Message(models.Model):
    """Сообщение для рассылки."""

    subject = models.CharField(max_length=200, verbose_name='Тема письма')
    body = models.TextField(verbose_name='Тело письма')
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True, blank=True,
        verbose_name='Владелец',
    )

    class Meta:
        verbose_name = 'Сообщение'
        verbose_name_plural = 'Сообщения'

    def __str__(self):
        return self.subject


class Mailing(models.Model):
    class Status(models.TextChoices):
        CREATED = 'Создана', 'Создана'
        STARTED = 'Запущена', 'Запущена'
        COMPLETED = 'Завершена', 'Завершена'

    start_time = models.DateTimeField(verbose_name='Дата и время первой отправки')
    end_time = models.DateTimeField(verbose_name='Дата и время окончания отправки')
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CREATED,
        verbose_name='Статус',
    )
    is_disabled = models.BooleanField('Отключена менеджером', default=False)  # <-- вот здесь

    message = models.ForeignKey(
        Message,
        on_delete=models.CASCADE,
        related_name='mailings',
        verbose_name='Сообщение',
    )
    recipients = models.ManyToManyField(
        Recipient,
        related_name='mailings',
        verbose_name='Получатели',
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True, blank=True,
        verbose_name='Владелец',
    )

    class Meta:
        verbose_name = 'Рассылка'
        verbose_name_plural = 'Рассылки'

    def __str__(self):
        return f'Рассылка №{self.pk} ({self.message.subject})'

    def update_status(self):
        """Пересчитывает статус по текущему времени и сохраняет его в БД."""
        now = timezone.now()
        if now < self.start_time:
            new_status = self.Status.CREATED
        elif now > self.end_time:
            new_status = self.Status.COMPLETED
        else:
            new_status = self.Status.STARTED

        if self.status != new_status:
            self.status = new_status
            self.save(update_fields=['status'])
        return self.status


class MailingAttempt(models.Model):
    """Попытка отправки письма по рассылке."""

    class Status(models.TextChoices):
        SUCCESS = 'Успешно', 'Успешно'
        FAILED = 'Не успешно', 'Не успешно'

    attempt_time = models.DateTimeField(auto_now_add=True, verbose_name='Дата и время попытки')
    status = models.CharField(max_length=20, choices=Status.choices, verbose_name='Статус')
    server_response = models.TextField(blank=True, verbose_name='Ответ почтового сервера')
    mailing = models.ForeignKey(
        Mailing,
        on_delete=models.CASCADE,
        related_name='attempts',
        verbose_name='Рассылка',
    )

    class Meta:
        verbose_name = 'Попытка рассылки'
        verbose_name_plural = 'Попытки рассылок'

    def __str__(self):
        return f'{self.mailing} — {self.status} в {self.attempt_time:%d.%m.%Y %H:%M}'
