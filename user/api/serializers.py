from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed, ValidationError

from user.permissions import GROUPS_TYPE

User = get_user_model()


class PasswordConfirmationMixin:
    """
    Confere se `password` e `confirm_password` são iguais e aplica os
    validadores de senha do Django (AUTH_PASSWORD_VALIDATORS).
    """

    def validate_password_confirmation(self, attrs, user=None):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError(
                {"confirm_password": "As senhas não coincidem."}
            )

        # https://docs.djangoproject.com/en/6.1/topics/auth/passwords/#integrating-validation
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error


class UserLoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    # https://pt.stackoverflow.com/questions/272380/permitir-ou-n%C3%A3o-permitir-espa%C3%A7os-das-extremidades-em-senhas
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, data):
        email = data.get("email")
        password = data.get("password")

        if email and password:
            user = authenticate(email=email, password=password)
            if user is None:
                raise AuthenticationFailed("Email ou senha incorretos.")
        else:
            raise ValidationError("Email e senha são obrigatórios.")

        data["user"] = user
        return data


class UserRegistrationSerializer(
    PasswordConfirmationMixin, serializers.ModelSerializer
):
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)
    group = serializers.ChoiceField(
        choices=[(GROUPS_TYPE.CIDADAO, "Cidadão"), (GROUPS_TYPE.ADMIN, "Admin")],
        write_only=True,
    )

    class Meta:
        model = User
        fields = [  # noqa: RUF012
            "nome",
            "email",
            "cpf",
            "matricula",
            "password",
            "confirm_password",
            "group",
        ]
        extra_kwargs = {  # noqa: RUF012
            "matricula": {"required": False, "allow_blank": True},
            "cpf": {"required": False, "allow_blank": True},
            "email": {"validators": []},
        }

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Já existe um cadastro com este e-mail.")
        return value

    def validate(self, attrs):
        if attrs["group"] == GROUPS_TYPE.ADMIN and not attrs.get("matricula"):
            raise serializers.ValidationError(
                {"matricula": "A matrícula é obrigatória para administradores."}
            )

        candidate = User(email=attrs["email"], nome=attrs["nome"])
        self.validate_password_confirmation(attrs, user=candidate)

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        password = validated_data.pop("password")
        validated_data.pop("confirm_password")
        group = str(validated_data.pop("group")).strip().upper()
        is_cidadao = group == GROUPS_TYPE.CIDADAO

        user = User.objects.create_user(
            password=password,
            is_active=is_cidadao,
            is_approved=is_cidadao,
            username=validated_data.get("email"),
            **validated_data,
        )

        group = get_object_or_404(Group, name=group)
        user.groups.add(group)
        return user


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [  # noqa: RUF012
            "id",
            "nome",
            "email",
            "cpf",
            "matricula",
            "is_active",
            "is_approved",
            "is_rejected",
            "groups",
        ]
        read_only_fields = [  # noqa: RUF012
            "id",
            "nome",
            "email",
            "cpf",
            "matricula",
            "is_active",
            "is_approved",
            "is_rejected",
            "groups",
        ]


class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetVerifySerializer(serializers.Serializer):
    email = serializers.EmailField()
    code = serializers.RegexField(
        regex=r"^\d{6}$",
        error_messages={"invalid": "O código deve conter exatamente 6 dígitos."},
    )


class PasswordResetConfirmSerializer(PasswordConfirmationMixin, serializers.Serializer):
    email = serializers.EmailField()
    reset_token = serializers.CharField(write_only=True, trim_whitespace=False)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        attrs["user"] = User.objects.get_password_reset_eligible(attrs["email"])
        self.validate_password_confirmation(attrs, user=attrs["user"])
        return attrs
