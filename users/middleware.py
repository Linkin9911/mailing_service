from django.contrib import messages
from django.contrib.auth import logout
from django.shortcuts import redirect


class BlockUserMiddleware:
    """Выгоняет заблокированного пользователя при любом запросе."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and request.user.is_blocked:
            logout(request)
            messages.error(request, 'Ваш аккаунт заблокирован. Обратитесь к менеджеру.')
            return redirect('users:login')
        return self.get_response(request)
