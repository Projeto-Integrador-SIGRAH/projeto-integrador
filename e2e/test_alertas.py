"""Tela de alertas: listagem, detalhe, edição/exclusão pelo dono e atendimento pelo admin."""

import re

import pytest
from playwright.sync_api import expect

from alertas.models import Alerta
from canos.models import Cano
from e2e.conftest import derrubar_rede, falhar_api, toasts

pytestmark = pytest.mark.django_db(transaction=True)


def abrir_alertas(logar, usuario, url):
    page = logar(usuario)
    page.goto(url("/alertas/"))
    return page


def selecionar(page, alerta):
    page.locator(f'#lista-alertas tr[data-alerta-id="{alerta.id}"]').click()
    expect(page.locator("#painel-detalhe")).to_be_visible()


def linha(page, alerta):
    return page.locator(f'#lista-alertas tr[data-alerta-id="{alerta.id}"]')


# --------------------------------------------------------------------------- #
# Listagem
# --------------------------------------------------------------------------- #
def test_badges_de_status_e_gravidade_pelo_codigo(
    logar, cidadao, criar_cano, criar_alerta, url
):
    cano = criar_cano()
    casos = [
        (
            criar_alerta(cano, status="ENVIADO", gravidade="ALTA"),
            ("Enviado", "bg-yellow-50"),
            ("Alta", "bg-red-50"),
        ),
        (
            criar_alerta(cano, status="EM_RESOLUCAO", gravidade="MEDIA"),
            ("Em resolução", "bg-sky-100"),
            ("Média", "bg-yellow-50"),
        ),
        (
            criar_alerta(cano, status="RESOLVIDO", gravidade="BAIXA"),
            ("Resolvido", "bg-sky-200"),
            ("Baixa", "bg-gray-200"),
        ),
        (
            criar_alerta(cano, status="CANCELADO", gravidade="ALTA"),
            ("Cancelado", "bg-gray-200"),
            ("Alta", "bg-red-50"),
        ),
    ]
    page = abrir_alertas(logar, cidadao, url)

    for alerta, (status, cor_status), (gravidade, cor_gravidade) in casos:
        badges = linha(page, alerta).locator("td span")
        expect(badges.nth(0)).to_have_text(status)
        expect(badges.nth(0)).to_have_class(re.compile(cor_status))
        expect(badges.nth(1)).to_have_text(gravidade)
        expect(badges.nth(1)).to_have_class(re.compile(cor_gravidade))
    assert page.erros_js == []


def test_ordem_abertos_primeiro_e_por_gravidade(
    logar, cidadao, criar_cano, criar_alerta, url
):
    cano = criar_cano()
    resolvido_alta = criar_alerta(cano, status="RESOLVIDO", gravidade="ALTA")
    cancelado_alta = criar_alerta(cano, status="CANCELADO", gravidade="ALTA")
    enviado_baixa = criar_alerta(cano, status="ENVIADO", gravidade="BAIXA")
    em_resolucao_alta = criar_alerta(cano, status="EM_RESOLUCAO", gravidade="ALTA")
    enviado_media = criar_alerta(cano, status="ENVIADO", gravidade="MEDIA")
    page = abrir_alertas(logar, cidadao, url)

    expect(page.locator("#lista-alertas tr")).to_have_count(5)
    ids = page.locator("#lista-alertas tr").evaluate_all(
        "linhas => linhas.map(l => Number(l.dataset.alertaId))"
    )
    abertos, fechados = ids[:3], ids[3:]
    assert abertos == [em_resolucao_alta.id, enviado_media.id, enviado_baixa.id]
    assert set(fechados) == {resolvido_alta.id, cancelado_alta.id}


def test_filtros_de_alertas_no_cliente(logar, cidadao, criar_cano, criar_alerta, url):
    cano_a = criar_cano(codigo="A-1")
    cano_b = criar_cano(codigo="B-2")
    vazamento = criar_alerta(cano_a, gravidade="ALTA", tipo="VAZAMENTO")
    entupimento = criar_alerta(cano_b, gravidade="BAIXA", tipo="ENTUPIMENTO")
    page = abrir_alertas(logar, cidadao, url)

    linhas = page.locator("#lista-alertas tr[data-alerta-id]")
    expect(linhas).to_have_count(2)
    expect(page.locator("#filtro-alerta-gravidade option")).to_have_text(
        ["Todas as Gravidades", "Alta", "Baixa"]
    )

    selecionar(page, entupimento)
    page.locator("#filtro-alerta-tipo").select_option("VAZAMENTO")
    expect(linhas).to_have_count(1)
    expect(linhas.first).to_have_attribute("data-alerta-id", str(vazamento.id))
    expect(page.locator("#painel-detalhe")).to_be_hidden()
    expect(page.locator("#resumo-filtros-alertas")).to_have_text(
        "Mostrando 1 de 2 alertas"
    )

    page.locator("#filtro-alerta-codigo").fill("b-2")
    expect(page.locator("#lista-alertas")).to_contain_text(
        "Nenhum alerta encontrado com esses filtros."
    )

    page.locator("#limpar-filtros-alertas").click()
    expect(linhas).to_have_count(2)
    expect(page.locator("#chips-filtros-alertas")).to_be_hidden()
    assert page.evaluate("location.search") == ""
    assert page.erros_js == []


