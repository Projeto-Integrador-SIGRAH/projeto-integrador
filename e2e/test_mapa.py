"""Tela do mapa: desenho dos canos por status, camada de encanamento e cadastro de cano."""

import json
import re

import pytest
from playwright.sync_api import expect

from canos.models import Cano
from e2e.conftest import derrubar_rede, falhar_api, toasts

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


def preencher_cano(page, codigo, equipe):
    form = page.locator("#form-cano")
    form.locator('[name="codigo"]').fill(codigo)
    form.locator('[name="diametro_mm"]').fill("75")
    form.locator('[name="material"]').select_option(index=1)
    form.locator('[name="equipe_responsavel"]').select_option(str(equipe.pk))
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
    preencher_cano(page, "NOVO-001", equipe)
    with page.expect_response(
        lambda r: r.url.endswith("/api/canos/") and r.request.method == "POST"
    ) as resposta:
        page.locator("#submit-button").click()
    assert resposta.value.status == 201

    expect(page.locator("#modal-cano")).not_to_have_attribute("open", "")
    expect(toasts(page)).to_have_text(["Cano cadastrado com sucesso.×"])
    cano = Cano.objects.get(codigo="NOVO-001")
    assert cano.equipe_responsavel == equipe
    coordenadas = json.loads(cano.coordenadas)
    assert len(coordenadas) == 2
    assert all(len(ponto) == 2 for ponto in coordenadas)


def test_novo_trecho_encaixa_na_ponta_de_um_cano_existente(
    logar, admin, criar_cano, equipe, url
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
    preencher_cano(page, "ENCAIXE-01", equipe)
    with page.expect_response(
        lambda r: r.url.endswith("/api/canos/") and r.request.method == "POST"
    ):
        page.locator("#submit-button").click()

    novo = json.loads(Cano.objects.get(codigo="ENCAIXE-01").coordenadas)
    # O ponto final do trecho novo é exatamente a ponta do cano existente.
    assert novo[-1] == pytest.approx(ponta_final)


def test_cadastro_sem_equipe_nao_envia(logar, admin, material, equipe, url):
    page = abrir_mapa(logar, admin, url)
    page.locator("#add-cano-button").click()
    caixa = page.locator("#map").bounding_box()
    desenhar_trecho(
        page, (caixa["x"] + 300, caixa["y"] + 300), (caixa["x"] + 450, caixa["y"] + 300)
    )
    preencher_cano(page, "SEM-EQUIPE", equipe)
    campo = page.locator('#form-cano [name="equipe_responsavel"]')
    campo.select_option("")
    expect(campo).to_have_attribute("required", "")

    requisicoes = []
    page.on("request", lambda r: r.method == "POST" and requisicoes.append(r))
    page.locator("#submit-button").click()
    page.wait_for_timeout(300)

    assert requisicoes == []
    assert not campo.evaluate("el => el.checkValidity()")
    expect(page.locator("#modal-cano")).to_have_attribute("open", "")
    assert not Cano.objects.exists()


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


def test_erro_no_cadastro_mostra_o_motivo_e_permite_reenviar(
    logar, admin, material, equipe, url
):
    page = abrir_mapa(logar, admin, url)
    page.locator("#add-cano-button").click()
    caixa = page.locator("#map").bounding_box()
    desenhar_trecho(
        page, (caixa["x"] + 300, caixa["y"] + 300), (caixa["x"] + 450, caixa["y"] + 300)
    )
    preencher_cano(page, "DUP-001", equipe)
    falhar_api(
        page,
        "**/api/canos/",
        status=400,
        corpo='{"codigo": ["Já existe um cano com este código."]}',
        metodo="POST",
    )
    page.locator("#submit-button").click()
    expect(toasts(page)).to_have_text(["Código: Já existe um cano com este código.×"])
    expect(page.locator("#modal-cano")).to_have_attribute("open", "")

    # Corrigido o problema, o reenvio usa o mesmo trecho desenhado.
    page.unroute("**/api/canos/")
    page.locator('#form-cano [name="codigo"]').fill("DUP-002")
    with page.expect_response(
        lambda r: r.url.endswith("/api/canos/") and r.request.method == "POST"
    ) as resposta:
        page.locator("#submit-button").click()
    assert resposta.value.status == 201
    assert len(json.loads(Cano.objects.get(codigo="DUP-002").coordenadas)) == 2


def test_falha_ao_carregar_canos_avisa_o_usuario(logar, admin, url):
    page = logar(admin)
    falhar_api(page, "**/api/canos/")
    page.goto(url("/"))
    expect(toasts(page)).to_have_text(["Não foi possível carregar os canos no mapa.×"])
    expect(toasts(page).first).to_have_attribute("role", "alert")


def test_queda_de_rede_no_cadastro_avisa_no_feedback(
    logar, admin, material, equipe, url
):
    page = abrir_mapa(logar, admin, url)
    page.locator("#add-cano-button").click()
    caixa = page.locator("#map").bounding_box()
    desenhar_trecho(
        page, (caixa["x"] + 300, caixa["y"] + 300), (caixa["x"] + 450, caixa["y"] + 300)
    )
    preencher_cano(page, "REDE-001", equipe)
    derrubar_rede(page, "**/api/canos/", metodo="POST")
    page.locator("#submit-button").click()
    expect(toasts(page)).to_have_text(
        ["Erro de comunicação com o servidor. Tente novamente.×"]
    )
    expect(page.locator("#modal-cano")).to_have_attribute("open", "")
