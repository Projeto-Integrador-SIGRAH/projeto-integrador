from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import DjangoModelPermissions, IsAuthenticated
from rest_framework.response import Response

from alertas.models import Alerta
from alertas.permissions import IsOwnerOrReadOnly
from api.views import GenericModelViewSet
from canos.models import Cano

from .serializers import AlertaSerializer


class AlertaViewSet(GenericModelViewSet):
    model = Alerta
    queryset = Alerta.objects.all()
    serializer_class = AlertaSerializer
    permission_classes = [  # noqa: RUF012
        IsAuthenticated,
        DjangoModelPermissions,
        IsOwnerOrReadOnly,
    ]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def _check_can_resolve_alerts_permission(self):
        if not self.request.user.has_perm("alertas.can_resolve_alerts"):
            raise PermissionDenied("Você não tem permissão para resolver alertas.")

    @action(detail=True, methods=["post"])
    def atender(self, request, pk=None):
        self._check_can_resolve_alerts_permission()

        alerta = self.get_object()

        if alerta.status != Alerta.Status.ENVIADO:
            raise ValidationError("Não é possível atender esse alerta.")

        cano = Cano.objects.filter(id=alerta.cano.id).first()

        cano.status = Cano.Status.MANUTENCAO
        cano.save(update_fields=["status"])

        alerta.status = Alerta.Status.EM_RESOLUCAO
        alerta.save(update_fields=["status"])

        return Response(
            {"detail": "Alerta Atendido com sucesso."},
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def resolver(self, request, pk=None):
        self._check_can_resolve_alerts_permission()

        alerta = self.get_object()

        if alerta.status != Alerta.Status.EM_RESOLUCAO:
            raise ValidationError("Não é possível resolver esse alerta.")

        cano = Cano.objects.filter(id=alerta.cano.id).first()

        cano.status = Cano.Status.DISPONIVEL
        cano.save(update_fields=["status"])
        alerta.status = Alerta.Status.RESOLVIDO
        alerta.save(update_fields=["status"])

        return Response(
            {"detail": "Alerta Resolvido com sucesso."},
            status=status.HTTP_200_OK,
        )
