from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.cache import patch_cache_control
from django.views.decorators.cache import cache_page
from django.views.generic import (
    CreateView, DeleteView, DetailView, ListView, UpdateView,
)

from .forms import MailingForm, MessageForm, RecipientForm
from .models import Mailing, MailingAttempt, Message, Recipient
from .services import send_mailing


# ---------- Миксины прав доступа ----------

class OwnerListMixin(LoginRequiredMixin):
    """Список: менеджер видит всё, пользователь — только своё."""
    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.is_manager:
            return qs
        return qs.filter(owner=self.request.user)


class OwnerObjectMixin(LoginRequiredMixin):
    """Просмотр карточки: владелец или менеджер."""
    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if obj.owner != self.request.user and not self.request.user.is_manager:
            raise PermissionDenied('Вы можете просматривать только свои данные.')
        return obj


class OwnerEditMixin(LoginRequiredMixin):
    """Изменение и удаление: только владелец (менеджер не редактирует чужое)."""
    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if obj.owner != self.request.user:
            raise PermissionDenied('Редактировать можно только свои данные.')
        return obj


class CacheControlMixin:
    """Добавляет заголовок Cache-Control к ответу (клиентское кеширование)."""
    cache_timeout = 60

    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        patch_cache_control(response, max_age=self.cache_timeout)
        return response


class FormTitleMixin:
    """
    Передаёт в шаблон флаг is_edit, готовый заголовок
    «Создание/Редактирование» и адрес кнопки «Назад к списку».
    """
    create_title = ''
    edit_title = ''
    list_url_name = ''

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        is_edit = isinstance(self, UpdateView)
        context['is_edit'] = is_edit
        context['form_title'] = self.edit_title if is_edit else self.create_title
        if self.list_url_name:
            context['back_url'] = reverse(self.list_url_name)
        return context


# ---------- Главная страница ----------

@cache_page(60 * 5)  # кешируем на 5 минут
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

class RecipientListView(OwnerListMixin, ListView):
    model = Recipient
    template_name = 'mailings/recipient_list.html'


class RecipientDetailView(OwnerObjectMixin, DetailView):
    model = Recipient
    template_name = 'mailings/recipient_detail.html'


class RecipientCreateView(FormTitleMixin, LoginRequiredMixin, CreateView):
    model = Recipient
    form_class = RecipientForm
    template_name = 'mailings/recipient_form.html'
    success_url = reverse_lazy('mailings:recipient_list')
    create_title = 'Создание получателя'
    edit_title = 'Редактирование получателя'
    list_url_name = 'mailings:recipient_list'

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class RecipientUpdateView(FormTitleMixin, OwnerEditMixin, UpdateView):
    model = Recipient
    form_class = RecipientForm
    template_name = 'mailings/recipient_form.html'
    success_url = reverse_lazy('mailings:recipient_list')
    create_title = 'Создание получателя'
    edit_title = 'Редактирование получателя'
    list_url_name = 'mailings:recipient_list'


class RecipientDeleteView(FormTitleMixin, OwnerEditMixin, DeleteView):
    model = Recipient
    template_name = 'mailings/recipient_confirm_delete.html'
    success_url = reverse_lazy('mailings:recipient_list')
    list_url_name = 'mailings:recipient_list'


# ---------- Сообщения ----------

class MessageListView(OwnerListMixin, ListView):
    model = Message
    template_name = 'mailings/message_list.html'


class MessageDetailView(OwnerObjectMixin, DetailView):
    model = Message
    template_name = 'mailings/message_detail.html'


class MessageCreateView(FormTitleMixin, LoginRequiredMixin, CreateView):
    model = Message
    form_class = MessageForm
    template_name = 'mailings/message_form.html'
    success_url = reverse_lazy('mailings:message_list')
    create_title = 'Создание сообщения'
    edit_title = 'Редактирование сообщения'
    list_url_name = 'mailings:message_list'

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class MessageUpdateView(FormTitleMixin, OwnerEditMixin, UpdateView):
    model = Message
    form_class = MessageForm
    template_name = 'mailings/message_form.html'
    success_url = reverse_lazy('mailings:message_list')
    create_title = 'Создание сообщения'
    edit_title = 'Редактирование сообщения'
    list_url_name = 'mailings:message_list'


