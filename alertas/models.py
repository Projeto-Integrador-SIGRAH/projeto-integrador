from django.core.validators import MaxLengthValidator, MinLengthValidator
from django.db import models
from django.db.models import Case, IntegerField, Value, When

from canos.models import Cano
from user.models import User


class Alerta(models.Model):
    class Status(models.TextChoices):
        ENVIADO = "ENVIADO", "Enviado"
        EM_RESOLUCAO = "EM_RESOLUCAO", "Em resolução"
        RESOLVIDO = "RESOLVIDO", "Resolvido"
        CANCELADO = "CANCELADO", "Cancelado"

    STATUS_ABERTOS = (Status.ENVIADO, Status.EM_RESOLUCAO)

    class Gravidade(models.TextChoices):
        BAIXA = "BAIXA", "Baixa"
        MEDIA = "MEDIA", "Média"
        ALTA = "ALTA", "Alta"
        CRITICA = "CRITICA", "Crítica"

    class Tipo(models.TextChoices):
        ENTUPIMENTO = "ENTUPIMENTO", "Entupimento"
        VAZAMENTO = "VAZAMENTO", "Vazamento"
        OBSTRUCAO = "OBSTRUCAO", "Obstrução"
        OUTRO = "OUTRO", "Outro"

    cano = models.ForeignKey(Cano, on_delete=models.PROTECT, related_name="alertas")
    reportado_em = models.DateTimeField(auto_now_add=True)
    resolvido_em = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=15, choices=Status.choices, default=Status.ENVIADO
    )
    gravidade = models.CharField(
        max_length=10, choices=Gravidade.choices, default=Gravidade.ALTA
    )
    titulo = models.CharField(max_length=100, blank=True)
    tipo = models.CharField(
        max_length=15, choices=Tipo.choices, default=Tipo.ENTUPIMENTO
    )
    descricao = models.TextField(
        validators=[
            MinLengthValidator(
                20, message="A descrição deve ter pelo menos 20 caracteres."
            ),
            MaxLengthValidator(
                250, message="A descrição não pode passar de 250 caracteres."
            ),
        ]
    )
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="alertas")
    # https://docs.djangoproject.com/en/6.1/ref/validators/

    def __str__(self):
        return f"Alerta {self.id} - {self.status}"

    class Meta:
        ordering = [  # noqa: RUF012
            Case(
                When(status__in=["ENVIADO", "EM_RESOLUCAO"], then=Value(0)),
                default=Value(1),
                output_field=IntegerField(),
            ),
            Case(
                When(gravidade="ALTA", then=Value(1)),
                When(gravidade="CRITICA", then=Value(1)),
                When(gravidade="MEDIA", then=Value(2)),
                When(gravidade="BAIXA", then=Value(3)),
                default=Value(4),
                output_field=IntegerField(),
            ),
            "-reportado_em",
            "tipo",
        ]
        permissions = [  # noqa: RUF012
            ("can_resolve_alerts", "Pode resolver alertas"),
        ]
