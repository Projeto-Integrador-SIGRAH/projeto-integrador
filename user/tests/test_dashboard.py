from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from alertas.models import Alerta
from canos.models import Cano, Equipe, Material
from user.dashboard import get_dashboard_context


class DashboardContextTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="cidadao", email="cidadao@example.com", password="senha"
        )
        self.user.groups.add(Group.objects.get_or_create(name="CIDADAO")[0])
        self.material = Material.objects.create(tipo="PVC")
        self.equipe = Equipe.objects.create(nome="Equipe 1")
        self.cano = self.criar_cano("A-1042", Cano.Status.OPERACAO)

    def criar_cano(self, codigo, status):
        return Cano.objects.create(
            codigo=codigo,
            coordenadas="[]",
            diametro_mm=75,
            material=self.material,
            equipe_responsavel=self.equipe,
            data_instalacao=timezone.now().date(),
            user=self.user,
            status=status,
        )

    def criar_alerta(self, status, gravidade):
        return Alerta.objects.create(
            cano=self.cano,
            descricao="Vazamento identificado no trecho principal.",
            user=self.user,
            status=status,
            gravidade=gravidade,
        )

    def test_cards_de_canos(self):
        self.criar_cano("B-1", Cano.Status.DISPONIVEL)
        self.criar_cano("C-1", Cano.Status.MANUTENCAO)
        self.criar_cano("D-1", Cano.Status.INATIVO)
        contexto = get_dashboard_context()
        self.assertEqual(contexto["canos_ativos"], 2)
        self.assertEqual(contexto["canos_manutencao"], 1)

    def test_cards_de_alertas_contam_so_os_abertos(self):
        self.criar_alerta(Alerta.Status.ENVIADO, Alerta.Gravidade.ALTA)
        self.criar_alerta(Alerta.Status.EM_RESOLUCAO, Alerta.Gravidade.BAIXA)
        self.criar_alerta(Alerta.Status.RESOLVIDO, Alerta.Gravidade.ALTA)
        self.criar_alerta(Alerta.Status.CANCELADO, Alerta.Gravidade.ALTA)
        contexto = get_dashboard_context()
        self.assertEqual(contexto["alertas_pendentes"], 2)
        self.assertEqual(contexto["alertas_gravidade_alta"], 1)

    def test_ultimos_canos(self):
        for indice in range(6):
            self.criar_cano(f"N-{indice}", Cano.Status.DISPONIVEL)
        codigos = [cano.codigo for cano in get_dashboard_context()["ultimos_canos"]]
        self.assertEqual(codigos, ["N-5", "N-4", "N-3", "N-2", "N-1"])

    @override_settings(
        STORAGES={
            **settings.STORAGES,
            "staticfiles": {
                "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
            },
        }
    )
    def test_painel_renderiza_para_admin(self):
        self.client.force_login(
            get_user_model().objects.create_superuser(
                username="root", email="root@example.com", password="senha"
            )
        )
        response = self.client.get(reverse("user:painel"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "A-1042")
        self.assertContains(response, 'data-codigo="EM_OPERACAO"')
