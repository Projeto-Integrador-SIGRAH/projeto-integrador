from django.db import migrations

# Valores antigos (com prefixo numérico para ordenar) -> valores novos.
GRAVIDADES = {
    "1_Alta": "ALTA",
    "2_Media": "MEDIA",
    "3_Baixa": "BAIXA",
}


def converter_para_novos(apps, schema_editor):
    Alerta = apps.get_model("alertas", "Alerta")
    for antigo, novo in GRAVIDADES.items():
        Alerta.objects.filter(gravidade=antigo).update(gravidade=novo)


def converter_para_antigos(apps, schema_editor):
    Alerta = apps.get_model("alertas", "Alerta")
    for antigo, novo in GRAVIDADES.items():
        Alerta.objects.filter(gravidade=novo).update(gravidade=antigo)


class Migration(migrations.Migration):
    dependencies = [
        ("alertas", "0007_alter_alerta_options_alter_alerta_gravidade"),
    ]

    operations = [
        migrations.RunPython(converter_para_novos, converter_para_antigos),
    ]