def test_erro_ao_listar_alertas(logar, cidadao, url):
    page = logar(cidadao)
    falhar_api(page, "**/api/alertas/")
    page.goto(url("/alertas/"))
    expect(toasts(page)).to_have_text(["Não foi possível carregar os alertas.×"])


# --------------------------------------------------------------------------- #
# Detalhe
# --------------------------------------------------------------------------- #
def test_detalhe_do_alerta(logar, cidadao, criar_cano, criar_alerta, url):
    cano = criar_cano()
    alerta = criar_alerta(cano, gravidade="MEDIA", status="EM_RESOLUCAO")
    page = abrir_alertas(logar, cidadao, url)
    selecionar(page, alerta)

    painel = page.locator("#painel-detalhe")
    expect(painel.locator("#card-codigo")).to_have_text(cano.codigo)
    expect(painel.locator("#card-status-detalhe")).to_have_text("Em resolução")
    expect(painel.locator("#card-status-detalhe")).to_have_class(
        re.compile("bg-sky-100")
    )
    expect(painel.locator('[data-campo="gravidade"]')).to_have_text("Média")
    expect(painel.locator('[data-campo="gravidade"]')).to_have_class(
        re.compile("bg-yellow-50")
    )
    expect(painel.locator('[data-campo="tipo"]')).to_have_text("Entupimento")
    expect(painel.locator('[data-campo="descricao"]')).to_have_text(alerta.descricao)
    expect(painel.locator('[data-campo="reportado_em"]')).not_to_have_text("-")


def test_trocar_de_alerta_e_fechar_detalhe(
    logar, cidadao, criar_cano, criar_alerta, url
):
    cano = criar_cano()
    primeiro, segundo = criar_alerta(cano), criar_alerta(cano)
    page = abrir_alertas(logar, cidadao, url)
    selecionar(page, primeiro)
    selecionar(page, segundo)
    expect(page.locator("#lista-alertas .linha-selecionada")).to_have_count(1)
    expect(page.locator("#lista-alertas .linha-selecionada")).to_have_attribute(
        "data-alerta-id", str(segundo.id)
    )

    page.locator("#close-button-detalhe-alerta").click()
    expect(page.locator("#painel-detalhe")).to_be_hidden()
    expect(page.locator("#lista-alertas .linha-selecionada")).to_have_count(0)


# --------------------------------------------------------------------------- #
# Regras do dono: editar/excluir só enquanto ENVIADO
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    ("status", "pode"),
    [
        ("ENVIADO", True),
        ("EM_RESOLUCAO", False),
        ("RESOLVIDO", False),
        ("CANCELADO", False),
    ],
)
def test_dono_so_edita_e_exclui_enquanto_enviado(
    logar, cidadao, criar_cano, criar_alerta, url, status, pode
):
    alerta = criar_alerta(criar_cano(), status=status)
    page = abrir_alertas(logar, cidadao, url)
    selecionar(page, alerta)

    for botao in ("#btn-editar-alerta", "#btn-excluir-alerta"):
        if pode:
            expect(page.locator(botao)).to_be_visible()
        else:
            expect(page.locator(botao)).to_be_hidden()


def test_outro_cidadao_nao_edita_nem_exclui(
    logar, outro_cidadao, criar_cano, criar_alerta, url
):
    alerta = criar_alerta(criar_cano())
    page = abrir_alertas(logar, outro_cidadao, url)
    selecionar(page, alerta)
    expect(page.locator("#btn-editar-alerta")).to_be_hidden()
    expect(page.locator("#btn-excluir-alerta")).to_be_hidden()


def test_dono_edita_alerta(logar, cidadao, criar_cano, criar_alerta, url):
    alerta = criar_alerta(criar_cano(), gravidade="ALTA")
    page = abrir_alertas(logar, cidadao, url)
    selecionar(page, alerta)

    page.locator("#btn-editar-alerta").click()
    expect(page.locator("#titulo-modal-alerta")).to_have_text("Editar Alerta")
    expect(page.locator("#submit-button-alerta")).to_have_text("Salvar")
    expect(page.locator('#form-alerta [name="gravidade"]')).to_have_value("ALTA")
    page.locator('#form-alerta [name="gravidade"]').select_option("BAIXA")
    page.locator("#submit-button-alerta").click()

    expect(toasts(page)).to_have_text(["Alerta atualizado com sucesso.×"])
    expect(page.locator('#painel-detalhe [data-campo="gravidade"]')).to_have_text(
        "Baixa"
    )
    alerta.refresh_from_db()
    assert alerta.gravidade == "BAIXA"


