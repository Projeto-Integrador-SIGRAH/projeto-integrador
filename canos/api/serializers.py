from rest_framework import serializers

from canos.models import Cano


class CanoSerializer(serializers.ModelSerializer):
    equipe_responsavel = serializers.StringRelatedField()
    material = serializers.StringRelatedField()

    class Meta:
        model = Cano
        fields = [  # noqa: RUF012
            "id",
            "codigo",
            "coordenadas",
            "diametro",
            "tipo",
            "material",
            "status",
            "equipe_responsavel",
            "data_instalacao",
            "criado_em",
            "atualizado_em",
            "observacoes",
            "user",
        ]
        read_only_fields = [  # noqa: RUF012
            "id",
            "criado_em",
            "atualizado_em",
            "user",
        ]
        # https://www.django-rest-framework.org/api-guide/serializers/#specifying-fields-explicitly
