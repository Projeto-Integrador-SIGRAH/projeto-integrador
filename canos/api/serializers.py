from rest_framework import serializers

from canos.models import Cano


class CanoSerializer(serializers.ModelSerializer):
    material_nome = serializers.StringRelatedField(source="material", read_only=True)
    equipe_responsavel_nome = serializers.StringRelatedField(
        source="equipe_responsavel", read_only=True
    )

    status_display = serializers.CharField(source="get_status_display", read_only=True)
    tipo_display = serializers.CharField(source="get_tipo_display", read_only=True)
    alertas_abertos = serializers.SerializerMethodField()
    possui_alerta_em_resolucao = serializers.SerializerMethodField()

    class Meta:
        model = Cano
        fields = [  # noqa: RUF012
            "id",
            "codigo",
            "coordenadas",
            "diametro_mm",
            "tipo",
            "material",
            "material_nome",
            "status",
            "equipe_responsavel",
            "equipe_responsavel_nome",
            "data_instalacao",
            "criado_em",
            "atualizado_em",
            "observacoes",
            "user",
            "status_display",
            "tipo_display",
            "alertas_abertos",
            "possui_alerta_em_resolucao",
        ]
        read_only_fields = [  # noqa: RUF012
            "id",
            "criado_em",
            "atualizado_em",
            "user",
        ]
        # https://www.django-rest-framework.org/api-guide/serializers/#specifying-fields-explicitly

    def get_alertas_abertos(self, obj):
        anotado = getattr(obj, "alertas_abertos", None)
        if anotado is not None:
            return anotado
        Alerta = obj.alertas.model
        return obj.alertas.filter(status=Alerta.Status.ENVIADO).count()

    def get_possui_alerta_em_resolucao(self, obj):
        anotado = getattr(obj, "alertas_em_resolucao", None)
        if anotado is not None:
            return anotado > 0
        Alerta = obj.alertas.model
        return obj.alertas.filter(status=Alerta.Status.EM_RESOLUCAO).exists()

    def validate_status(self, value):
        if self.instance is None or value == self.instance.status:
            return value
        Alerta = self.instance.alertas.model
        if self.instance.alertas.filter(status=Alerta.Status.EM_RESOLUCAO).exists():
            raise serializers.ValidationError(
                "Não é possível alterar o status do cano enquanto houver "
                "um alerta em resolução para ele."
            )
        return value

    def validate_codigo(self, value):
        canos = Cano.objects.filter(codigo__iexact=value)
        if self.instance is not None:
            canos = canos.exclude(pk=self.instance.pk)
        if canos.exists():
            raise serializers.ValidationError("Já existe um cano com esse código.")
        return value
