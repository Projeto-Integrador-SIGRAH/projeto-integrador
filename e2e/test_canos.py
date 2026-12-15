"""Tela de canos: listagem, detalhe, edição, exclusão/inativação e alerta a partir do cano."""

import re

import pytest
from playwright.sync_api import expect

from alertas.models import Alerta
from canos.models import Cano
from e2e.conftest import derrubar_rede, falhar_api, toasts

pytestmark = pytest.mark.django_db(transaction=True)


def abrir_canos(logar, usuario, url):
    page = logar(usuario)
    page.goto(url("/canos/"))
    return page


def selecionar(page, cano):
    page.locator(f'#lista-canos tr[data-cano-id="{cano.id}"]').click()
    expect(page.locator("#painel-detalhe")).to_be_visible()


# --------------------------------------------------------------------------- #
# Listagem e detalhe
# --------------------------------------------------------------------------- #
def test_lista_canos_com_badge_por_status(logar, admin, criar_cano, url):
    disponivel = criar_cano(status=Cano.Status.DISPONIVEL)
    operacao = criar_cano(status=Cano.Status.OPERACAO)
    manutencao = criar_cano(status=Cano.Status.MANUTENCAO)
    inativo = criar_cano(status=Cano.Status.INATIVO)
    page = abrir_canos(logar, admin, url)

    esperado = {
        disponivel: ("Disponível", "bg-sky-100"),
        operacao: ("Em operação", "bg-sky-200"),
        manutencao: ("Manutenção", "bg-yellow-100"),
        inativo: ("Inativo", "bg-gray-200"),
    }
    for cano, (rotulo, cor) in esperado.items():
        badge = page.locator(f'#lista-canos tr[data-cano-id="{cano.id}"] td span')
        expect(badge).to_have_text(rotulo)
        expect(badge).to_have_class(re.compile(cor))

    assert page.erros_js == []


