from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import (
    Avg,
    Case,
    CharField,
    Count,
    DurationField,
    ExpressionWrapper,
    F,
    IntegerField,
    Max,
    Q,
    Subquery,
    Value,
    When,
)
from django.utils import timezone

from alertas.models import Alerta
from canos.models import Cano

LAST_PIPES_LIMIT = 5
SEVERITY_RANK = {Alerta.Gravidade.BAIXA: 1, Alerta.Gravidade.MEDIA: 2, Alerta.Gravidade.ALTA: 3, Alerta.Gravidade.CRITICA: 4}


def _duration_text(duration):
    if duration is None:
        return "—"
    total_hours = max(0, int(duration.total_seconds() // 3600))
    days, hours = divmod(total_hours, 24)
    return f"{days}d {hours}h" if days else f"{hours}h"


def _alert_insight(resolved, pending, critical_high, variation):
    if not resolved and not pending:
        return "Nenhum alerta foi registrado no período."
    if not pending:
        return "Tudo em dia: não há alertas pendentes."
    if pending > resolved:
        return f"Os pendentes ({pending}) superam os resolvidos ({resolved}) neste período: priorize os críticos."
    change = f", {variation}% a mais que no período anterior" if variation is not None and variation > 0 else f", {abs(variation)}% a menos que no período anterior" if variation is not None and variation < 0 else ""
    return f"Foram resolvidos {resolved} alertas nos últimos 30 dias{change}. Restam {pending} pendentes, {critical_high} de severidade alta ou crítica."


def get_dashboard_context(now=None):
    now = now or timezone.now()
    start = now - timedelta(days=30)
    previous_start = now - timedelta(days=60)
    open_statuses = Alerta.STATUS_ABERTOS
    User = get_user_model()

    pipes = (Cano.objects.select_related("material")
        .annotate(
            alertas_pendentes=Count("alertas", filter=Q(alertas__status__in=open_statuses), distinct=True),
            maior_gravidade=Max(Case(*[When(alertas__status__in=open_statuses, alertas__gravidade=code, then=Value(rank)) for code, rank in SEVERITY_RANK.items()], default=Value(0), output_field=IntegerField())),
            ultimo_alerta_tipo=Subquery(Alerta.objects.filter(cano=F("pk")).order_by("-reportado_em").values("tipo")[:1]),
        ).order_by("-criado_em")[:LAST_PIPES_LIMIT])
    from django.db.models import OuterRef
    pipes = (Cano.objects.select_related("material").annotate(
        alertas_pendentes=Count("alertas", filter=Q(alertas__status__in=open_statuses), distinct=True),
        maior_gravidade=Max(Case(*[When(alertas__status__in=open_statuses, alertas__gravidade=code, then=Value(rank)) for code, rank in SEVERITY_RANK.items()], default=Value(0), output_field=IntegerField())),
        ultimo_alerta_tipo=Subquery(Alerta.objects.filter(cano=OuterRef("pk")).order_by("-reportado_em").values("tipo")[:1]),
        ultimo_alerta_tipo_display=Subquery(Alerta.objects.filter(cano=OuterRef("pk")).order_by("-reportado_em").annotate(tipo_display=Case(*[When(tipo=code, then=Value(label)) for code, label in Alerta.Tipo.choices], output_field=CharField())).values("tipo_display")[:1]),
        ultimo_alerta_em=Subquery(Alerta.objects.filter(cano=OuterRef("pk")).order_by("-reportado_em").values("reportado_em")[:1]),
        ultimo_alerta_id=Subquery(Alerta.objects.filter(cano=OuterRef("pk")).order_by("-reportado_em").values("id")[:1]),
    ).order_by("-criado_em")[:LAST_PIPES_LIMIT])

    resolved_filter = Q(status=Alerta.Status.RESOLVIDO, resolvido_em__gte=start, resolvido_em__lt=now)
    resolved = Alerta.objects.filter(resolved_filter).count()
    previous = Alerta.objects.filter(status=Alerta.Status.RESOLVIDO, resolvido_em__gte=previous_start, resolvido_em__lt=start).count()
    variation = None if not previous else round((resolved - previous) * 100 / previous)
    duration = Alerta.objects.filter(resolved_filter).aggregate(avg=Avg(ExpressionWrapper(F("resolvido_em") - F("reportado_em"), output_field=DurationField())))["avg"]
    pending = Alerta.objects.filter(status__in=open_statuses)
    pending_count = pending.count()
    critical_high = pending.filter(gravidade__in=[Alerta.Gravidade.ALTA, Alerta.Gravidade.CRITICA]).count()
    oldest = pending.order_by("reportado_em").first()
    total_for_rate = resolved + pending_count
    rate = round(resolved * 100 / total_for_rate) if total_for_rate else 0
    return {
        "total_canos": Cano.objects.count(), "canos_ativos": Cano.objects.filter(status=Cano.Status.OPERACAO).count(),
        "aprovacoes_pendentes": User.objects.filter(groups__name=GROUP_ADMIN, is_approved=False, is_rejected=False).distinct().count(),
        "cidadaos_cadastrados": User.objects.filter(groups__name=GROUP_CIDADAO).distinct().count(),
        "ultimos_canos": pipes, "total_canos_contexto": Cano.objects.count(), "limite_ultimos_canos": LAST_PIPES_LIMIT,
        "alertas_resolvidos": resolved, "alertas_pendentes": pending_count, "alertas_criticos_altos": critical_high,
        "alertas_variacao": variation, "taxa_resolucao": rate, "tempo_medio_resolucao": _duration_text(duration),
        "alerta_pendente_mais_antigo": oldest, "insight_alertas": _alert_insight(resolved, pending_count, critical_high, variation),
    }


GROUP_ADMIN = "ADMIN"
GROUP_CIDADAO = "CIDADAO"
