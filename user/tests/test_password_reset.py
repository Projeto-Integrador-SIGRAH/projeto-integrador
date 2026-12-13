import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from user.models import PasswordResetRequest
from user.services import (
    create_password_reset_request,
    get_password_reset_block_reason,
)

User = get_user_model()

GENERIC_REQUEST_MESSAGE = (
    "Se existir uma conta elegível associada ao e-mail informado, "
    "você receberá um código de recuperação."
)


class PasswordResetTestCase(APITestCase):
    request_url = reverse("api:password_reset_request")
    verify_url = reverse("api:password_reset_verify")
    confirm_url = reverse("api:password_reset_confirm")

    old_password = "OldStrongPass123!"
    new_password = "NewStrongPass456!"

    def setUp(self):
        # O throttle usa o cache; limpa para cada teste começar do zero.
        cache.clear()
        self.user = User.objects.create_user(
            email="cidadao@example.com",
            username="cidadao@example.com",
            password=self.old_password,
            nome="Cidadão Teste",
            is_active=True,
            is_approved=True,
        )

    # Helpers

    def request_code(self, email=None):
        return self.client.post(
            self.request_url, {"email": email or self.user.email}, format="json"
        )

    def last_code(self):
        return re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)

    def verify(self, code, email=None):
        return self.client.post(
            self.verify_url,
            {"email": email or self.user.email, "code": code},
            format="json",
        )

    def confirm(self, reset_token, password=None, confirm_password=None, email=None):
        password = password or self.new_password
        return self.client.post(
            self.confirm_url,
            {
                "email": email or self.user.email,
                "reset_token": reset_token,
                "password": password,
                "confirm_password": confirm_password or password,
            },
            format="json",
        )

    def get_reset_token(self):
        self.request_code()
        response = self.verify(self.last_code())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return response.data["reset_token"]

    @staticmethod
    def wrong_code(code):
        return "000000" if code != "000000" else "111111"


class PasswordResetFlowTests(PasswordResetTestCase):
    def test_full_flow_changes_password(self):
        response = self.request_code()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["detail"], GENERIC_REQUEST_MESSAGE)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])

        response = self.verify(self.last_code())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("reset_token", response.data)

        response = self.confirm(response.data["reset_token"])
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.new_password))
        self.assertFalse(self.user.check_password(self.old_password))

        reset_request = PasswordResetRequest.objects.get(user=self.user)
        self.assertIsNotNone(reset_request.used_at)
        self.assertEqual(reset_request.reset_token_hash, "")

    def test_can_login_with_new_password(self):
        self.confirm(self.get_reset_token())

        response = self.client.post(
            reverse("api:login"),
            {"email": self.user.email, "password": self.new_password},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_email_is_case_and_whitespace_insensitive(self):
        response = self.request_code(email="  CIDADAO@Example.com ")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 1)

        response = self.verify(self.last_code(), email="Cidadao@EXAMPLE.com")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_code_and_token_are_stored_hashed(self):
        token = self.get_reset_token()
        reset_request = PasswordResetRequest.objects.get(user=self.user)

        self.assertNotIn(self.last_code(), reset_request.code_hash)
        self.assertNotEqual(reset_request.reset_token_hash, token)


class PasswordResetRequestTests(PasswordResetTestCase):
    def test_unknown_email_returns_generic_message_without_email(self):
        response = self.request_code(email="ninguem@example.com")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["detail"], GENERIC_REQUEST_MESSAGE)
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(PasswordResetRequest.objects.exists())

    def test_ineligible_users_do_not_receive_email(self):
        cases = {
            "nao_aprovado": {"is_approved": False},
            "rejeitado": {"is_rejected": True},
            "inativo": {"is_active": False},
        }
        for name, fields in cases.items():
            with self.subTest(name):
                cache.clear()
                user = User.objects.create_user(
                    email=f"{name}@example.com",
                    username=f"{name}@example.com",
                    password=self.old_password,
                    nome=name,
                    **{"is_active": True, "is_approved": True, **fields},
                )

                response = self.request_code(email=user.email)

                self.assertEqual(response.status_code, status.HTTP_200_OK)
                self.assertEqual(response.data["detail"], GENERIC_REQUEST_MESSAGE)
                self.assertEqual(len(mail.outbox), 0)

    def test_invalid_email_format_returns_400(self):
        response = self.request_code(email="nao-e-email")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_new_request_invalidates_previous(self):
        first = create_password_reset_request(self.user)
        first_code = self.last_code()
        second = create_password_reset_request(self.user)

        first.refresh_from_db()
        second.refresh_from_db()
        self.assertIsNotNone(first.invalidated_at)
        self.assertIsNone(second.invalidated_at)

        if first_code != self.last_code():
            response = self.verify(first_code)
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        response = self.verify(self.last_code())
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_new_request_within_five_minutes_returns_error(self):
        self.request_code()
        self.assertEqual(len(mail.outbox), 1)

        # Segunda solicitação dentro de 5 minutos: erro e nenhum e-mail novo.
        response = self.request_code()
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("Aguarde 5 minuto(s)", response.data["detail"])
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(PasswordResetRequest.objects.count(), 1)

    def test_cooldown_message_shows_remaining_minutes(self):
        self.request_code()
        PasswordResetRequest.objects.update(
            created_at=timezone.now() - timedelta(minutes=3, seconds=30)
        )

        response = self.request_code()

        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("Aguarde 2 minuto(s)", response.data["detail"])

    def test_cooldown_also_applies_after_a_completed_reset(self):
        self.confirm(self.get_reset_token())

        response = self.request_code()

        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertEqual(len(mail.outbox), 1)

    def test_can_request_again_after_five_minutes(self):
        self.request_code()
        PasswordResetRequest.objects.update(
            created_at=timezone.now() - timedelta(minutes=6)
        )

        response = self.request_code()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(mail.outbox), 2)

    def test_limit_of_five_requests_per_hour_per_user(self):
        now = timezone.now()
        for minutes in (10, 20, 30, 40):
            reset_request = create_password_reset_request(self.user)
            PasswordResetRequest.objects.filter(pk=reset_request.pk).update(
                created_at=now - timedelta(minutes=minutes)
            )
        self.assertIsNone(get_password_reset_block_reason(self.user))

        reset_request = create_password_reset_request(self.user)
        PasswordResetRequest.objects.filter(pk=reset_request.pk).update(
            created_at=now - timedelta(minutes=50)
        )
        self.assertIn("limite", get_password_reset_block_reason(self.user))

        response = self.request_code()
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("limite", response.data["detail"])

        # Solicitações com mais de 1 hora não contam.
        PasswordResetRequest.objects.update(created_at=now - timedelta(hours=2))
        self.assertIsNone(get_password_reset_block_reason(self.user))

    def test_request_endpoint_is_throttled_by_ip(self):
        for _ in range(5):
            response = self.request_code(email="ninguem@example.com")
            self.assertEqual(response.status_code, status.HTTP_200_OK)

        response = self.request_code(email="ninguem@example.com")
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)


