from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers

from alertas.models import Alerta
from canos.api.serializers import CanoSerializer
from canos.models import Cano


class AlertaSerializer(serializers.ModelSerializer):
    # https://www.django-rest-framework.org/api-guide/relations/#primarykeyrelatedfield
    cano = serializers.PrimaryKeyRelatedField(
        queryset=Cano.objects.all(), write_only=True
    )

    cano_detalhes = CanoSerializer(source="cano", read_only=True)

    class Meta:
        model = Alerta
        fields = [  # noqa: RUF012
            "id",
            "cano",
            "cano_detalhes",
            "reportado_em",
            "status",
            "gravidade",
            "titulo",
            "tipo",
            "descricao",
            "user",
        ]
        read_only_fields = [  # noqa: RUF012
            "id",
            "reportado_em",
            "user",
            "cano_detalhes",
        ]

    def validate(self, data):
        cano = data.get("cano")
        is_editing = self.instance is not None
        if not cano:
            cano = self.instance.cano if self.instance else None
        user = self.context["request"].user

        print(self.instance)

        can_not_create_alerta = Cano.objects.filter(
            Q(status=Cano.Status.INATIVO) | Q(status=Cano.Status.MANUTENCAO),
            id=cano.id,
        ).exists()

        hoje = timezone.now().date()
        limite_alerta = 5
        alerta_existente = (
            Alerta.objects.filter(cano=cano, user=user, reportado_em=hoje)
            .exclude(status=Alerta.Status.RESOLVIDO)
            .count()
            >= limite_alerta
        )

        print(f"Can create alerta: {can_not_create_alerta}")
        print(f"Alerta existente: {alerta_existente}")
        if (can_not_create_alerta and not is_editing) or alerta_existente:
            raise serializers.ValidationError(
                "Não é possível criar um alerta para este cano. Verifique se o cano está em operação ou manutenção e se você já não atingiu o limite de alertas para hoje."
            )

        return data

    # https://www.django-rest-framework.org/api-guide/serializers/#object-level-validation
    # https://www.django-rest-framework.org/api-guide/serializers/#field-level-validation
