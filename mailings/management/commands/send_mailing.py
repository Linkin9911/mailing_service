from django.core.management.base import BaseCommand, CommandError
from django.core.exceptions import ValidationError

from mailings.models import Mailing
from mailings.services import send_mailing


class Command(BaseCommand):
    help = 'Отправка рассылки по требованию: python manage.py send_mailing <pk>'

    def add_arguments(self, parser):
        parser.add_argument('mailing_id', type=int)

    def handle(self, *args, **options):
        try:
            mailing = Mailing.objects.get(pk=options['mailing_id'])
        except Mailing.DoesNotExist:
            raise CommandError(f'Рассылка с id={options["mailing_id"]} не найдена.')

        try:
            success, failed = send_mailing(mailing)
        except ValidationError as error:
            self.stderr.write(self.style.ERROR(str(error.message)))
            return

        self.stdout.write(self.style.SUCCESS(
            f'Рассылка №{mailing.pk}: успешно {success}, неуспешно {failed}.'
        ))
