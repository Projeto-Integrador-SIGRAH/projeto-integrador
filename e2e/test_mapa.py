"""Tela do mapa: desenho dos canos por status, camada de encanamento e cadastro de cano."""

import json
import re

import pytest
from playwright.sync_api import expect

from canos.models import Cano
from e2e.conftest import falhar_api, toasts

pytestmark = pytest.mark.django_db(transaction=True)

AZUL, AMARELO, CINZA = "blue", "#FFD700", "#9CA3AF"


def abrir_mapa(logar, usuario, url):
    page = logar(usuario)
    page.goto(url("/"))
    expect(page.locator("#map.leaflet-container")).to_be_visible()
    return page


def tracos(page):
    return page.locator("path.leaflet-interactive")


def test_canos_desenhados_com_a_cor_do_status(logar, admin, criar_cano, url):
    criar_cano(status=Cano.Status.DISPONIVEL)
    criar_cano(status=Cano.Status.OPERACAO)
    criar_cano(status=Cano.Status.MANUTENCAO)
    criar_cano(status=Cano.Status.INATIVO)
    page = abrir_mapa(logar, admin, url)

    expect(tracos(page)).to_have_count(4)
    cores = sorted(
        tracos(page).evaluate_all("ps => ps.map(p => p.getAttribute('stroke'))")
    )
    assert cores == sorted([AZUL, AZUL, AMARELO, CINZA])
    assert page.erros_js == []


def test_camada_de_encanamento_liga_e_desliga(logar, admin, criar_cano, url):
    criar_cano()
    criar_cano()
    page = abrir_mapa(logar, admin, url)
    expect(tracos(page)).to_have_count(2)

    camada = page.locator("#encanamento-layer-checkbox")
    camada.uncheck()
    expect(tracos(page)).to_have_count(0)
    camada.check()
    expect(tracos(page)).to_have_count(2)


def test_cidadao_nao_ve_botao_de_adicionar_cano(logar, cidadao, criar_cano, url):
    criar_cano()
    page = abrir_mapa(logar, cidadao, url)
    expect(page.locator("#add-cano-button")).to_have_count(0)
    expect(tracos(page)).to_have_count(1)
    assert page.erros_js == []


def test_botao_adicionar_alterna_o_modo(logar, admin, url):
    page = abrir_mapa(logar, admin, url)
    botao = page.locator("#add-cano-button")
    botao.click()
    expect(botao).to_have_class(
        re.compile(r"\bbg-red-600\b.*\brotate-45\b|\brotate-45\b.*\bbg-red-600\b")
    )
    botao.click()
    expect(botao).to_have_class(re.compile(r"\bbg-sky-800\b"))
    expect(botao).to_have_class(re.compile(r"\brotate-0\b"))


def test_clique_no_mapa_sem_modo_de_cadastro_nao_desenha(logar, admin, url):
    page = abrir_mapa(logar, admin, url)
    caixa = page.locator("#map").bounding_box()
    page.mouse.click(caixa["x"] + 400, caixa["y"] + 400)
    page.mouse.move(caixa["x"] + 500, caixa["y"] + 400)
    expect(tracos(page)).to_have_count(0)
    expect(page.locator("#modal-cano")).not_to_have_attribute("open", "")


def desenhar_trecho(page, inicio, fim):
    page.mouse.click(*inicio)
    page.mouse.move(inicio[0] + 20, inicio[1] + 5)
    page.mouse.move(*fim)
    page.mouse.click(*fim)
    expect(page.locator("#modal-cano")).to_have_attribute("open", "")


def preencher_cano(page, codigo):
    form = page.locator("#form-cano")
    form.locator('[name="codigo"]').fill(codigo)
    form.locator('[name="diametro"]').fill("75")
    form.locator('[name="material"]').select_option(index=1)
    form.locator('[name="equipe_responsavel"]').select_option(index=1)
    form.locator('[name="data_instalacao"]').fill("2026-02-10")


def test_admin_desenha_e_cadastra_cano(logar, admin, material, equipe, url):
    page = abrir_mapa(logar, admin, url)
    page.locator("#add-cano-button").click()
    caixa = page.locator("#map").bounding_box()
    desenhar_trecho(
        page,
        (caixa["x"] + 300, caixa["y"] + 300),
        (caixa["x"] + 500, caixa["y"] + 350),
    )
    preencher_cano(page, "NOVO-001")
    with page.expect_response(
        lambda r: r.url.endswith("/api/canos/") and r.request.method == "POST"
    ) as resposta:
        page.locator("#submit-button").click()
    assert resposta.value.status == 201

    expect(page.locator("#modal-cano")).not_to_have_attribute("open", "")
    cano = Cano.objects.get(codigo="NOVO-001")
    coordenadas = json.loads(cano.coordenadas)
    assert len(coordenadas) == 2
    assert all(len(ponto) == 2 for ponto in coordenadas)