class MessageDeleteView(FormTitleMixin, OwnerEditMixin, DeleteView):
    model = Message
    template_name = 'mailings/message_confirm_delete.html'
    success_url = reverse_lazy('mailings:message_list')
    list_url_name = 'mailings:message_list'


# ---------- Рассылки ----------

class MailingListView(CacheControlMixin, OwnerListMixin, ListView):
    model = Mailing
    template_name = 'mailings/mailing_list.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Пересчитываем статусы всех рассылок при просмотре списка
        for mailing in context['object_list']:
            mailing.update_status()
        return context


class MailingDetailView(OwnerObjectMixin, DetailView):
    model = Mailing
    template_name = 'mailings/mailing_detail.html'

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        obj.update_status()  # ← пересчёт статуса, как в ТЗ
        return obj


class MailingCreateView(FormTitleMixin, LoginRequiredMixin, CreateView):
    model = Mailing
    form_class = MailingForm
    template_name = 'mailings/mailing_form.html'
    success_url = reverse_lazy('mailings:mailing_list')
    create_title = 'Создание рассылки'
    edit_title = 'Редактирование рассылки'
    list_url_name = 'mailings:mailing_list'

    def form_valid(self, form):
        form.instance.owner = self.request.user
        return super().form_valid(form)


class MailingUpdateView(FormTitleMixin, OwnerEditMixin, UpdateView):
    model = Mailing
    form_class = MailingForm
    template_name = 'mailings/mailing_form.html'
    success_url = reverse_lazy('mailings:mailing_list')
    create_title = 'Создание рассылки'
    edit_title = 'Редактирование рассылки'
    list_url_name = 'mailings:mailing_list'


class MailingDeleteView(FormTitleMixin, OwnerEditMixin, DeleteView):
    model = Mailing
    template_name = 'mailings/mailing_confirm_delete.html'
    success_url = reverse_lazy('mailings:mailing_list')
    list_url_name = 'mailings:mailing_list'


# ---------- Попытки и отправка ----------

class MailingAttemptsView(OwnerObjectMixin, DetailView):
    model = Mailing
    template_name = 'mailings/mailing_attempts.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['attempts'] = MailingAttempt.objects.filter(mailing=self.object).order_by('-attempt_time')
        return context


@login_required
def mailing_send(request, pk):
    """Ручная отправка рассылки по требованию."""
    mailing = get_object_or_404(Mailing, pk=pk)
    if mailing.owner != request.user and not request.user.is_manager:
        raise PermissionDenied('Отправлять можно только свои рассылки.')
    try:
        success, failed = send_mailing(mailing)
        messages.success(
            request,
            f'Рассылка выполнена: успешно {success}, неуспешно {failed}.',
        )
    except ValidationError as error:
        messages.error(request, error.messages[0])
    return redirect('mailings:mailing_detail', pk=pk)


@login_required
def statistics(request):
    user_mailings = Mailing.objects.filter(owner=request.user)

    cache_key = f'stats_user_{request.user.pk}'
    stats = cache.get(cache_key)

    if stats is None:
        stats = MailingAttempt.objects.filter(mailing__in=user_mailings).aggregate(
            total_sent=Count('id'),
            successful=Count('id', filter=Q(status='Успешно')),
            failed=Count('id', filter=Q(status='Не успешно')),
        )
        cache.set(cache_key, stats, 60 * 5)

    context = {
        'stats': stats,
        'total_mailings': user_mailings.count(),
    }
    return render(request, 'mailings/statistics.html', context)


@login_required
def mailing_disable(request, pk):
    mailing = get_object_or_404(Mailing, pk=pk)
    if not request.user.is_manager:
        raise PermissionDenied('Только менеджер может отключать рассылки.')
    mailing.is_disabled = True
    mailing.save()
    return redirect('mailings:mailing_list')
