from django.db import models, transaction

from canos.validators import validate_data_instalacao
from user.models import User


class Equipe(models.Model):
    nome = models.CharField(max_length=100)

    def __str__(self):
        return self.nome


class Material(models.Model):
    tipo = models.CharField(max_length=50)

    def __str__(self):
        return self.tipo

    class Meta:
        verbose_name_plural = "Materiais"


class Cano(models.Model):
    class Status(models.TextChoices):
        OPERACAO = "EM_OPERACAO", "Em operação"
        MANUTENCAO = "MANUTENCAO", "Manutenção"
        DISPONIVEL = "DISPONIVEL", "Disponível"
        INATIVO = "INATIVO", "Inativo"

    class Tipo(models.TextChoices):
        AGUA = "Agua", "Água"
        ESGOTO = "Esgoto", "Esgoto"

    codigo = models.CharField(max_length=10, unique=True)
    coordenadas = models.TextField()
    diametro = models.PositiveIntegerField()
    tipo = models.CharField(max_length=10, choices=Tipo, default=Tipo.AGUA)
    material = models.ForeignKey(Material, on_delete=models.DO_NOTHING)
    status = models.CharField(max_length=15, choices=Status, default=Status.DISPONIVEL)
    equipe_responsavel = models.ForeignKey(
        Equipe, on_delete=models.DO_NOTHING, null=True, blank=True
    )
    data_instalacao = models.DateField(validators=[validate_data_instalacao])
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    observacoes = models.TextField(blank=True, null=True)
    user = models.ForeignKey(User, on_delete=models.DO_NOTHING)

    def __str__(self):
        return self.codigo

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")
        status_salvo = update_fields is None or "status" in update_fields

        with transaction.atomic():
            super().save(*args, **kwargs)

            if status_salvo and self.status == self.Status.INATIVO:
                self.cancelar_alertas_abertos()

    def inativar(self):
        self.status = self.Status.INATIVO
        self.save(update_fields=["status", "atualizado_em"])

    def cancelar_alertas_abertos(self):
        """ "
        Cancela todos os alertas abertos (ENVIADO ou EM_RESOLUCAO) associados a este cano.
        """
        Alerta = self.alertas.model
        return self.alertas.filter(status__in=Alerta.STATUS_ABERTOS).update(
            status=Alerta.Status.CANCELADO
        )

    class Meta:
        ordering = ["-data_instalacao"]  #  noqa: RUF012
