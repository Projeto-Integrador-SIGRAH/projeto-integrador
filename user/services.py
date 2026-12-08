import secrets
from datetime import timedelta

# https://docs.djangoproject.com/en/6.1/topics/auth/passwords/#module-django.contrib.auth.hashers
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import PasswordResetRequest


def generate_reset_code():
    return f"{secrets.randbelow(1_000_000):06d}"


@transaction.atomic
def create_password_reset_request(user):
    now = timezone.now()
    code = generate_reset_code()

    # Invalida solicitações anteriores ainda não utilizadas.
    PasswordResetRequest.objects.filter(
        user=user,
        used_at__isnull=True,
        invalidated_at__isnull=True,
    ).update(invalidated_at=now)

    reset_request = PasswordResetRequest.objects.create(
        user=user,
        code_hash=make_password(code),
        expires_at=now + timedelta(minutes=10),
    )

    # docs.djangoproject.com/en/6.1/topics/email/#send-mail
    sent = send_mail(
        subject="Recuperação de senha",
        message=(
            f"Seu código de recuperação é: {code}\n\n"
            "Esse código expira em 10 minutos."
        ),
        from_email=None,
        recipient_list=[user.email],
        fail_silently=False,
    )

    if sent != 1:
        raise RuntimeError("Não foi possível enviar o código de recuperação.")

    return reset_request


def can_request_password_reset(user):
    now = timezone.now()

    recent_requests = PasswordResetRequest.objects.filter(
        user=user,
        created_at__gte=now - timedelta(hours=1),
    )

    if recent_requests.count() >= 5:
        return False

    if recent_requests.filter(
        created_at__gte=now - timedelta(minutes=5)
    ).exists():
        return False

    return True


def verify_password_reset_code(user, code):
    now = timezone.now()
    max_attempts = 5

    with transaction.atomic():
        reset_request = (
            # docs.djangoproject.com/en/6.1/ref/models/querysets/#select-for-update
            PasswordResetRequest.objects
            .select_for_update()
            .filter(
                user=user,
                used_at__isnull=True,
                invalidated_at__isnull=True,
                verified_at__isnull=True,
                expires_at__gt=now,
            )
            .order_by("-created_at")
            .first()
        )

        if reset_request is None:
            return None

        if reset_request.attempts >= max_attempts:
            reset_request.invalidated_at = now
            reset_request.save(update_fields=["invalidated_at"])
            return None

        if not check_password(code, reset_request.code_hash):
            reset_request.attempts += 1

            if reset_request.attempts >= max_attempts:
                reset_request.invalidated_at = now

            reset_request.save(
                update_fields=["attempts", "invalidated_at"]
            )
            return None

        reset_token = secrets.token_urlsafe(32)

        reset_request.verified_at = now
        reset_request.reset_token_hash = make_password(reset_token)
        reset_request.reset_token_expires_at = now + timedelta(minutes=10)

        reset_request.save(
            update_fields=[
                "verified_at",
                "reset_token_hash",
                "reset_token_expires_at",
            ]
        )

    return reset_token


@transaction.atomic
def confirm_password_reset(user, reset_token, new_password):
    now = timezone.now()

    reset_request = (
        PasswordResetRequest.objects
        .select_for_update()
        .filter(
            user=user,
            verified_at__isnull=False,
            used_at__isnull=True,
            invalidated_at__isnull=True,
        )
        .exclude(reset_token_hash="")
        .order_by("-verified_at")
        .first()
    )

    if reset_request is None:
        return False

    # Verifica se o token expirou.
    if (
        reset_request.reset_token_expires_at is None
        or reset_request.reset_token_expires_at <= now
    ):
        reset_request.invalidated_at = now
        reset_request.save(update_fields=["invalidated_at"])
        return False

    # Verifica se o token corresponde ao hash armazenado.
    if not check_password(reset_token, reset_request.reset_token_hash):
        return False

    # Altera a senha do usuário.
    # docs.djangoproject.com/en/6.1/ref/contrib/auth/#django.contrib.auth.models.User.set_password
    user.set_password(new_password)
    user.save(update_fields=["password"])

    # Marca a solicitação como utilizada.
    reset_request.used_at = now
    reset_request.reset_token_hash = ""
    reset_request.save(
        update_fields=["used_at", "reset_token_hash"]
    )

    # Invalida outras solicitações pendentes do usuário.
    PasswordResetRequest.objects.filter(
        user=user,
        used_at__isnull=True,
        invalidated_at__isnull=True,
    ).exclude(
        pk=reset_request.pk
    ).update(invalidated_at=now)

    return True
