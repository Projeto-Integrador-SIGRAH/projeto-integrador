from api.views import GenericModelViewSet
from canos.models import Cano
from alertas.models import Alerta

from django.db import transaction
from rest_framework import status
from rest_framework.response import Response

from .serializers import CanoSerializer


class CanoViewSet(GenericModelViewSet):
    # https://www.django-rest-framework.org/api-guide/viewsets/#modelviewset
    queryset = Cano.objects.all()
    serializer_class = CanoSerializer

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

        # https://www.django-rest-framework.org/api-guide/generic-views/#get_serializer_classself

    def destroy(self, request, *args, **kwargs):
        cano = self.get_object()

        if cano.alertas.exists():

            with transaction.atomic():
                cano.status = Cano.Status.INATIVO
                cano.save(update_fields=["status"])

                cano.alertas.filter(
                    status__in=[
                        Alerta.Status.ENVIADO,
                        Alerta.Status.EM_RESOLUCAO,
                    ]
                ).update(status=Alerta.Status.CANCELADO)

            return Response(
                {"detail": "Cano inativado com sucesso. Os alertas em aberto foram cancelados."},
                status=status.HTTP_200_OK,
            )

        return super().destroy(request, *args, **kwargs)

    
