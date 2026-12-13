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

    status_display = serializers.CharField(source="get_status_display", read_only=True)
    tipo_display = serializers.CharField(source="get_tipo_display", read_only=True)
    gravidade_display = serializers.CharField(
        source="get_gravidade_display", read_only=True
    )

    class Meta:
        model = Alerta
        fields = [  # noqa: RUF012
            "id",
            "cano",
            "cano_detalhes",
            "reportado_em",
            "resolvido_em",
            "status",
            "gravidade",
            "titulo",
            "tipo",
            "descricao",
            "user",
            "status_display",
            "tipo_display",
            "gravidade_display",
        ]
        read_only_fields = [  # noqa: RUF012
            "id",
            "reportado_em",
            "resolvido_em",
            "status",
            "user",
            "cano_detalhes",
        ]

    def validate(self, data):
        cano = data.get("cano")
        is_editing = self.instance is not None
        if not cano:
            cano = self.instance.cano if self.instance else None
        user = self.context["request"].user

        if is_editing:
            return self.validate_edicao(data)

        can_not_create_alerta = Cano.objects.filter(
            Q(status=Cano.Status.INATIVO) | Q(status=Cano.Status.MANUTENCAO),
            id=cano.id,
        ).exists()

        hoje = timezone.localdate()
        limite_alerta = 5
        alerta_existente = (
            Alerta.objects.filter(cano=cano, user=user, reportado_em__date=hoje)
            .exclude(status=Alerta.Status.RESOLVIDO)
            .count()
            >= limite_alerta
        )

        if can_not_create_alerta or alerta_existente:
            raise serializers.ValidationError(
                "Não é possível criar um alerta para este cano. Verifique se o cano está em operação ou manutenção e se você já não atingiu o limite de alertas para hoje."
            )

        return data

    def validate_edicao(self, data):
        if self.instance.status != Alerta.Status.ENVIADO:
            raise serializers.ValidationError(
                "Só é possível editar alertas com status Enviado."
            )

        novo_cano = data.get("cano")
        if novo_cano and novo_cano.pk != self.instance.cano_id:
            raise serializers.ValidationError(
                "Não é possível mover o alerta para um cano diferente do original."
            )

        return data

    # https://www.django-rest-framework.org/api-guide/serializers/#object-level-validation
    # https://www.django-rest-framework.org/api-guide/serializers/#field-level-validation