class PasswordResetVerifyTests(PasswordResetTestCase):
    def test_wrong_code_returns_400_and_counts_attempt(self):
        self.request_code()

        response = self.verify(self.wrong_code(self.last_code()))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(PasswordResetRequest.objects.get().attempts, 1)

    def test_code_is_invalidated_after_five_wrong_attempts(self):
        self.request_code()
        code = self.last_code()

        for _ in range(5):
            self.verify(self.wrong_code(code))

        reset_request = PasswordResetRequest.objects.get()
        self.assertEqual(reset_request.attempts, 5)
        self.assertIsNotNone(reset_request.invalidated_at)

        response = self.verify(code)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_expired_code_is_rejected(self):
        self.request_code()
        PasswordResetRequest.objects.update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        response = self.verify(self.last_code())
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_code_cannot_be_verified_twice(self):
        self.request_code()
        code = self.last_code()

        self.assertEqual(self.verify(code).status_code, status.HTTP_200_OK)
        self.assertEqual(self.verify(code).status_code, status.HTTP_400_BAD_REQUEST)

    def test_unknown_email_returns_400(self):
        self.request_code()

        response = self.verify(self.last_code(), email="ninguem@example.com")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_code_must_have_six_digits(self):
        for code in ("12345", "1234567", "abcdef"):
            with self.subTest(code=code):
                response = self.verify(code)
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("code", response.data)


class PasswordResetConfirmTests(PasswordResetTestCase):
    def assertPasswordUnchanged(self):
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.old_password))

    def test_token_cannot_be_reused(self):
        token = self.get_reset_token()

        self.assertEqual(self.confirm(token).status_code, status.HTTP_200_OK)

        response = self.confirm(token, password="OtherStrongPass789!")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.new_password))

    def test_wrong_token_is_rejected(self):
        self.get_reset_token()

        response = self.confirm("token-invalido")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertPasswordUnchanged()

    def test_expired_token_is_rejected_and_invalidated(self):
        token = self.get_reset_token()
        PasswordResetRequest.objects.update(
            reset_token_expires_at=timezone.now() - timedelta(seconds=1)
        )

        response = self.confirm(token)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIsNotNone(PasswordResetRequest.objects.get().invalidated_at)
        self.assertPasswordUnchanged()

    def test_token_from_another_user_is_rejected(self):
        token = self.get_reset_token()
        other = User.objects.create_user(
            email="outro@example.com",
            username="outro@example.com",
            password=self.old_password,
            nome="Outro",
            is_active=True,
            is_approved=True,
        )

        response = self.confirm(token, email=other.email)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        other.refresh_from_db()
        self.assertTrue(other.check_password(self.old_password))

    def test_unknown_email_returns_400(self):
        response = self.confirm("qualquer-token", email="ninguem@example.com")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_passwords_must_match(self):
        token = self.get_reset_token()

        response = self.confirm(token, confirm_password="Diferente123!")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("confirm_password", response.data)
        self.assertPasswordUnchanged()

    def test_weak_password_is_rejected_and_token_still_works(self):
        token = self.get_reset_token()

        response = self.confirm(token, password="123")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)
        self.assertPasswordUnchanged()

        self.assertEqual(self.confirm(token).status_code, status.HTTP_200_OK)

    def test_confirm_invalidates_other_pending_requests(self):
        token = self.get_reset_token()
        pending = PasswordResetRequest.objects.create(
            user=self.user,
            code_hash="x",
            expires_at=timezone.now() + timedelta(minutes=10),
        )

        self.assertEqual(self.confirm(token).status_code, status.HTTP_200_OK)

        pending.refresh_from_db()
        self.assertIsNotNone(pending.invalidated_at)


# O manifest do WhiteNoise só existe depois do collectstatic.
@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }
)
class PasswordResetPageTests(APITestCase):
    def test_reset_password_page_renders(self):
        response = self.client.get(reverse("user:reset_password"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTemplateUsed(response, "user/reset_password.html")
        self.assertContains(response, reverse("api:password_reset_request"))
        self.assertContains(response, reverse("api:password_reset_verify"))
        self.assertContains(response, reverse("api:password_reset_confirm"))

    def test_login_page_links_to_reset_password(self):
        response = self.client.get(reverse("user:login"))
        self.assertContains(response, reverse("user:reset_password"))
