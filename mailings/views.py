from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.generic import (
    CreateView, DeleteView, DetailView, ListView, UpdateView,
)
from django.core.exceptions import ValidationError

from .forms import MailingForm, MessageForm, RecipientForm
from .models import Mailing, MailingAttempt, Message, Recipient
from .services import send_mailing


def home(request):
    total_mailings = Mailing.objects.count()
    active_mailings = Mailing.objects.filter(status=Mailing.Status.STARTED).count()
    unique_recipients = Recipient.objects.count()
    return render(request, 'mailings/home.html', {
        'total_mailings': total_mailings,
        'active_mailings': active_mailings,
        'unique_recipients': unique_recipients,
    })


# ---------- Получатели ----------

class RecipientListView(ListView):
    model = Recipient
    template_name = 'mailings/recipient_list.html'


class RecipientDetailView(DetailView):
    model = Recipient
    template_name = 'mailings/recipient_detail.html'


class RecipientCreateView(CreateView):
    model = Recipient
    form_class = RecipientForm
    template_name = 'mailings/recipient_form.html'
    success_url = reverse_lazy('mailings:recipient_list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class RecipientUpdateView(UpdateView):
    model = Recipient
    form_class = RecipientForm
    template_name = 'mailings/recipient_form.html'
    success_url = reverse_lazy('mailings:recipient_list')


class RecipientDeleteView(DeleteView):
    model = Recipient
    template_name = 'mailings/recipient_confirm_delete.html'
    success_url = reverse_lazy('mailings:recipient_list')


# ---------- Сообщения ----------

class MessageListView(ListView):
    model = Message
    template_name = 'mailings/message_list.html'


class MessageDetailView(DetailView):
    model = Message
    template_name = 'mailings/message_detail.html'


class MessageCreateView(CreateView):
    model = Message
    form_class = MessageForm
    template_name = 'mailings/message_form.html'
    success_url = reverse_lazy('mailings:message_list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class MessageUpdateView(UpdateView):
    model = Message
    form_class = MessageForm
    template_name = 'mailings/message_form.html'
    success_url = reverse_lazy('mailings:message_list')


class MessageDeleteView(DeleteView):
    model = Message
    template_name = 'mailings/message_confirm_delete.html'
    success_url = reverse_lazy('mailings:message_list')


# ---------- Рассылки ----------

class MailingListView(ListView):
    model = Mailing
    template_name = 'mailings/mailing_list.html'

    def get_queryset(self):
        return Mailing.objects.all()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Пересчитываем статусы всех рассылок при просмотре списка
        for mailing in context['object_list']:
            mailing.update_status()
        return context


class MailingDetailView(DetailView):
    model = Mailing
    template_name = 'mailings/mailing_detail.html'

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        obj.update_status()  # ← пересчёт статуса, как в ТЗ
        return obj


class MailingCreateView(CreateView):
    model = Mailing
    form_class = MailingForm
    template_name = 'mailings/mailing_form.html'
    success_url = reverse_lazy('mailings:mailing_list')

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class MailingUpdateView(UpdateView):
    model = Mailing
    form_class = MailingForm
    template_name = 'mailings/mailing_form.html'
    success_url = reverse_lazy('mailings:mailing_list')


class MailingDeleteView(DeleteView):
    model = Mailing
    template_name = 'mailings/mailing_confirm_delete.html'
    success_url = reverse_lazy('mailings:mailing_list')


# ---------- Попытки и отправка ----------

class MailingAttemptsView(DetailView):
    model = Mailing
    template_name = 'mailings/mailing_attempts.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['attempts'] = MailingAttempt.objects.filter(mailing=self.object).order_by('-attempt_time')
        return context


def mailing_send(request, pk):
    """Ручная отправка рассылки по требованию."""
    mailing = get_object_or_404(Mailing, pk=pk)
    try:
        success, failed = send_mailing(mailing)
        messages.success(
            request,
            f'Рассылка выполнена: успешно {success}, неуспешно {failed}.',
        )
    except ValidationError as error:
        messages.error(request, error.messages[0])
    return redirect('mailings:mailing_detail', pk=pk)
