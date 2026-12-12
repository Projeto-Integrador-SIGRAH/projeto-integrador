"""Login, logout, acesso sem login, cadastro (cidadão e admin) e recuperação de senha."""

import re

import pytest
from django.core import mail
from playwright.sync_api import expect

from e2e.conftest import SENHA, derrubar_rede
from user.models import PasswordResetRequest, User

pytestmark = pytest.mark.django_db(transaction=True)


# --------------------------------------------------------------------------- #
# Acesso e login
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("caminho", ["/", "/canos/", "/alertas/", "/user/painel/"])
def test_paginas_internas_exigem_login(page, url, caminho):
    page.goto(url(caminho))
    expect(page).to_have_url(re.compile(r"/user/login/\?next="))


def test_login_com_sucesso_vai_para_o_mapa(page, url, cidadao):
    page.goto(url("/user/login/"))
    page.locator('#login-form [name="email"]').fill(cidadao.email)
    page.locator('#login-form [name="password"]').fill(SENHA)
    # O login redireciona pelo JS.
    page.acao_que_navega(page.get_by_role("button", name="Entrar").click)
    expect(page).to_have_url(url("/"))
    expect(page.locator("#map")).to_be_visible()


def test_login_com_senha_errada_mostra_erro(page, url, cidadao):
    page.goto(url("/user/login/"))
    page.locator('#login-form [name="email"]').fill(cidadao.email)
    page.locator('#login-form [name="password"]').fill("errada")
    page.get_by_role("button", name="Entrar").click()
    expect(page.locator("#form-errors")).to_have_text("Email ou senha incorretos.")
    expect(page).to_have_url(url("/user/login/"))


def test_admin_pendente_nao_entra(page, url, criar_usuario):
    pendente = criar_usuario(
        "pendente@sigrah.test", "ADMIN", is_approved=False, matricula="X"
    )
    page.goto(url("/user/login/"))
    page.locator('#login-form [name="email"]').fill(pendente.email)
    page.locator('#login-form [name="password"]').fill(SENHA)
    page.get_by_role("button", name="Entrar").click()
    expect(page.locator("#form-errors")).to_be_visible()
    expect(page).to_have_url(url("/user/login/"))


def test_login_sem_conexao(page, url, cidadao):
    page.goto(url("/user/login/"))
    derrubar_rede(page, "**/api/users/login/")
    page.locator('#login-form [name="email"]').fill(cidadao.email)
    page.locator('#login-form [name="password"]').fill(SENHA)
    page.get_by_role("button", name="Entrar").click()
    expect(page.locator("#form-errors")).to_have_text(
        "Não foi possível conectar ao serviço de login."
    )


def test_logout_volta_para_o_login(logar, url, cidadao):
    page = logar(cidadao)
    page.goto(url("/canos/"))
    page.acao_que_navega(page.get_by_role("button", name="Sair").click)
    expect(page).to_have_url(url("/user/login/"))
    page.goto(url("/canos/"))
    expect(page).to_have_url(re.compile(r"/user/login/\?next="))


def test_links_da_tela_de_login(page, url):
    page.goto(url("/user/login/"))
    page.get_by_role("link", name="Ainda não tenho cadastro").click()
    expect(page).to_have_url(url("/user/cadastro/"))
    page.goto(url("/user/login/"))
    page.get_by_role("link", name="Esqueci minha senha").click()
    expect(page).to_have_url(url("/user/reset_password/"))


# --------------------------------------------------------------------------- #
# Cadastro
# --------------------------------------------------------------------------- #
def preencher_cadastro(
    page, email, senha="NovaSenha#2026", confirmacao=None, matricula=None
):
    form = page.locator("#registration-form")
    form.locator('[name="nome"]').fill("Maria da Silva")
    form.locator('[name="email"]').fill(email)
    if matricula is not None:
        form.locator('[name="matricula"]').fill(matricula)
    form.locator('[name="password"]').fill(senha)
    form.locator('[name="confirm_password"]').fill(confirmacao or senha)


def test_cadastro_de_cidadao(page, url):
    page.goto(url("/user/cadastro/"))
    expect(page.locator('#registration-form [name="matricula"]')).to_have_count(0)
    preencher_cadastro(page, "maria@sigrah.test")
    destino = page.acao_que_navega(
        lambda: (
            page.get_by_role("button", name="Enviar").click(),
            expect(page.locator("#form-success")).to_have_text("Cadastro realizado!"),
        )
    )

    assert destino == url("/user/login/")
    expect(page).to_have_url(url("/user/login/"))
    usuario = User.objects.get(email="maria@sigrah.test")
    assert usuario.is_approved and usuario.groups.filter(name="CIDADAO").exists()


def test_cadastro_com_email_repetido(page, url, cidadao):
    page.goto(url("/user/cadastro/"))
    preencher_cadastro(page, cidadao.email)
    page.get_by_role("button", name="Enviar").click()
    expect(page.locator("#form-errors")).to_contain_text("e-mail já existe")
    expect(page.get_by_role("button", name="Enviar")).to_be_enabled()


