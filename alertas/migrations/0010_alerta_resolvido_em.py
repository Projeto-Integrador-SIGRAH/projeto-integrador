from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("alertas", "0009_ordenar_abertos_primeiro")]
    operations = [migrations.AddField(
        model_name="alerta", name="resolvido_em",
        field=models.DateTimeField(blank=True, null=True),
    )]
