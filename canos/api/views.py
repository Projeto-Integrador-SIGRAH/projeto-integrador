from django.db.models import Count, Q
from rest_framework import status
from rest_framework.response import Response

from alertas.models import Alerta
from api.views import GenericModelViewSet
from canos.models import Cano

from .serializers import CanoSerializer


class CanoViewSet(GenericModelViewSet):
    # https://www.django-rest-framework.org/api-guide/viewsets/#modelviewset
    queryset = Cano.objects.annotate(
        alertas_abertos=Count(
            "alertas", filter=Q(alertas__status=Alerta.Status.ENVIADO)
        ),
        alertas_em_resolucao=Count(
            "alertas", filter=Q(alertas__status=Alerta.Status.EM_RESOLUCAO)
        ),
    )
    serializer_class = CanoSerializer

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

        # https://www.django-rest-framework.org/api-guide/generic-views/#get_serializer_classself

    def destroy(self, request, *args, **kwargs):
        cano = self.get_object()

        if not cano.alertas.exists():
            return super().destroy(request, *args, **kwargs)

        # Cano com alertas não é apagado: é inativado e os alertas em aberto
        # são cancelados (ver Cano.save).
        cano.inativar()

        return Response(
            {
                "detail": "Cano inativado com sucesso. "
                "Os alertas em aberto foram cancelados."
            },
            status=status.HTTP_200_OK,
        )
