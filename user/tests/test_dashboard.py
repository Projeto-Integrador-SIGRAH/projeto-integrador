from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone

from alertas.models import Alerta
from canos.models import Cano, Equipe, Material
from user.dashboard import get_dashboard_context


class DashboardContextTests(TestCase):
    def setUp(self):
        self.now = timezone.now()
        self.cidadaos, _ = Group.objects.get_or_create(name="CIDADAO")
        self.admins, _ = Group.objects.get_or_create(name="ADMIN")
        self.user = get_user_model().objects.create_user(username="cidadao", email="cidadao@example.com", password="senha")
        self.user.groups.add(self.cidadaos)
        self.admin = get_user_model().objects.create_user(username="admin", email="admin@example.com", password="senha", is_approved=False)
        self.admin.groups.add(self.admins)
        self.cano = Cano.objects.create(codigo="A-1042", coordenadas="[]", diametro=75, material=Material.objects.create(tipo="PVC"), equipe_responsavel=Equipe.objects.create(nome="Equipe 1"), data_instalacao=self.now.date(), user=self.user)

    def test_cards_and_recent_pipes_use_database_values(self):
        context = get_dashboard_context(self.now)
        self.assertEqual(context["total_canos"], 1)
        self.assertEqual(context["cidadaos_cadastrados"], 1)
        self.assertEqual(context["aprovacoes_pendentes"], 1)
        self.assertEqual(next(iter(context["ultimos_canos"])).codigo, "A-1042")

    def test_alert_insight_calculates_rate_variation_and_average_time(self):
        alerta = Alerta.objects.create(cano=self.cano, descricao="Vazamento identificado no trecho principal.", user=self.user)
        alerta.reportado_em = self.now - timedelta(days=2, hours=4)
        alerta.status = Alerta.Status.RESOLVIDO
        alerta.resolvido_em = self.now - timedelta(days=1)
        alerta.save(update_fields=["reportado_em", "status", "resolvido_em"])
        contexto = get_dashboard_context(self.now)
        self.assertEqual(contexto["alertas_resolvidos"], 1)
        self.assertEqual(contexto["alertas_pendentes"], 0)
        self.assertEqual(contexto["taxa_resolucao"], 100)
        self.assertEqual(contexto["alertas_variacao"], None)
        self.assertEqual(contexto["tempo_medio_resolucao"], "1d 4h")

    def test_pending_alerts_are_counted_and_zero_division_is_safe(self):
        Alerta.objects.create(cano=self.cano, descricao="Pressão abaixo do esperado no trecho.", user=self.user, gravidade=Alerta.Gravidade.ALTA)
        contexto = get_dashboard_context(self.now)
        self.assertEqual(contexto["alertas_pendentes"], 1)
        self.assertEqual(contexto["alertas_criticos_altos"], 1)
        self.assertEqual(contexto["taxa_resolucao"], 0)