@pytest.mark.xfail(
    strict=True,
    reason="UX: o validador único do model responde antes do validate_email, então "
    "aparece 'usuário com este e-mail já existe.' (minúsculo) e a mensagem "
    "'Já existe um cadastro com este e-mail.' nunca é usada.",
)
def test_cadastro_com_email_repetido_usa_a_mensagem_do_projeto(page, url, cidadao):
    page.goto(url("/user/cadastro/"))
    preencher_cadastro(page, cidadao.email)
    page.get_by_role("button", name="Enviar").click()
    expect(page.locator("#form-errors")).to_have_text(
        "Já existe um cadastro com este e-mail.", timeout=1500
    )


def test_cadastro_com_senhas_diferentes(page, url):
    page.goto(url("/user/cadastro/"))
    preencher_cadastro(page, "joao@sigrah.test", confirmacao="OutraSenha#2026")
    page.get_by_role("button", name="Enviar").click()
    expect(page.locator("#form-errors")).to_have_text("As senhas não coincidem.")


def test_cadastro_incompleto_nao_envia(page, url):
    page.goto(url("/user/cadastro/"))
    requisicoes = []
    page.on("request", lambda r: r.method == "POST" and requisicoes.append(r))
    page.get_by_role("button", name="Enviar").click()
    page.wait_for_timeout(300)
    assert requisicoes == []


def test_cadastro_sem_conexao(page, url):
    page.goto(url("/user/cadastro/"))
    derrubar_rede(page, "**/api/users/register/")
    preencher_cadastro(page, "ana@sigrah.test")
    page.get_by_role("button", name="Enviar").click()
    expect(page.locator("#form-errors")).to_have_text(
        "Não foi possível conectar ao serviço de cadastro."
    )


def test_cadastro_de_admin_fica_pendente(page, url):
    page.goto(url("/user/cadastro/"))
    page.acao_que_navega(page.locator("#admin").click)  # aba "Admin" (com animação)
    expect(page).to_have_url(url("/user/cadastro_admin/"))

    preencher_cadastro(page, "chefe@sigrah.test", matricula="MAT-9")
    page.acao_que_navega(
        lambda: (
            page.get_by_role("button", name="Enviar").click(),
            expect(page.locator("#form-success")).to_have_text(
                "Cadastro realizado. Aguarde a aprovação de outro administrador!"
            ),
        )
    )
    expect(page).to_have_url(url("/user/login/"))
    usuario = User.objects.get(email="chefe@sigrah.test")
    assert not usuario.is_approved and not usuario.is_active


def test_aba_cidadao_volta_para_o_cadastro_de_cidadao(page, url):
    page.goto(url("/user/cadastro_admin/"))
    page.acao_que_navega(page.locator("#cidadao").click)
    expect(page).to_have_url(url("/user/cadastro/"))


# --------------------------------------------------------------------------- #
# Recuperação de senha
# --------------------------------------------------------------------------- #
def codigo_do_email():
    corpo = mail.outbox[-1].body
    return re.search(r"(\d{6})", corpo).group(1)


def pedir_codigo(page, email, esperar=True):
    page.locator("#reset-email").fill(email)
    page.locator("#request-reset-form button[type=submit]").click()
    if esperar:
        # Espera a resposta (o código é gerado com hash lento) antes de ler o e-mail.
        expect(page.locator("#validate-code-form")).to_be_visible()


def digitar_codigo(page, codigo):
    digitos = page.locator('#validate-code-form [name="code_digit"]')
    digitos.first.click()
    for d in codigo:
        page.keyboard.type(d)


def test_recuperacao_de_senha_completa(page, url, cidadao, mailoutbox):
    page.goto(url("/user/reset_password/"))
    pedir_codigo(page, cidadao.email)
    expect(page.locator("#validate-code-form")).to_be_visible()
    expect(page.locator("#request-reset-form")).to_be_hidden()

    # Código errado primeiro.
    digitar_codigo(page, "000000" if codigo_do_email() != "000000" else "111111")
    page.locator("#validate-code-form button[type=submit]").click()
    expect(page.locator("#verify-reset-errors")).to_have_text(
        "Código inválido ou expirado."
    )

    # Código certo, colado de uma vez.
    page.locator('#validate-code-form [name="code_digit"]').first.evaluate(
        """(el, codigo) => {
            const dados = new DataTransfer(); dados.setData('text', codigo);
            el.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dados, bubbles: true, cancelable: true }));
        }""",
        codigo_do_email(),
    )
    page.locator("#validate-code-form button[type=submit]").click()
    expect(page.locator("#reset-password-form")).to_be_visible()

    # Senhas diferentes.
    page.locator("#password").fill("NovaSenha#2026")
    page.locator("#confirm-password").fill("Outra#2026")
    page.locator("#reset-password-form button[type=submit]").click()
    expect(page.locator("#reset-password-errors")).to_have_text(
        "As senhas não coincidem."
    )

    page.locator("#confirm-password").fill("NovaSenha#2026")
    page.acao_que_navega(page.locator("#reset-password-form button[type=submit]").click)
    expect(page).to_have_url(url("/user/login/"))
    cidadao.refresh_from_db()
    assert cidadao.check_password("NovaSenha#2026")


