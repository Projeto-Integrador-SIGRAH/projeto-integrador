from alertas.forms import AlertaForm
from canos.forms import CanoForm
from core.views import AuthenticatedView


class IndexView(AuthenticatedView):
    template_name = "mapa/mapa.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = CanoForm()
        context["alerta_form"] = AlertaForm()
        return context
