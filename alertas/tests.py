from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from alertas.models import Alerta
from canos.models import Cano, Equipe, Material
from user.models import User
from user.permissions import GROUPS_TYPE


class AlertaAPITests(TestCase):
    """
    Testes básicos da API de alertas.

    Os grupos ADMIN e CIDADAO são os criados pelo post_migrate
    (user.permissions.configure_role_groups), então os testes também
    conferem se as permissões dos grupos estão configuradas.
    """

    @classmethod
    def setUpTestData(cls):
        cls.admin_group = Group.objects.get(name=GROUPS_TYPE.ADMIN)
        cls.cidadao_group = Group.objects.get(name=GROUPS_TYPE.CIDADAO)

        cls.admin = User.objects.create_user(
            nome="Administrador",
            email="admin@example.com",
            username="admin@example.com",
            password="StrongPass123!",
            is_active=True,
            is_approved=True,
        )
        cls.admin.groups.add(cls.admin_group)

        cls.cidadao = User.objects.create_user(
            nome="Cidadão",
            email="cidadao@example.com",
            username="cidadao@example.com",
            password="StrongPass123!",
            is_active=True,
            is_approved=True,
        )
        cls.cidadao.groups.add(cls.cidadao_group)

        cls.outro_cidadao = User.objects.create_user(
            nome="Outro Cidadão",
            email="outro@example.com",
            username="outro@example.com",
            password="StrongPass123!",
            is_active=True,
            is_approved=True,
        )
        cls.outro_cidadao.groups.add(cls.cidadao_group)

        cls.material = Material.objects.create(tipo="PVC")
        cls.equipe = Equipe.objects.create(nome="Equipe de manutenção")

    def setUp(self):
        self.client = APIClient()
        self.list_url = reverse("api:alerta-list")
        self.cano = Cano.objects.create(
            codigo="CANO-001",
            coordenadas="[[-5.7900, -38.2000], [-5.7910, -38.2010]]",
            diametro_mm=100,
            material=self.material,
            equipe_responsavel=self.equipe,
            status=Cano.Status.DISPONIVEL,
            data_instalacao=timezone.now().date(),
            user=self.admin,
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def get_alerta_data(self, **overrides):
        data = {
            "cano": self.cano.pk,
            "titulo": "Vazamento na rua",
            "tipo": Alerta.Tipo.VAZAMENTO,
            "gravidade": Alerta.Gravidade.ALTA,
            "descricao": "Há um vazamento grande perto da esquina da rua.",
        }
        data.update(overrides)
        return data

    def create_alerta(self, user=None, **overrides):
        self.authenticate(user or self.cidadao)
        return self.client.post(
            self.list_url, self.get_alerta_data(**overrides), format="json"
        )

    def create_alerta_db(self, user=None, **overrides):
        data = {
            "cano": self.cano,
            "titulo": "Alerta",
            "descricao": "Descrição com pelo menos vinte caracteres.",
            "user": user or self.cidadao,
        }
        data.update(overrides)
        return Alerta.objects.create(**data)

    def detail_url(self, alerta_id):
        return reverse("api:alerta-detail", kwargs={"pk": alerta_id})

    def action_url(self, alerta_id, action):
        return reverse(f"api:alerta-{action}", kwargs={"pk": alerta_id})

    def test_cidadao_can_create_alerta(self):
        response = self.create_alerta()

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        alerta = Alerta.objects.get(pk=response.data["id"])
        self.assertEqual(alerta.user, self.cidadao)
        self.assertEqual(alerta.cano, self.cano)
        self.assertEqual(alerta.status, Alerta.Status.ENVIADO)
        self.assertEqual(response.data["cano_detalhes"]["codigo"], "CANO-001")

    def test_admin_cannot_create_alerta(self):
        response = self.create_alerta(user=self.admin)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Alerta.objects.exists())

    def test_unauthenticated_cannot_create_alerta(self):
        response = self.client.post(
            self.list_url, self.get_alerta_data(), format="json"
        )

        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )
        self.assertFalse(Alerta.objects.exists())

    def test_cannot_create_alerta_with_short_descricao(self):
        response = self.create_alerta(descricao="curta")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("descricao", response.data)

    def test_cannot_create_alerta_for_cano_em_manutencao(self):
        self.cano.status = Cano.Status.MANUTENCAO
        self.cano.save()

        response = self.create_alerta()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Alerta.objects.exists())

    def test_cannot_create_alerta_for_cano_inativo(self):
        self.cano.status = Cano.Status.INATIVO
        self.cano.save()

        response = self.create_alerta()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Alerta.objects.exists())

    def test_daily_limit_of_alertas_per_cano(self):
        for _ in range(5):
            self.create_alerta_db()

        response = self.create_alerta()

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Alerta.objects.count(), 5)

    # Listagem e edição

    def test_cidadao_and_admin_can_list_alertas(self):
        self.create_alerta_db()

        for user in (self.cidadao, self.admin):
            self.authenticate(user)
            response = self.client.get(self.list_url)
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(len(response.data), 1)

    def test_owner_can_update_alerta(self):
        alerta = self.create_alerta_db()
        self.authenticate(self.cidadao)

        response = self.client.patch(
            self.detail_url(alerta.pk), {"titulo": "Novo título"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        alerta.refresh_from_db()
        self.assertEqual(alerta.titulo, "Novo título")

    def test_other_cidadao_cannot_update_alerta(self):
        alerta = self.create_alerta_db()
        self.authenticate(self.outro_cidadao)

        response = self.client.patch(
            self.detail_url(alerta.pk), {"titulo": "Tentativa"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        alerta.refresh_from_db()
        self.assertEqual(alerta.titulo, "Alerta")

    # Atender / finalizar

    def test_admin_can_atender_alerta(self):
        alerta = self.create_alerta_db()
        self.authenticate(self.admin)

        response = self.client.post(self.action_url(alerta.pk, "atender"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        alerta.refresh_from_db()
        self.cano.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.EM_RESOLUCAO)
        self.assertEqual(self.cano.status, Cano.Status.MANUTENCAO)

    def test_admin_can_resolver_alerta_em_resolucao(self):
        alerta = self.create_alerta_db(status=Alerta.Status.EM_RESOLUCAO)
        self.cano.status = Cano.Status.MANUTENCAO
        self.cano.save()
        self.authenticate(self.admin)

        response = self.client.post(self.action_url(alerta.pk, "resolver"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        alerta.refresh_from_db()
        self.cano.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.RESOLVIDO)
        self.assertEqual(self.cano.status, Cano.Status.DISPONIVEL)

    def test_resolver_mantem_cano_em_manutencao_com_outro_alerta_em_resolucao(self):
        alerta = self.create_alerta_db(status=Alerta.Status.EM_RESOLUCAO)
        outro = self.create_alerta_db(status=Alerta.Status.EM_RESOLUCAO)
        self.cano.status = Cano.Status.MANUTENCAO
        self.cano.save()
        self.authenticate(self.admin)

        response = self.client.post(self.action_url(alerta.pk, "resolver"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        alerta.refresh_from_db()
        self.cano.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.RESOLVIDO)
        self.assertEqual(self.cano.status, Cano.Status.MANUTENCAO)

        response = self.client.post(self.action_url(outro.pk, "resolver"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.cano.refresh_from_db()
        self.assertEqual(self.cano.status, Cano.Status.DISPONIVEL)

    def test_cannot_resolver_alerta_not_atendido(self):
        alerta = self.create_alerta_db()
        self.authenticate(self.admin)

        response = self.client.post(self.action_url(alerta.pk, "resolver"))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        alerta.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.ENVIADO)

    def test_cannot_atender_alerta_twice(self):
        alerta = self.create_alerta_db(status=Alerta.Status.EM_RESOLUCAO)
        self.authenticate(self.admin)

        response = self.client.post(self.action_url(alerta.pk, "atender"))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cidadao_cannot_atender_or_resolver_alerta(self):
        alerta = self.create_alerta_db()
        self.authenticate(self.cidadao)

        response = self.client.post(self.action_url(alerta.pk, "atender"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        alerta.status = Alerta.Status.EM_RESOLUCAO
        alerta.save()

        response = self.client.post(self.action_url(alerta.pk, "resolver"))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        alerta.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.EM_RESOLUCAO)

    def test_admin_does_not_have_add_alerta_permission(self):
        self.assertTrue(self.admin.has_perm("alertas.can_resolve_alerts"))
        self.assertFalse(self.admin.has_perm("alertas.add_alerta"))

    def test_admin_group_gets_alertas_permission_even_with_stale_user_permission(self):
        """
        "can_resolve_alerts" já existiu no app "user". Se essa permissão antiga
        continuar no banco, o grupo ADMIN ainda deve receber a do app "alertas".
        """
        from django.contrib.auth.models import Permission
        from django.contrib.contenttypes.models import ContentType

        from user.permissions import configure_role_groups

        Permission.objects.create(
            codename="can_resolve_alerts",
            name="Pode resolver alertas",
            content_type=ContentType.objects.get_for_model(User),
        )

        configure_role_groups(using="default")

        admin = User.objects.get(pk=self.admin.pk)
        self.assertTrue(admin.has_perm("alertas.can_resolve_alerts"))
        self.assertFalse(admin.has_perm("alertas.add_alerta"))

    # --- Exclusão de alertas (PR #68) ---

    def test_owner_can_delete_alerta_enviado(self):
        alerta = self.create_alerta_db()
        self.authenticate(self.cidadao)

        response = self.client.delete(self.detail_url(alerta.id))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Alerta.objects.filter(pk=alerta.pk).exists())

    def test_owner_cannot_delete_alerta_after_status_change(self):
        for status_alerta in (
            Alerta.Status.EM_RESOLUCAO,
            Alerta.Status.RESOLVIDO,
            Alerta.Status.CANCELADO,
        ):
            with self.subTest(status=status_alerta):
                alerta = self.create_alerta_db(status=status_alerta)
                self.authenticate(self.cidadao)

                response = self.client.delete(self.detail_url(alerta.id))

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertTrue(Alerta.objects.filter(pk=alerta.pk).exists())

    def test_other_cidadao_cannot_delete_alerta(self):
        alerta = self.create_alerta_db()
        self.authenticate(self.outro_cidadao)

        response = self.client.delete(self.detail_url(alerta.id))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Alerta.objects.filter(pk=alerta.pk).exists())

    def test_admin_cannot_delete_alerta(self):
        alerta = self.create_alerta_db()
        self.authenticate(self.admin)

        response = self.client.delete(self.detail_url(alerta.id))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Alerta.objects.filter(pk=alerta.pk).exists())

    def test_only_cidadao_group_has_delete_alerta_permission(self):
        self.assertTrue(self.cidadao.has_perm("alertas.delete_alerta"))
        self.assertFalse(self.admin.has_perm("alertas.delete_alerta"))

    # --- Edição de alertas: só enquanto ENVIADO (PR #68) ---

    def test_owner_cannot_update_alerta_after_status_change(self):
        for status_alerta in (
            Alerta.Status.EM_RESOLUCAO,
            Alerta.Status.RESOLVIDO,
            Alerta.Status.CANCELADO,
        ):
            with self.subTest(status=status_alerta):
                alerta = self.create_alerta_db(status=status_alerta)
                self.authenticate(self.cidadao)

                response = self.client.patch(
                    self.detail_url(alerta.id),
                    {"titulo": "Título alterado"},
                    format="json",
                )

                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                alerta.refresh_from_db()
                self.assertEqual(alerta.titulo, "Alerta")

    def test_owner_cannot_change_alerta_status(self):
        alerta = self.create_alerta_db(status=Alerta.Status.EM_RESOLUCAO)
        self.authenticate(self.cidadao)

        # Voltar para ENVIADO permitiria excluir o alerta depois.
        response = self.client.patch(
            self.detail_url(alerta.id), {"status": "ENVIADO"}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        alerta.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.EM_RESOLUCAO)

    def test_status_is_ignored_when_editing_alerta_enviado(self):
        alerta = self.create_alerta_db()
        self.authenticate(self.cidadao)

        response = self.client.patch(
            self.detail_url(alerta.id),
            {"status": "RESOLVIDO", "titulo": "Novo título"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        alerta.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.ENVIADO)
        self.assertEqual(alerta.titulo, "Novo título")

    def test_status_is_ignored_when_creating_alerta(self):
        response = self.create_alerta(status=Alerta.Status.RESOLVIDO)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], Alerta.Status.ENVIADO)

    def test_cannot_move_alerta_to_other_cano(self):
        alerta = self.create_alerta_db()
        cano = Cano.objects.create(
            codigo="CANO-002",
            coordenadas="[[-5.7920, -38.2020], [-5.7930, -38.2030]]",
            diametro_mm=100,
            material=self.material,
            equipe_responsavel=self.equipe,
            status=Cano.Status.DISPONIVEL,
            data_instalacao=timezone.now().date(),
            user=self.admin,
        )
        self.authenticate(self.cidadao)

        response = self.client.patch(
            self.detail_url(alerta.id), {"cano": cano.pk}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        alerta.refresh_from_db()
        self.assertEqual(alerta.cano, self.cano)

    def test_cannot_atender_alerta_cancelado(self):
        alerta = self.create_alerta_db(status=Alerta.Status.CANCELADO)
        self.authenticate(self.admin)

        response = self.client.post(self.action_url(alerta.id, "atender"))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        alerta.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.CANCELADO)