def test_navegacao_por_teclado_nos_digitos(page, url, cidadao, mailoutbox):
    page.goto(url("/user/reset_password/"))
    pedir_codigo(page, cidadao.email)
    digitos = page.locator('#validate-code-form [name="code_digit"]')
    expect(digitos.first).to_be_focused()

    page.keyboard.type("a1")  # letra é descartada
    expect(digitos.nth(0)).to_have_value("1")
    expect(digitos.nth(1)).to_be_focused()
    page.keyboard.press("ArrowLeft")
    expect(digitos.nth(0)).to_be_focused()
    page.keyboard.press("ArrowRight")
    expect(digitos.nth(1)).to_be_focused()
    page.keyboard.press("Backspace")  # campo vazio volta para o anterior
    expect(digitos.nth(0)).to_be_focused()

    # Colar texto sem dígitos não faz nada.
    digitos.nth(2).evaluate(
        """el => { const d = new DataTransfer(); d.setData('text', 'abc');
        el.dispatchEvent(new ClipboardEvent('paste', { clipboardData: d, bubbles: true, cancelable: true })); }"""
    )
    expect(digitos.nth(2)).to_have_value("")


def test_segundo_pedido_seguido_e_bloqueado(page, url, cidadao, mailoutbox):
    page.goto(url("/user/reset_password/"))
    pedir_codigo(page, cidadao.email)
    expect(page.locator("#validate-code-form")).to_be_visible()

    page.goto(url("/user/reset_password/"))
    pedir_codigo(page, cidadao.email, esperar=False)
    expect(page.locator("#request-reset-errors")).to_contain_text("Aguarde")
    assert PasswordResetRequest.objects.count() == 1


def test_email_sem_conta_nao_revela_nada(page, url, mailoutbox):
    page.goto(url("/user/reset_password/"))
    pedir_codigo(page, "ninguem@sigrah.test")
    expect(page.locator("#validate-code-form")).to_be_visible()
    assert mailoutbox == []


def test_erro_de_validacao_no_pedido_usa_mensagens_do_campo(page, url):
    page.goto(url("/user/reset_password/"))
    page.route(
        "**/api/users/password-reset/**",
        lambda route: route.fulfill(
            status=400, json={"email": ["Insira um endereço de email válido."], "x": 1}
        ),
    )
    pedir_codigo(page, "a@b.co", esperar=False)
    expect(page.locator("#request-reset-errors")).to_have_text(
        "Insira um endereço de email válido."
    )


def test_erro_sem_mensagem_usa_padrao(page, url):
    page.goto(url("/user/reset_password/"))
    page.route(
        "**/api/users/password-reset/**",
        lambda route: route.fulfill(status=500, json={"codigo": 123}),
    )
    pedir_codigo(page, "a@b.co", esperar=False)
    expect(page.locator("#request-reset-errors")).to_have_text(
        "Não foi possível processar sua solicitação."
    )


def test_token_expirado_na_troca_de_senha(page, url, cidadao, mailoutbox):
    page.goto(url("/user/reset_password/"))
    pedir_codigo(page, cidadao.email)
    digitar_codigo(page, codigo_do_email())
    page.locator("#validate-code-form button[type=submit]").click()
    expect(page.locator("#reset-password-form")).to_be_visible()

    PasswordResetRequest.objects.update(reset_token_hash="invalido")
    page.locator("#password").fill("NovaSenha#2026")
    page.locator("#confirm-password").fill("NovaSenha#2026")
    page.locator("#reset-password-form button[type=submit]").click()
    expect(page.locator("#reset-password-errors")).to_have_text(
        "Token inválido ou expirado."
    )
    expect(page.locator("#reset-password-form button[type=submit]")).to_be_enabled()


def test_erro_de_login_sem_mensagem_usa_padrao(page, url, cidadao):
    page.goto(url("/user/login/"))
    page.route("**/api/users/login/", lambda route: route.fulfill(status=400, json={}))
    page.locator('#login-form [name="email"]').fill(cidadao.email)
    page.locator('#login-form [name="password"]').fill(SENHA)
    page.get_by_role("button", name="Entrar").click()
    expect(page.locator("#form-errors")).to_have_text(
        "Não foi possível concluir o login."
    )


def test_erro_de_cadastro_sem_mensagem_usa_padrao(page, url):
    page.goto(url("/user/cadastro/"))
    page.route(
        "**/api/users/register/", lambda route: route.fulfill(status=400, json={})
    )
    preencher_cadastro(page, "x@sigrah.test")
    page.get_by_role("button", name="Enviar").click()
    expect(page.locator("#form-errors")).to_have_text(
        "Não foi possível concluir o cadastro."
    )
