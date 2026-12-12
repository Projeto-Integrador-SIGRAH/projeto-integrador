from django.contrib.auth.models import Group, Permission


class GROUPS_TYPE:
    CIDADAO = "CIDADAO"
    ADMIN = "ADMIN"


CANO_PERMISSIONS = {
    "add_cano": "Pode adicionar cano",
    "change_cano": "Pode alterar cano",
    "delete_cano": "Pode deletar cano",
    "view_cano": "Pode visualizar cano",
}


GROUPS_PERMISSIONS = {
    GROUPS_TYPE.CIDADAO: [
        "canos.view_cano",
        "alertas.add_alerta",
        "alertas.view_alerta",
        "alertas.change_alerta",
        "alertas.delete_alerta",
    ],
    GROUPS_TYPE.ADMIN: [
        "user.add_user",
        "user.approve_administrator",
        "user.can_access_admin_panel",
        "user.can_access_admin_management",
        "canos.add_cano",
        "canos.change_cano",
        "canos.delete_cano",
        "canos.view_cano",
        "alertas.can_resolve_alerts",
    ],
}


def configure_role_groups(*, using):
    permissions = Permission.objects.using(using).select_related("content_type")
    permissions_by_name = {
        f"{permission.content_type.app_label}.{permission.codename}": permission
        for permission in permissions
    }

    for group_name, permission_names in GROUPS_PERMISSIONS.items():
        group, _ = Group.objects.using(using).get_or_create(name=group_name)
        group.permissions.set(
            [
                permissions_by_name[name]
                for name in permission_names
                if name in permissions_by_name
            ]
        )


class CustomPermissionClass:
    def has_permission(self, user, permission_codename):
        if user.is_superuser:
            return True

        return user.has_perm(f"user.{permission_codename}")
