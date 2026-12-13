from django import forms
from django.utils import timezone

from .models import Mailing, Message, Recipient


class RecipientForm(forms.ModelForm):
    class Meta:
        model = Recipient
        fields = ('email', 'full_name', 'comment')
        widgets = {
            'comment': forms.Textarea(attrs={'rows': 3}),
        }


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ('subject', 'body')
        widgets = {
            'body': forms.Textarea(attrs={'rows': 6}),
        }


class MailingForm(forms.ModelForm):
    start_time = forms.DateTimeField(
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M'],
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        label='Дата и время первой отправки',
    )
    end_time = forms.DateTimeField(
        input_formats=['%Y-%m-%dT%H:%M', '%Y-%m-%d %H:%M'],
        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}),
        label='Дата и время окончания отправки',
    )

    class Meta:
        model = Mailing
        fields = ('start_time', 'end_time', 'message', 'recipients')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault('class', 'form-control')

    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')

        # 1. start_time не может быть в прошлом (с допуском в минуту на заполнение формы)
        if start_time and start_time < timezone.now() - timezone.timedelta(minutes=1):
            self.add_error('start_time', 'Дата начала не может быть в прошлом.')

        # 2. start_time должен быть раньше end_time
        if start_time and end_time and start_time >= end_time:
            self.add_error('end_time', 'Дата окончания должна быть позже даты начала.')

        return cleaned_data
