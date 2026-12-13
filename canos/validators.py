from django.utils import timezone
from rest_framework import serializers


def validate_data_instalacao(value):
    if value > timezone.now().date():
        raise serializers.ValidationError("A data de instalação não pode ser futura")
    return value
