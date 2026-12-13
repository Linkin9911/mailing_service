from django.conf import settings
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from .forms import RegisterForm, LoginForm, ResetPasswordForm
from .models import User
from django.contrib.auth.decorators import user_passes_test


def manager_required(view_func):
    return user_passes_test(
        lambda u: u.is_authenticated and u.is_manager,
        login_url='users:login',
    )(view_func)


@manager_required
def user_list(request):
    users = User.objects.all()
    return render(request, 'users/user_list.html', {'users': users})


@manager_required
def user_block(request, pk):
    user_obj = get_object_or_404(User, pk=pk)
    if user_obj != request.user and not user_obj.is_superuser:
        user_obj.is_blocked = not user_obj.is_blocked
        user_obj.save()
    return redirect('users:user_list')


def register(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.is_active = False
            user.save()
            _send_confirmation(user, request)
            return render(request, 'users/register_done.html')
    else:
        form = RegisterForm()
    return render(request, 'users/register.html', {'form': form})


def _send_confirmation(user, request):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    link = request.build_absolute_uri(
        reverse('users:email_confirm', kwargs={'uidb64': uid, 'token': token})
    )
    send_mail(
        subject='Подтверждение регистрации',
        message=f'Здравствуйте, {user.username}! Подтвердите email, перейдя по ссылке: {link}',
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )


def email_confirm(request, uidb64, token):
    user = get_object_or_404(User, pk=force_str(urlsafe_base64_decode(uidb64)))
    if default_token_generator.check_token(user, token):
        user.is_active = True
        user.save()
        login(request, user)
        return render(request, 'users/email_confirmed.html')
    return render(request, 'users/email_confirm_failed.html')


def login_view(request):
    if request.method == 'POST':
        form = LoginForm(data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            user = authenticate(username=username, password=password)

            if user is not None:
                if user.is_blocked:
                    form.add_error(None, 'Ваш аккаунт заблокирован.')
                elif user.is_active:
                    login(request, user)
                    return redirect('mailings:home')
                else:
                    form.add_error(None, 'Email не подтверждён. Проверьте почту.')
            else:
                form.add_error(None, 'Неверный логин или пароль.')
    else:
        form = LoginForm()

    return render(request, 'users/login.html', {'form': form})



def logout_view(request):
    logout(request)
    return redirect('mailings:home')


def password_reset_request(request):
    """Страница 'Забыли пароль?'"""
    if request.method == 'POST':
        form = ResetPasswordForm(request.POST)
        if form.is_valid():
            form.save(
                request=request,
                use_https=False,  # для локальной разработки
                subject_template_name='users/password_reset_subject.txt',
                email_template_name='users/password_reset_email.html',
                from_email=settings.DEFAULT_FROM_EMAIL,
                token_generator=default_token_generator,
            )
            return redirect('users:password_reset_done')
    else:
        form = ResetPasswordForm()
    return render(request, 'users/password_reset_form.html', {'form': form})


def password_reset_done(request):
    """Страница 'Письмо отправлено'"""
    return render(request, 'users/password_reset_done.html')


def password_reset_confirm(request, uidb64, token):
    """Страница смены пароля по ссылке из письма"""
    try:
        uid = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=uid)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist):
        user = None

    if user is not None and default_token_generator.check_token(user, token):
        if request.method == 'POST':
            password = request.POST.get('new_password1')
            password_confirm = request.POST.get('new_password2')

            if password and password == password_confirm:
                user.set_password(password)
                user.save()
                login(request, user)  # сразу логиним с новым паролем
                return redirect('mailings:home')
            else:
                error = "Пароли не совпадают"
                return render(request, 'users/password_reset_confirm.html',
                              {'error': error, 'validlink': True})

        return render(request, 'users/password_reset_confirm.html', {'validlink': True})
    else:
        return render(request, 'users/password_reset_confirm.html', {'validlink': False})

