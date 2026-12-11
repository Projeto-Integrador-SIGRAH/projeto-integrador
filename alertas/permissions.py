from rest_framework import permissions  


class IsOwnerOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return (
            request.user.groups.filter(name="CIDADAO").exists()
            and obj.user == request.user
            or request.user.groups.filter(name="ADMIN").exists()
        )


class CanResolveAlerts(permissions.BasePermission):
    """
    Permite atender e finalizar alertas para quem tem a permissão
    ``alertas.can_resolve_alerts``, sem exigir ``add_alerta``.
    """

    message = "Você não tem permissão para resolver alertas."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.has_perm("alertas.can_resolve_alerts")
        )


# https://www.django-rest-framework.org/api-guide/permissions/#custom-permissions