def test_novo_trecho_encaixa_na_ponta_de_um_cano_existente(
    logar, admin, criar_cano, url
):
    existente = criar_cano()
    ponta_final = json.loads(existente.coordenadas)[-1]
    page = abrir_mapa(logar, admin, url)
    expect(tracos(page)).to_have_count(1)
    # O cano existente é horizontal: a ponta final é o meio da borda direita do traço.
    caixa_traco = tracos(page).first.bounding_box()
    ponta = (
        caixa_traco["x"] + caixa_traco["width"] - 1,
        caixa_traco["y"] + caixa_traco["height"] / 2,
    )

    page.locator("#add-cano-button").click()
    desenhar_trecho(page, (ponta[0] - 150, ponta[1] + 150), ponta)
    preencher_cano(page, "ENCAIXE-01")
    with page.expect_response(
        lambda r: r.url.endswith("/api/canos/") and r.request.method == "POST"
    ):
        page.locator("#submit-button").click()

    novo = json.loads(Cano.objects.get(codigo="ENCAIXE-01").coordenadas)
    # O ponto final do trecho novo é exatamente a ponta do cano existente.
    assert novo[-1] == pytest.approx(ponta_final)


def test_fechar_modal_de_cadastro(logar, admin, url):
    page = abrir_mapa(logar, admin, url)
    page.locator("#add-cano-button").click()
    caixa = page.locator("#map").bounding_box()
    desenhar_trecho(
        page, (caixa["x"] + 300, caixa["y"] + 300), (caixa["x"] + 450, caixa["y"] + 300)
    )
    page.locator("#modal-cano #close-button-modal").click()
    expect(page.locator("#modal-cano")).not_to_have_attribute("open", "")
    assert not Cano.objects.exists()


@pytest.mark.xfail(
    strict=True,
    reason="UX/BUG: o erro do cadastro vai para alert('Erro ao cadastrar:', ...) "
    "(o 2º argumento é ignorado, então o motivo não aparece) e não usa o feedback.",
)
def test_erro_no_cadastro_mostra_o_motivo(logar, admin, material, equipe, url):
    page = abrir_mapa(logar, admin, url)
    page.locator("#add-cano-button").click()
    caixa = page.locator("#map").bounding_box()
    desenhar_trecho(
        page, (caixa["x"] + 300, caixa["y"] + 300), (caixa["x"] + 450, caixa["y"] + 300)
    )
    preencher_cano(page, "DUP-001")
    falhar_api(
        page,
        "**/api/canos/",
        status=400,
        corpo='{"codigo": ["Já existe um cano com este código."]}',
        metodo="POST",
    )
    page.on("dialog", lambda dialog: dialog.dismiss())
    page.locator("#submit-button").click()
    expect(toasts(page).first).to_contain_text(
        "Já existe um cano com este código.", timeout=1500
    )


@pytest.mark.xfail(
    strict=True,
    reason="UX: se a API de canos falhar, o mapa fica vazio sem nenhum aviso "
    "(só console.error).",
)
def test_falha_ao_carregar_canos_avisa_o_usuario(logar, admin, url):
    page = logar(admin)
    falhar_api(page, "**/api/canos/")
    page.goto(url("/"))
    expect(toasts(page)).to_have_count(1, timeout=1500)


@pytest.mark.xfail(
    strict=True,
    reason="UX/BUG: sem conexão, o cadastro mostra alert('Erro na requisição:') e "
    "depois quebra em response.json() (response é undefined); o modal fica aberto "
    "sem explicação no feedback.",
)
def test_queda_de_rede_no_cadastro_avisa_no_feedback(
    logar, admin, material, equipe, url
):
    from e2e.conftest import derrubar_rede

    page = abrir_mapa(logar, admin, url)
    page.locator("#add-cano-button").click()
    caixa = page.locator("#map").bounding_box()
    desenhar_trecho(
        page, (caixa["x"] + 300, caixa["y"] + 300), (caixa["x"] + 450, caixa["y"] + 300)
    )
    preencher_cano(page, "REDE-001")
    derrubar_rede(page, "**/api/canos/", metodo="POST")
    page.on("dialog", lambda dialog: dialog.dismiss())
    page.locator("#submit-button").click()
    expect(toasts(page)).to_have_count(1, timeout=1500)