def test_edicao_recusada_pela_api_mostra_motivo(
    logar, cidadao, criar_cano, criar_alerta, url
):
    alerta = criar_alerta(criar_cano())
    page = abrir_alertas(logar, cidadao, url)
    selecionar(page, alerta)
    # O admin atende o alerta enquanto o cidadão está com a tela aberta.
    Alerta.objects.filter(pk=alerta.pk).update(status=Alerta.Status.EM_RESOLUCAO)

    page.locator("#btn-editar-alerta").click()
    page.locator("#submit-button-alerta").click()
    expect(toasts(page)).to_have_text(
        ["Só é possível editar alertas com status Enviado.×"]
    )


def test_queda_de_rede_ao_salvar_alerta(logar, cidadao, criar_cano, criar_alerta, url):
    alerta = criar_alerta(criar_cano())
    page = abrir_alertas(logar, cidadao, url)
    selecionar(page, alerta)
    derrubar_rede(page, re.compile(rf"/api/alertas/{alerta.id}/$"))
    page.locator("#btn-editar-alerta").click()
    page.locator("#submit-button-alerta").click()
    expect(toasts(page)).to_have_text(
        ["Erro de comunicação com o servidor. Tente novamente.×"]
    )


def test_fechar_modal_de_edicao_do_alerta(
    logar, cidadao, criar_cano, criar_alerta, url
):
    alerta = criar_alerta(criar_cano())
    page = abrir_alertas(logar, cidadao, url)
    selecionar(page, alerta)
    page.locator("#btn-editar-alerta").click()
    page.locator("#modal-alerta #close-button-modal").click()
    expect(page.locator("#modal-alerta")).not_to_have_attribute("open", "")


def test_dono_exclui_alerta_enviado(logar, cidadao, criar_cano, criar_alerta, url):
    alerta = criar_alerta(criar_cano())
    page = abrir_alertas(logar, cidadao, url)
    selecionar(page, alerta)

    page.locator("#btn-excluir-alerta").click()
    expect(page.locator("#modal-confirm-action-titulo")).to_have_text("Excluir Alerta")
    page.locator("#modal-confirm-action-button").click()

    expect(toasts(page)).to_have_text(["Alerta excluído com sucesso.×"])
    expect(linha(page, alerta)).to_have_count(0)
    expect(page.locator("#painel-detalhe")).to_be_hidden()
    assert not Alerta.objects.exists()


def test_exclusao_recusada_mostra_motivo(logar, cidadao, criar_cano, criar_alerta, url):
    alerta = criar_alerta(criar_cano())
    page = abrir_alertas(logar, cidadao, url)
    selecionar(page, alerta)
    Alerta.objects.filter(pk=alerta.pk).update(status=Alerta.Status.EM_RESOLUCAO)

    page.locator("#btn-excluir-alerta").click()
    page.locator("#modal-confirm-action-button").click()
    expect(toasts(page)).to_have_text(
        ["Só é possível excluir alertas com status ENVIADO.×"]
    )
    assert Alerta.objects.filter(pk=alerta.pk).exists()


def test_erro_sem_corpo_ao_excluir_alerta(
    logar, cidadao, criar_cano, criar_alerta, url
):
    alerta = criar_alerta(criar_cano())
    page = abrir_alertas(logar, cidadao, url)
    selecionar(page, alerta)
    page.route(
        re.compile(rf"/api/alertas/{alerta.id}/$"),
        lambda route: route.fulfill(status=500, body="x", content_type="text/plain"),
    )
    page.locator("#btn-excluir-alerta").click()
    page.locator("#modal-confirm-action-button").click()
    expect(toasts(page)).to_have_text(["Não foi possível excluir o alerta.×"])


# --------------------------------------------------------------------------- #
# Admin: atender e finalizar
# --------------------------------------------------------------------------- #
def test_admin_nao_edita_nem_exclui_alerta(logar, admin, criar_cano, criar_alerta, url):
    alerta = criar_alerta(criar_cano())
    page = abrir_alertas(logar, admin, url)
    selecionar(page, alerta)
    expect(page.locator("#btn-editar-alerta")).to_have_count(0)
    expect(page.locator("#btn-excluir-alerta")).to_be_hidden()


def test_cidadao_nao_ve_atender(logar, cidadao, criar_cano, criar_alerta, url):
    alerta = criar_alerta(criar_cano())
    page = abrir_alertas(logar, cidadao, url)
    selecionar(page, alerta)
    expect(page.locator("#btn-atender-resolver-alerta")).to_have_count(0)


