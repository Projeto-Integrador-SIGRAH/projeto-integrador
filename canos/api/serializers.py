from rest_framework import serializers

from canos.models import Cano


class CanoSerializer(serializers.ModelSerializer):
    material_nome = serializers.StringRelatedField(source="material", read_only=True)
    equipe_responsavel_nome = serializers.StringRelatedField(
        source="equipe_responsavel", read_only=True
    )

    status_display = serializers.CharField(source="get_status_display", read_only=True)
    tipo_display = serializers.CharField(source="get_tipo_display", read_only=True)

    class Meta:
        model = Cano
        fields = [  # noqa: RUF012
            "id",
            "codigo",
            "coordenadas",
            "diametro",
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
        ]
        read_only_fields = [  # noqa: RUF012
            "id",
            "criado_em",
            "atualizado_em",
            "user",
        ]
        # https://www.django-rest-framework.org/api-guide/serializers/#specifying-fields-explicitly

    def validate_codigo(self, value):
        canos = Cano.objects.filter(codigo__iexact=value)
        if self.instance is not None:
            canos = canos.exclude(pk=self.instance.pk)
        if canos.exists():
            raise serializers.ValidationError("Já existe um cano com esse código.")
        return value