def test_status_desconhecido_usa_cor_padrao(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = logar(admin)

    def _status_estranho(route):
        resposta = route.fetch()
        dados = resposta.json()
        for item in dados:
            item["status"] = "XYZ"
        route.fulfill(response=resposta, json=dados)

    page.route("**/api/canos/", _status_estranho)
    page.goto(url("/canos/"))
    badge = page.locator(f'#lista-canos tr[data-cano-id="{cano.id}"] td span')
    expect(badge).to_have_class(re.compile("bg-gray-100"))


def test_aceita_resposta_paginada(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = logar(admin)

    def _paginada(route):
        resposta = route.fetch()
        route.fulfill(response=resposta, json={"results": resposta.json()})

    page.route("**/api/canos/", _paginada)
    page.goto(url("/canos/"))
    expect(page.locator(f'#lista-canos tr[data-cano-id="{cano.id}"]')).to_be_visible()


def test_filtros_aplicam_no_cliente_e_persistem_na_url(logar, admin, criar_cano, url):
    correspondente = criar_cano(codigo="A-1042", diametro_mm=150)
    outro = criar_cano(codigo="B-1043", diametro_mm=100, status=Cano.Status.MANUTENCAO)
    page = abrir_canos(logar, admin, url)

    filtro_codigo = page.locator("#filtro-codigo")
    filtro_diametro = page.locator("#filtro-diametro")
    filtro_status = page.locator("#filtro-status")
    linhas = page.locator("#lista-canos tr[data-cano-id]")
    resumo = page.locator("#resumo-filtros-canos")

    expect(page.locator("#filtro-material option")).to_have_text(
        ["Todos os Materiais", "PVC"]
    )
    expect(filtro_status.locator("option")).to_have_text(
        ["Todos os Status", "Disponível", "Manutenção"]
    )
    expect(resumo).to_be_hidden()

    # Aplica ao mudar o select, sem precisar de botão, e esconde quem não bate.
    selecionar(page, outro)
    filtro_status.select_option("DISPONIVEL")
    expect(linhas).to_have_count(1)
    expect(linhas.first).to_have_attribute("data-cano-id", str(correspondente.id))
    expect(resumo).to_have_text("Mostrando 1 de 2 canos")
    expect(page.locator("#painel-detalhe")).to_be_hidden()

    filtro_diametro.fill("100")
    expect(linhas).to_have_count(0)
    expect(page.locator("#lista-canos")).to_contain_text(
        "Nenhum cano encontrado com esses filtros."
    )

    page.get_by_role("button", name="Remover filtro Diâmetro: 100 mm").click()
    expect(filtro_diametro).to_have_value("")
    expect(linhas).to_have_count(1)

    # Código é busca parcial, sem diferenciar maiúsculas.
    filtro_status.select_option("")
    filtro_codigo.fill("b-10")
    expect(linhas).to_have_count(1)
    expect(linhas.first).to_have_attribute("data-cano-id", str(outro.id))
    filtro_codigo.fill("")
    filtro_status.select_option("DISPONIVEL")
    expect(linhas).to_have_count(1)
    assert page.evaluate("new URLSearchParams(location.search).get('status')") == (
        "DISPONIVEL"
    )
    assert (
        page.evaluate("new URLSearchParams(location.search).has('diametro')") is False
    )

    page.reload()
    expect(filtro_status).to_have_value("DISPONIVEL")
    expect(linhas).to_have_count(1)
    expect(page.locator("#chips-filtros-canos")).to_have_text(
        re.compile("Status: Disponível")
    )

    page.locator("#limpar-filtros-canos").click()
    expect(filtro_status).to_have_value("")
    expect(page.locator("#chips-filtros-canos")).to_be_hidden()
    expect(resumo).to_be_hidden()
    assert page.evaluate("location.search") == ""
    expect(linhas).to_have_count(2)
    assert page.erros_js == []


def test_erro_ao_listar_mostra_feedback(logar, admin, url):
    page = logar(admin)
    falhar_api(page, "**/api/canos/")
    page.goto(url("/canos/"))
    expect(toasts(page)).to_have_text(["Não foi possível carregar os canos.×"])
    expect(toasts(page).first).to_have_attribute("role", "alert")


def test_detalhe_mostra_campos_formatados(logar, admin, criar_cano, url):
    cano = criar_cano(observacoes="")
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)

    painel = page.locator("#painel-detalhe")
    expect(painel.locator('[data-campo="codigo"]')).to_have_text(cano.codigo)
    expect(painel.locator('[data-campo="tipo"]')).to_have_text(cano.get_tipo_display())
    expect(painel.locator('[data-campo="material"]')).to_have_text("PVC")
    expect(painel.locator('[data-campo="equipe_responsavel"]')).to_have_text(
        "Equipe Centro"
    )
    expect(painel.locator('[data-campo="observacoes"]')).to_have_text(
        "Nenhuma observação registrada"
    )
    expect(painel.locator('[data-campo="status"]')).to_have_class(
        re.compile("bg-sky-100")
    )
    expect(page.locator("#lista-canos .linha-selecionada")).to_have_count(1)


def test_data_de_instalacao_nao_volta_um_dia(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    expect(page.locator('#painel-detalhe [data-campo="data_instalacao"]')).to_have_text(
        "01/01/2026"
    )


def test_selecionar_outra_linha_troca_a_selecao(logar, admin, criar_cano, url):
    primeiro, segundo = criar_cano(observacoes="Rua A"), criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, primeiro)
    expect(page.locator('#painel-detalhe [data-campo="observacoes"]')).to_have_text(
        "Rua A"
    )
    selecionar(page, segundo)

    selecionadas = page.locator("#lista-canos .linha-selecionada")
    expect(selecionadas).to_have_count(1)
    expect(selecionadas).to_have_attribute("data-cano-id", str(segundo.id))


def test_hover_nao_apaga_a_linha_selecionada(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    linha = page.locator("#lista-canos .linha-selecionada")
    linha.hover()
    # bg-sky-500 continua (o hover claro só vale para linhas não selecionadas).
    cor = linha.evaluate("el => getComputedStyle(el).backgroundColor")
    sky_500 = page.evaluate(
        """() => { const d = document.createElement('div'); d.className = 'bg-sky-500';
        document.body.append(d); const c = getComputedStyle(d).backgroundColor; d.remove(); return c; }"""
    )
    assert cor == sky_500


def test_fechar_detalhe_limpa_selecao(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    page.locator("#close-button-detalhe-cano").click()

    expect(page.locator("#painel-detalhe")).to_be_hidden()
    expect(page.locator("#lista-canos .linha-selecionada")).to_have_count(0)
    assert page.evaluate("window.canoSelecionado") is None


# --------------------------------------------------------------------------- #
# Permissões na tela
# --------------------------------------------------------------------------- #
def test_cidadao_nao_ve_editar_nem_excluir(logar, cidadao, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, cidadao, url)
    selecionar(page, cano)

    expect(page.locator("#btn-editar-cano")).to_have_count(0)
    expect(page.locator("#btn-excluir-cano")).to_have_count(0)
    expect(page.locator("#btnAlertar")).to_be_visible()


def test_admin_nao_ve_botao_de_alertar(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    expect(page.locator("#btnAlertar")).to_have_count(0)
    expect(page.locator("#btn-editar-cano")).to_be_visible()


# --------------------------------------------------------------------------- #
# Edição
# --------------------------------------------------------------------------- #
def test_editar_cano_com_sucesso(logar, admin, criar_cano, url):
    cano = criar_cano(diametro_mm=100)
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)

    page.locator("#btn-editar-cano").click()
    expect(page.locator("#titulo-modal")).to_have_text("Editar Cano")
    expect(page.locator('#form-cano [name="codigo"]')).to_have_value(cano.codigo)
    page.locator('#form-cano [name="diametro_mm"]').fill("150")
    page.locator("#submit-button").click()

    expect(toasts(page)).to_have_text(["Cano salvo com sucesso.×"])
    expect(page.locator("#modal-cano")).not_to_have_attribute("open", "")
    # A linha editada volta selecionada, com o painel atualizado.
    expect(page.locator('#painel-detalhe [data-campo="diametro_mm"]')).to_have_text(
        "150"
    )
    cano.refresh_from_db()
    assert cano.diametro_mm == 150


def test_editar_duas_vezes_nao_acumula_id_na_url(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    for diametro_mm in ("110", "120"):
        page.locator("#btn-editar-cano").click()
        page.locator('#form-cano [name="diametro_mm"]').fill(diametro_mm)
        with page.expect_response(re.compile(rf"/api/canos/{cano.id}/$")) as resposta:
            page.locator("#submit-button").click()
        assert resposta.value.ok
    cano.refresh_from_db()
    assert cano.diametro_mm == 120


def test_erro_de_validacao_na_edicao_aparece_com_o_rotulo(
    logar, admin, criar_cano, url
):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)

    page.locator("#btn-editar-cano").click()
    campo = page.locator('#form-cano [name="diametro_mm"]')
    campo.evaluate("el => el.removeAttribute('min')")
    campo.fill("-1")
    page.locator("#submit-button").click()

    expect(toasts(page)).to_have_count(1)
    expect(toasts(page).first).to_contain_text("Diâmetro (mm):")
    expect(toasts(page).first).to_have_attribute("role", "alert")
    expect(page.locator("#modal-cano")).to_have_attribute("open", "")


def test_formulario_invalido_nao_envia(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    page.locator("#btn-editar-cano").click()
    page.locator('#form-cano [name="codigo"]').fill("")

    requisicoes = []
    page.on("request", lambda r: r.method == "PATCH" and requisicoes.append(r))
    page.locator("#submit-button").click()
    page.wait_for_timeout(300)
    assert requisicoes == []


def test_edicao_traz_a_equipe_atual_e_exige_equipe(
    logar, admin, criar_cano, equipe, url
):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    page.locator("#btn-editar-cano").click()
    campo = page.locator('#form-cano [name="equipe_responsavel"]')
    expect(campo).to_have_value(str(equipe.pk))
    campo.select_option("")

    requisicoes = []
    page.on("request", lambda r: r.method == "PATCH" and requisicoes.append(r))
    page.locator("#submit-button").click()
    page.wait_for_timeout(300)

    assert requisicoes == []
    cano.refresh_from_db()
    assert cano.equipe_responsavel == equipe


def test_erro_sem_corpo_json_usa_mensagem_padrao(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    page.route(
        re.compile(rf"/api/canos/{cano.id}/$"),
        lambda route: route.fulfill(
            status=500, body="<h1>erro</h1>", content_type="text/html"
        ),
    )
    page.locator("#btn-editar-cano").click()
    page.locator("#submit-button").click()
    expect(toasts(page)).to_have_text(["Não foi possível salvar o cano.×"])


def test_queda_de_rede_na_edicao(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    derrubar_rede(page, re.compile(rf"/api/canos/{cano.id}/$"))
    page.locator("#btn-editar-cano").click()
    page.locator("#submit-button").click()
    expect(toasts(page)).to_have_text(
        ["Erro de comunicação com o servidor. Tente novamente.×"]
    )


def test_fechar_modal_de_edicao(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    page.locator("#btn-editar-cano").click()
    page.locator("#modal-cano #close-button-modal").click()
    expect(page.locator("#modal-cano")).not_to_have_attribute("open", "")


# --------------------------------------------------------------------------- #
# Exclusão / inativação (regra: sem alertas exclui; com alertas inativa e cancela)
# --------------------------------------------------------------------------- #
def test_excluir_cano_sem_alertas(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)

    page.locator("#btn-excluir-cano").click()
    expect(page.locator("#modal-confirm-action-titulo")).to_have_text("Excluir Cano")
    expect(page.locator("#modal-confirm-action-button")).to_have_text("Excluir")
    page.locator("#modal-confirm-action-button").click()

    expect(toasts(page)).to_have_text(["Cano excluído com sucesso.×"])
    expect(page.locator("#painel-detalhe")).to_be_hidden()
    expect(page.locator(f'#lista-canos tr[data-cano-id="{cano.id}"]')).to_have_count(0)
    assert not Cano.objects.filter(pk=cano.pk).exists()


def test_inativar_cano_com_alertas_cancela_os_abertos(
    logar, admin, criar_cano, criar_alerta, url
):
    cano = criar_cano()
    enviado = criar_alerta(cano)
    em_resolucao = criar_alerta(cano, status=Alerta.Status.EM_RESOLUCAO)
    resolvido = criar_alerta(cano, status=Alerta.Status.RESOLVIDO)
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)

    page.locator("#btn-excluir-cano").click()
    expect(page.locator("#modal-confirm-action-titulo")).to_have_text("Inativar Cano")
    expect(page.locator("#modal-confirm-action-button")).to_have_text("Inativar")
    page.locator("#modal-confirm-action-button").click()

    expect(toasts(page)).to_have_text(
        ["Cano inativado. Os alertas em aberto foram cancelados.×"]
    )
    badge = page.locator(f'#lista-canos tr[data-cano-id="{cano.id}"] td span')
    expect(badge).to_have_text("Inativo")
    expect(badge).to_have_class(re.compile("bg-gray-200"))

    cano.refresh_from_db()
    assert cano.status == Cano.Status.INATIVO
    status = {a.pk: a.status for a in Alerta.objects.all()}
    assert status == {
        enviado.pk: Alerta.Status.CANCELADO,
        em_resolucao.pk: Alerta.Status.CANCELADO,
        resolvido.pk: Alerta.Status.RESOLVIDO,
    }


def test_cano_inativo_nao_mostra_lixeira(logar, admin, criar_cano, url):
    cano = criar_cano(status=Cano.Status.INATIVO)
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    expect(page.locator("#btn-excluir-cano")).to_be_hidden()


def test_cancelar_confirmacao_nao_exclui(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    page.locator("#btn-excluir-cano").click()
    page.locator("#modal-confirm-action .close-confirm-action-modal").last.click()
    expect(page.locator("#modal-confirm-action")).not_to_have_attribute("open", "")
    assert Cano.objects.filter(pk=cano.pk).exists()


def test_erro_ao_verificar_alertas_antes_de_excluir(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    falhar_api(page, "**/api/alertas/")
    page.locator("#btn-excluir-cano").click()
    expect(toasts(page)).to_have_text(
        ["Não foi possível verificar os alertas associados ao cano.×"]
    )
    expect(page.locator("#modal-confirm-action")).not_to_have_attribute("open", "")


def test_erro_da_api_ao_excluir_mostra_detail(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    falhar_api(
        page,
        re.compile(rf"/api/canos/{cano.id}/$"),
        status=403,
        corpo='{"detail": "Sem permissão."}',
        metodo="DELETE",
    )
    page.locator("#btn-excluir-cano").click()
    page.locator("#modal-confirm-action-button").click()
    expect(toasts(page)).to_have_text(["Sem permissão.×"])
    assert Cano.objects.filter(pk=cano.pk).exists()


def test_erro_sem_corpo_ao_excluir_usa_padrao(logar, admin, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, admin, url)
    selecionar(page, cano)
    page.route(
        re.compile(rf"/api/canos/{cano.id}/$"),
        lambda route: route.fulfill(status=500, body="erro", content_type="text/plain"),
    )
    page.locator("#btn-excluir-cano").click()
    page.locator("#modal-confirm-action-button").click()
    expect(toasts(page)).to_have_text(["Não foi possível excluir o cano.×"])


# --------------------------------------------------------------------------- #
# Alerta criado a partir do cano (cidadão)
# --------------------------------------------------------------------------- #
def preencher_alerta(page, descricao="Água escorrendo pela calçada desde cedo."):
    page.locator('#form-alerta [name="titulo"]').fill("Vazamento")
    page.locator('#form-alerta [name="gravidade"]').select_option("MEDIA")
    page.locator('#form-alerta [name="descricao"]').fill(descricao)


def test_cidadao_cria_alerta_pelo_cano(logar, cidadao, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, cidadao, url)
    selecionar(page, cano)

    page.locator("#btnAlertar").click()
    expect(page.locator("#titulo-modal-alerta")).to_have_text("Criar Alerta")
    expect(page.locator("#submit-button-alerta")).to_have_text("Alertar")
    preencher_alerta(page)
    page.locator("#submit-button-alerta").click()

    expect(toasts(page)).to_have_text(["Alerta criado com sucesso.×"])
    alerta = Alerta.objects.get()
    assert (alerta.cano, alerta.user, alerta.gravidade) == (cano, cidadao, "MEDIA")


def test_alerta_em_cano_em_manutencao_e_recusado(logar, cidadao, criar_cano, url):
    cano = criar_cano(status=Cano.Status.MANUTENCAO)
    page = abrir_canos(logar, cidadao, url)
    selecionar(page, cano)
    page.locator("#btnAlertar").click()
    preencher_alerta(page)
    page.locator("#submit-button-alerta").click()

    expect(toasts(page)).to_have_count(1)
    expect(toasts(page).first).to_contain_text(
        "Não é possível criar um alerta para este cano"
    )
    assert not Alerta.objects.exists()


def test_descricao_curta_mostra_rotulo_do_campo(logar, cidadao, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, cidadao, url)
    selecionar(page, cano)
    page.locator("#btnAlertar").click()
    preencher_alerta(page, descricao="curta")
    page.locator('#form-alerta [name="descricao"]').evaluate(
        "el => { el.removeAttribute('minlength'); el.removeAttribute('required'); }"
    )
    page.locator("#submit-button-alerta").click()
    expect(toasts(page).first).to_contain_text("Descrição:")


def test_fechar_modal_de_alerta(logar, cidadao, criar_cano, url):
    cano = criar_cano()
    page = abrir_canos(logar, cidadao, url)
    selecionar(page, cano)
    page.locator("#btnAlertar").click()
    page.locator("#modal-alerta #close-button-modal").click()
    expect(page.locator("#modal-alerta")).not_to_have_attribute("open", "")
