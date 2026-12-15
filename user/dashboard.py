from django.contrib.auth import get_user_model

from alertas.models import Alerta
from canos.models import Cano
from user.permissions import GROUPS_TYPE

LAST_PIPES_LIMIT = 5
STATUS_CANOS_ATIVOS = (Cano.Status.OPERACAO, Cano.Status.DISPONIVEL)


def get_dashboard_context():
    alertas_pendentes = Alerta.objects.filter(status__in=Alerta.STATUS_ABERTOS)

    return {
        "canos_ativos": Cano.objects.filter(status__in=STATUS_CANOS_ATIVOS).count(),
        "alertas_pendentes": alertas_pendentes.count(),
        "canos_manutencao": Cano.objects.filter(status=Cano.Status.MANUTENCAO).count(),
        "alertas_gravidade_alta": alertas_pendentes.filter(
            gravidade=Alerta.Gravidade.ALTA
        ).count(),
        "aprovacoes_pendentes": get_user_model()
        .objects.filter(
            groups__name=GROUPS_TYPE.ADMIN, is_approved=False, is_rejected=False
        )
        .distinct()
        .count(),
        "ultimos_canos": Cano.objects.select_related("material").order_by("-criado_em")[
            :LAST_PIPES_LIMIT
        ],
    }
