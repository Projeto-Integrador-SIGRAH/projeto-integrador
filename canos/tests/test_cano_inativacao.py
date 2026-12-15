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


class CanoInativacaoTests(TestCase):
    """
    Exclusão de cano (PR #68):
    - sem alertas: o cano é apagado;
    - com alertas: o cano é inativado e os alertas em aberto são cancelados.

    O cancelamento fica em Cano.save, então vale também quando o status vira
    INATIVO pela edição. Usa os grupos criados pelo post_migrate.
    """

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_user(
            nome="Administrador",
            email="admin@example.com",
            username="admin@example.com",
            password="StrongPass123!",
            is_active=True,
            is_approved=True,
        )
        cls.admin.groups.add(Group.objects.get(name=GROUPS_TYPE.ADMIN))

        cls.cidadao = User.objects.create_user(
            nome="Cidadão",
            email="cidadao@example.com",
            username="cidadao@example.com",
            password="StrongPass123!",
            is_active=True,
            is_approved=True,
        )
        cls.cidadao.groups.add(Group.objects.get(name=GROUPS_TYPE.CIDADAO))

        cls.material = Material.objects.create(tipo="PVC")
        cls.equipe = Equipe.objects.create(nome="Equipe de manutenção")

    def setUp(self):
        self.client = APIClient()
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

    def detail_url(self, cano=None):
        return reverse("api:cano-detail", kwargs={"pk": (cano or self.cano).pk})

    def create_alerta(self, status_alerta=Alerta.Status.ENVIADO, cano=None):
        return Alerta.objects.create(
            cano=cano or self.cano,
            titulo="Alerta",
            descricao="Descrição com pelo menos vinte caracteres.",
            user=self.cidadao,
            status=status_alerta,
        )

    def create_alertas_em_todos_os_status(self):
        return {
            status_alerta: self.create_alerta(status_alerta)
            for status_alerta in Alerta.Status.values
        }

    def assert_alertas_cancelados(self, alertas):
        """Abertos viram CANCELADO; RESOLVIDO e CANCELADO não mudam."""
        esperado = {
            Alerta.Status.ENVIADO: Alerta.Status.CANCELADO,
            Alerta.Status.EM_RESOLUCAO: Alerta.Status.CANCELADO,
            Alerta.Status.RESOLVIDO: Alerta.Status.RESOLVIDO,
            Alerta.Status.CANCELADO: Alerta.Status.CANCELADO,
        }
        for status_inicial, alerta in alertas.items():
            with self.subTest(status_inicial=status_inicial):
                alerta.refresh_from_db()
                self.assertEqual(alerta.status, esperado[status_inicial])

    # --- DELETE ---

    def test_delete_cano_sem_alertas_apaga_o_cano(self):
        self.client.force_authenticate(self.admin)

        response = self.client.delete(self.detail_url())

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Cano.objects.filter(pk=self.cano.pk).exists())

    def test_delete_cano_com_alertas_inativa_e_cancela_os_abertos(self):
        alertas = self.create_alertas_em_todos_os_status()
        self.client.force_authenticate(self.admin)

        response = self.client.delete(self.detail_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.cano.refresh_from_db()
        self.assertEqual(self.cano.status, Cano.Status.INATIVO)
        self.assert_alertas_cancelados(alertas)

    def test_delete_cano_so_com_alerta_resolvido_inativa(self):
        alerta = self.create_alerta(Alerta.Status.RESOLVIDO)
        self.client.force_authenticate(self.admin)

        response = self.client.delete(self.detail_url())

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.cano.refresh_from_db()
        self.assertEqual(self.cano.status, Cano.Status.INATIVO)
        alerta.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.RESOLVIDO)

    def test_delete_nao_afeta_alertas_de_outros_canos(self):
        outro_cano = Cano.objects.create(
            codigo="CANO-002",
            coordenadas="[[-5.7920, -38.2020], [-5.7930, -38.2030]]",
            diametro_mm=100,
            material=self.material,
            equipe_responsavel=self.equipe,
            data_instalacao=timezone.now().date(),
            user=self.admin,
        )
        self.create_alerta()
        alerta_outro_cano = self.create_alerta(cano=outro_cano)
        self.client.force_authenticate(self.admin)

        self.client.delete(self.detail_url())

        alerta_outro_cano.refresh_from_db()
        self.assertEqual(alerta_outro_cano.status, Alerta.Status.ENVIADO)
        outro_cano.refresh_from_db()
        self.assertEqual(outro_cano.status, Cano.Status.DISPONIVEL)

    def test_cidadao_nao_exclui_cano_com_alertas(self):
        alerta = self.create_alerta()
        self.client.force_authenticate(self.cidadao)

        response = self.client.delete(self.detail_url())

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.cano.refresh_from_db()
        self.assertEqual(self.cano.status, Cano.Status.DISPONIVEL)
        alerta.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.ENVIADO)

    # --- Mudança de status pela edição ---

    def test_patch_status_inativo_cancela_os_alertas_abertos(self):
        alertas = {
            status_alerta: self.create_alerta(status_alerta)
            for status_alerta in Alerta.Status.values
            if status_alerta != Alerta.Status.EM_RESOLUCAO
        }
        self.client.force_authenticate(self.admin)

        response = self.client.patch(
            self.detail_url(), {"status": Cano.Status.INATIVO}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assert_alertas_cancelados(alertas)

    def test_nao_altera_status_com_alerta_em_resolucao(self):
        alerta = self.create_alerta(Alerta.Status.EM_RESOLUCAO)
        self.cano.status = Cano.Status.MANUTENCAO
        self.cano.save()
        self.client.force_authenticate(self.admin)

        for novo_status in (Cano.Status.DISPONIVEL, Cano.Status.INATIVO):
            with self.subTest(novo_status=novo_status):
                response = self.client.patch(
                    self.detail_url(), {"status": novo_status}, format="json"
                )
                self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
                self.assertIn("status", response.data)

        self.cano.refresh_from_db()
        alerta.refresh_from_db()
        self.assertEqual(self.cano.status, Cano.Status.MANUTENCAO)
        self.assertEqual(alerta.status, Alerta.Status.EM_RESOLUCAO)

    def test_edita_outros_campos_com_alerta_em_resolucao(self):
        self.create_alerta(Alerta.Status.EM_RESOLUCAO)
        self.cano.status = Cano.Status.MANUTENCAO
        self.cano.save()
        self.client.force_authenticate(self.admin)

        response = self.client.patch(
            self.detail_url(),
            {"status": Cano.Status.MANUTENCAO, "diametro_mm": 150},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["possui_alerta_em_resolucao"])
        self.cano.refresh_from_db()
        self.assertEqual(self.cano.diametro_mm, 150)

    def test_patch_para_outro_status_nao_cancela_alertas(self):
        alerta = self.create_alerta()
        self.client.force_authenticate(self.admin)

        response = self.client.patch(
            self.detail_url(), {"status": Cano.Status.MANUTENCAO}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        alerta.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.ENVIADO)

    def test_cano_inativado_pode_ter_status_editado(self):
        alerta = self.create_alerta()
        self.client.force_authenticate(self.admin)
        self.client.delete(self.detail_url())

        response = self.client.patch(
            self.detail_url(), {"status": Cano.Status.DISPONIVEL}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.cano.refresh_from_db()
        self.assertEqual(self.cano.status, Cano.Status.DISPONIVEL)
        # Reativar o cano não reabre os alertas cancelados.
        alerta.refresh_from_db()
        self.assertEqual(alerta.status, Alerta.Status.CANCELADO)

    def test_cano_inativo_nao_aceita_alerta_novo(self):
        self.cano.inativar()
        self.client.force_authenticate(self.cidadao)

        response = self.client.post(
            reverse("api:alerta-list"),
            {
                "cano": self.cano.pk,
                "titulo": "Vazamento",
                "tipo": Alerta.Tipo.VAZAMENTO,
                "descricao": "Há um vazamento grande perto da esquina da rua.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    # --- Model ---

    def test_inativar_cancela_alertas_abertos(self):
        alertas = self.create_alertas_em_todos_os_status()

        self.cano.inativar()

        self.cano.refresh_from_db()
        self.assertEqual(self.cano.status, Cano.Status.INATIVO)
        self.assert_alertas_cancelados(alertas)

    def test_atender_alerta_nao_cancela_outros_alertas(self):
        alerta = self.create_alerta()
        outro = self.create_alerta()
        self.client.force_authenticate(self.admin)

        response = self.client.post(
            reverse("api:alerta-atender", kwargs={"pk": alerta.pk})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        outro.refresh_from_db()
        self.assertEqual(outro.status, Alerta.Status.ENVIADO)
