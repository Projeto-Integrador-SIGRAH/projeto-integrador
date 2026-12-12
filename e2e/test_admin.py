"""Área administrativa: menu por perfil, painel e aprovação de administradores."""

import re

import pytest
from playwright.sync_api import expect

from e2e.conftest import falhar_api
from user.models import User
from user.permissions import GROUPS_TYPE

pytestmark = pytest.mark.django_db(transaction=True)


def menu(page):
    return page.locator("aside nav a")


def test_menu_do_cidadao(logar, cidadao, url):
    page = logar(cidadao)
    page.goto(url("/canos/"))
    expect(menu(page)).to_have_text(["Mapa", "Canos", "Alertas"])
    expect(page.get_by_role("link", name="Canos")).to_have_class(
        re.compile("bg-sky-950")
    )


def test_menu_do_admin(logar, admin, url):
    page = logar(admin)
    page.goto(url("/alertas/"))
    expect(menu(page)).to_have_text(
        ["Painel", "Mapa", "Canos", "Alertas", "Administradores"]
    )


@pytest.mark.parametrize("caminho", ["/user/painel/", "/user/aprovacoes/"])
def test_cidadao_nao_acessa_area_admin(logar, cidadao, url, caminho):
    page = logar(cidadao)
    resposta = page.goto(url(caminho))
    assert resposta.status == 403


def test_admin_acessa_o_painel(logar, admin, url):
    page = logar(admin)
    resposta = page.goto(url("/user/painel/"))
    assert resposta.ok
    expect(page.get_by_text("Acesso rápido")).to_be_visible()


@pytest.fixture
def pendente(criar_usuario):
    return criar_usuario(
        "novo.admin@sigrah.test",
        GROUPS_TYPE.ADMIN,
        matricula="MAT-2",
        is_approved=False,
        is_active=False,
    )


def abrir_aprovacoes(logar, admin, url):
    page = logar(admin)
    page.goto(url("/user/aprovacoes/"))
    return page


def test_listas_de_ativos_e_pendentes(logar, admin, pendente, url):
    page = abrir_aprovacoes(logar, admin, url)
    ativos = page.locator("#lista-admins-ativos tr")
    pendentes = page.locator("#lista-admins-pendentes tr")
    expect(ativos).to_have_count(1)
    expect(ativos.first).to_contain_text(admin.email)
    expect(ativos.first).to_contain_text("Ativo")
    expect(pendentes).to_have_count(1)
    expect(pendentes.first).to_contain_text(pendente.email)
    assert page.erros_js == []


def test_listas_vazias(logar, admin, url):
    User.objects.filter(pk=admin.pk).update(is_active=True)  # só ele, ativo
    page = abrir_aprovacoes(logar, admin, url)
    expect(page.locator("#lista-admins-pendentes")).to_contain_text(
        "Nenhum administrador pendente encontrado."
    )
    # O próprio admin aparece como ativo, então a lista de ativos não fica vazia.
    # Para o estado vazio, a API devolve só pendentes.
    page.route(
        "**/api/users/",
        lambda route: route.fulfill(json=[]),
    )
    page.reload()
    expect(page.locator("#lista-admins-ativos")).to_contain_text(
        "Nenhum administrador ativo encontrado."
    )


@pytest.mark.xfail(
    strict=True,
    reason="BUG: user/api/views.py usa has_perm('approve_administrator') sem o "
    "prefixo do app ('user.approve_administrator'), então só superusuário consegue "
    "aprovar/rejeitar; o admin comum recebe 403.",
)
def test_aprovar_administrador(logar, admin, pendente, url):
    page = abrir_aprovacoes(logar, admin, url)
    page.locator("#lista-admins-pendentes").get_by_role(
        "button", name="Aprovar"
    ).click()
    expect(page.locator("#modal-confirm-action-titulo")).to_have_text(
        "Aprovar Administrador"
    )
    page.locator("#modal-confirm-action-button").click()

    expect(page.locator("#lista-admins-ativos tr")).to_have_count(2, timeout=2000)
    expect(page.locator("#lista-admins-pendentes")).to_contain_text(
        "Nenhum administrador pendente"
    )
    pendente.refresh_from_db()
    assert pendente.is_approved and pendente.is_active


@pytest.mark.xfail(
    strict=True,
    reason="BUG: user/api/views.py usa has_perm('approve_administrator') sem o "
    "prefixo do app ('user.approve_administrator'), então só superusuário consegue "
    "aprovar/rejeitar; o admin comum recebe 403.",
)
def test_rejeitar_administrador(logar, admin, pendente, url):
    page = abrir_aprovacoes(logar, admin, url)
    page.locator("#lista-admins-pendentes").get_by_role(
        "button", name="Rejeitar"
    ).click()
    expect(page.locator("#modal-confirm-action-titulo")).to_have_text(
        "Rejeitar Administrador"
    )
    page.locator("#modal-confirm-action-button").click()

    expect(page.locator("#lista-admins-pendentes")).to_contain_text(
        "Nenhum administrador pendente", timeout=2000
    )
    pendente.refresh_from_db()
    assert pendente.is_rejected and not pendente.is_active


