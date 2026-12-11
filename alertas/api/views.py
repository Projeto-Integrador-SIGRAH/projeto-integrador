from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import DjangoModelPermissions, IsAuthenticated
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied

from alertas.models import Alerta
from alertas.permissions import CanResolveAlerts, IsOwnerOrReadOnly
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

    resolve_actions = ("atender", "resolver")

    def get_permissions(self):
        if self.action in self.resolve_actions:
            return [IsAuthenticated(), CanResolveAlerts()]
        return super().get_permissions()

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=["post"])
    def atender(self, request, pk=None):
        alerta = self.get_object()

        if alerta.status != Alerta.Status.ENVIADO:
            raise ValidationError("Não é possível atender esse alerta.")

        cano = alerta.cano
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
        alerta = self.get_object()

        if alerta.status != Alerta.Status.EM_RESOLUCAO:
            raise ValidationError("Não é possível resolver esse alerta.")

        cano = alerta.cano
        cano.status = Cano.Status.DISPONIVEL
        cano.save(update_fields=["status"])

        alerta.status = Alerta.Status.RESOLVIDO
        alerta.save(update_fields=["status"])

        return Response(
            {"detail": "Alerta Resolvido com sucesso."},
            status=status.HTTP_200_OK,
        )

    def destroy(self, request, *args, **kwargs):
        alerta = self.get_object()

        if alerta.user_id != request.user.id:
            raise PermissionDenied(
                "Você só pode excluir alertas criados por você."
            )

        if alerta.status != Alerta.Status.ENVIADO:
            raise ValidationError(
                "Só é possível excluir alertas com status ENVIADO."
            )

        return super().destroy(request, *args, **kwargs)