@pytest.mark.parametrize(
    ("status", "rotulo"),
    [
        ("ENVIADO", "Atender"),
        ("EM_RESOLUCAO", "Finalizar"),
        ("RESOLVIDO", None),
        ("CANCELADO", None),
    ],
)
def test_botao_atender_finalizar_por_status(
    logar, admin, criar_cano, criar_alerta, url, status, rotulo
):
    alerta = criar_alerta(criar_cano(), status=status)
    page = abrir_alertas(logar, admin, url)
    selecionar(page, alerta)
    botao = page.locator("#btn-atender-resolver-alerta")
    if rotulo:
        expect(botao).to_be_visible()
        expect(page.locator("#label-atender-resolver-alerta")).to_have_text(rotulo)
    else:
        expect(botao).to_be_hidden()


def test_admin_atende_e_finaliza(logar, admin, criar_cano, criar_alerta, url):
    cano = criar_cano()
    alerta = criar_alerta(cano)
    page = abrir_alertas(logar, admin, url)

    selecionar(page, alerta)
    # O atendimento recarrega a página.
    page.acao_que_navega(page.locator("#btn-atender-resolver-alerta").click)
    alerta.refresh_from_db()
    cano.refresh_from_db()
    assert alerta.status == Alerta.Status.EM_RESOLUCAO
    assert cano.status == Cano.Status.MANUTENCAO

    selecionar(page, alerta)
    expect(page.locator("#label-atender-resolver-alerta")).to_have_text("Finalizar")
    page.acao_que_navega(page.locator("#btn-atender-resolver-alerta").click)
    alerta.refresh_from_db()
    cano.refresh_from_db()
    assert alerta.status == Alerta.Status.RESOLVIDO
    assert cano.status == Cano.Status.DISPONIVEL


def test_atender_alerta_ja_atendido_mostra_motivo(
    logar, admin, criar_cano, criar_alerta, url
):
    alerta = criar_alerta(criar_cano())
    page = abrir_alertas(logar, admin, url)
    selecionar(page, alerta)
    Alerta.objects.filter(pk=alerta.pk).update(status=Alerta.Status.RESOLVIDO)

    page.locator("#btn-atender-resolver-alerta").click()
    expect(toasts(page)).to_have_text(["Não é possível atender esse alerta.×"])


def test_queda_de_rede_ao_atender(logar, admin, criar_cano, criar_alerta, url):
    alerta = criar_alerta(criar_cano())
    page = abrir_alertas(logar, admin, url)
    selecionar(page, alerta)
    derrubar_rede(page, re.compile(r"/atender/$"))
    page.locator("#btn-atender-resolver-alerta").click()
    expect(toasts(page)).to_have_text(
        ["Erro de comunicação com o servidor. Tente novamente.×"]
    )


# --------------------------------------------------------------------------- #
# Componente de feedback
# --------------------------------------------------------------------------- #
def test_toast_fecha_no_x_e_some_sozinho(logar, cidadao, url):
    page = logar(cidadao)
    page.goto(url("/alertas/"))
    page.evaluate("window.mostrarFeedback('Primeiro', 'aviso')")
    page.evaluate("window.mostrarFeedback('Segundo', 'info', { duracao: 300 })")
    expect(toasts(page)).to_have_count(2)
    expect(toasts(page).nth(0)).to_have_class(re.compile("bg-yellow-50"))
    expect(toasts(page).nth(1)).to_have_class(re.compile("bg-sky-50"))

    expect(toasts(page)).to_have_count(1)  # o "Segundo" some em 300 ms
    toasts(page).first.get_by_role("button", name="Fechar").click()
    expect(toasts(page)).to_have_count(0)
    assert (
        page.evaluate(
            "document.querySelector('#feedback-container').matches(':popover-open')"
        )
        is False
    )


def test_tipo_desconhecido_usa_estilo_info(logar, cidadao, url):
    page = logar(cidadao)
    page.goto(url("/alertas/"))
    page.evaluate("window.mostrarFeedback('Olá', 'qualquer')")
    expect(toasts(page).first).to_have_class(re.compile("bg-sky-50"))


@pytest.mark.parametrize(
    ("corpo", "esperado"),
    [
        ("null", "padrão"),
        ('"texto puro"', "texto puro"),
        ('["a", "b"]', "a\nb"),
        ("[]", "padrão"),
        ('{"detail": "Negado."}', "Negado."),
        ('{"non_field_errors": ["Geral."]}', "Geral."),
        ('{"campo": "Inválido."}', "campo: Inválido."),
        ("{}", "padrão"),
    ],
)
def test_mensagem_de_erro_do_drf(logar, cidadao, url, corpo, esperado):
    page = logar(cidadao)
    page.goto(url("/alertas/"))
    resultado = page.evaluate(f"window.mensagemDeErro({corpo}, 'padrão')")
    assert resultado == esperado