def test_trocar_de_rejeitar_para_aprovar_restaura_a_cor(logar, admin, pendente, url):
    page = abrir_aprovacoes(logar, admin, url)
    page.locator("#lista-admins-pendentes").get_by_role(
        "button", name="Rejeitar"
    ).click()
    page.locator("#modal-confirm-action .close-confirm-action-modal").last.click()
    page.locator("#lista-admins-pendentes").get_by_role(
        "button", name="Aprovar"
    ).click()
    expect(page.locator("#modal-confirm-action-button")).to_have_text("Aprovar")
    expect(page.locator("#modal-confirm-action .bg-red-600")).to_have_count(0)


def test_clique_fora_dos_botoes_nao_abre_modal(logar, admin, pendente, url):
    page = abrir_aprovacoes(logar, admin, url)
    page.locator("#lista-admins-pendentes tr td").first.click()
    expect(page.locator("#modal-confirm-action")).not_to_have_attribute("open", "")


@pytest.mark.xfail(
    strict=True,
    reason="UX: o erro da aprovação aparece num alert() do navegador, não no "
    "componente de feedback.",
)
def test_erro_ao_aprovar_usa_o_feedback(logar, admin, pendente, url):
    from e2e.conftest import toasts

    page = abrir_aprovacoes(logar, admin, url)
    falhar_api(page, "**/approve/", status=400, corpo='{"detail": "Não pode."}')
    page.on("dialog", lambda dialog: dialog.dismiss())
    page.locator("#lista-admins-pendentes").get_by_role(
        "button", name="Aprovar"
    ).click()
    page.locator("#modal-confirm-action-button").click()
    expect(toasts(page)).to_have_text(["Não pode.×"], timeout=1500)


def test_erro_ao_aprovar_mostra_o_motivo(logar, admin, pendente, url):
    page = abrir_aprovacoes(logar, admin, url)
    falhar_api(page, "**/approve/", status=400, corpo='{"detail": "Não pode."}')
    mensagens = []
    page.on(
        "dialog", lambda dialog: (mensagens.append(dialog.message), dialog.dismiss())
    )
    page.locator("#lista-admins-pendentes").get_by_role(
        "button", name="Aprovar"
    ).click()
    page.locator("#modal-confirm-action-button").click()
    expect(
        page.locator("#lista-admins-pendentes").get_by_role("button", name="Aprovar")
    ).to_be_enabled()
    assert mensagens == ["Não pode."]


def test_erro_sem_detail_ao_aprovar(logar, admin, pendente, url):
    page = abrir_aprovacoes(logar, admin, url)
    falhar_api(page, "**/approve/", status=500, corpo="{}")
    mensagens = []
    page.on(
        "dialog", lambda dialog: (mensagens.append(dialog.message), dialog.dismiss())
    )
    page.locator("#lista-admins-pendentes").get_by_role(
        "button", name="Aprovar"
    ).click()
    page.locator("#modal-confirm-action-button").click()
    expect(
        page.locator("#lista-admins-pendentes").get_by_role("button", name="Aprovar")
    ).to_be_enabled()
    assert mensagens == ["Não foi possível realizar a operação."]


@pytest.mark.xfail(
    strict=True,
    reason="UX: se a lista de administradores falhar, a tela fica vazia sem aviso.",
)
def test_falha_ao_listar_administradores_avisa(logar, admin, url):
    from e2e.conftest import toasts

    page = logar(admin)
    falhar_api(page, "**/api/users/")
    page.goto(url("/user/aprovacoes/"))
    expect(toasts(page)).to_have_count(1, timeout=1500)


def test_superusuario_aprova_e_rejeita(criar_usuario, logar, url):
    """Caminho feliz da tela (hoje só o superusuário passa na checagem da API)."""
    chefe = criar_usuario(
        "chefe@sigrah.test",
        GROUPS_TYPE.ADMIN,
        matricula="M-0",
        is_superuser=True,
        is_staff=True,
    )
    aprovar = criar_usuario(
        "a1@sigrah.test",
        GROUPS_TYPE.ADMIN,
        matricula="M-1",
        is_approved=False,
        is_active=False,
    )
    rejeitar = criar_usuario(
        "a2@sigrah.test",
        GROUPS_TYPE.ADMIN,
        matricula="M-2",
        is_approved=False,
        is_active=False,
    )
    page = abrir_aprovacoes(logar, chefe, url)
    pendentes = page.locator("#lista-admins-pendentes")

    pendentes.locator("tr", has_text=aprovar.email).get_by_role(
        "button", name="Aprovar"
    ).click()
    page.locator("#modal-confirm-action-button").click()
    expect(page.locator("#modal-confirm-action")).not_to_have_attribute("open", "")
    expect(page.locator("#lista-admins-ativos")).to_contain_text(aprovar.email)

    pendentes.locator("tr", has_text=rejeitar.email).get_by_role(
        "button", name="Rejeitar"
    ).click()
    expect(page.locator("#modal-confirm-action-button")).to_have_class(
        re.compile("bg-red-600")
    )
    page.locator("#modal-confirm-action-button").click()
    expect(pendentes).to_contain_text("Nenhum administrador pendente encontrado.")

    aprovar.refresh_from_db()
    rejeitar.refresh_from_db()
    assert aprovar.is_approved and rejeitar.is_rejected
