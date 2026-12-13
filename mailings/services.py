from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.utils import timezone

from .models import Mailing, MailingAttempt


def send_mailing(mailing):
    """Отправляет рассылку всем получателям и фиксирует попытки.

    Возвращает (количество успешных, количество неуспешных).
    """
    now = timezone.now()

    if mailing.is_disabled:
        MailingAttempt.objects.create(
            mailing=mailing,
            status='Не успешно',
            server_response='Рассылка отключена менеджером',
        )
        return

    # Отправка разрешена только в интервале рассылки
    if not (mailing.start_time <= now <= mailing.end_time):
        raise ValidationError(
            f'Отправка вне интервала рассылки: разрешено с '
            f'{mailing.start_time:%d.%m.%Y %H:%M} до {mailing.end_time:%d.%m.%Y %H:%M}.',
            code='outside_window',
        )

    # Рассылка становится запущенной
    if mailing.status != Mailing.Status.STARTED:
        mailing.status = Mailing.Status.STARTED
        mailing.save(update_fields=['status'])

    attempts = []
    for recipient in mailing.recipients.all():
        try:
            send_mail(
                subject=mailing.message.subject,
                message=mailing.message.body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[recipient.email],
                fail_silently=False,
            )
            attempts.append(MailingAttempt(
                mailing=mailing,
                status=MailingAttempt.Status.SUCCESS,
                server_response='OK: письмо принято сервером',
            ))
        except Exception as exc:
            attempts.append(MailingAttempt(
                mailing=mailing,
                status=MailingAttempt.Status.FAILED,
                server_response=str(exc),
            ))

    # Запись попыток одним пакетом (требование: создание через batch)
    MailingAttempt.objects.bulk_create(attempts)

    success = sum(1 for a in attempts if a.status == MailingAttempt.Status.SUCCESS)
    return success, len(attempts) - success
