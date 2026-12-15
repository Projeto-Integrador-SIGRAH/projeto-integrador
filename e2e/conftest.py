"""
Infraestrutura da suíte E2E (Playwright + pytest-django).

- Sobe o Django com `live_server` (mesmo processo, então o coverage.py mede as views).
- Cria os dados básicos (grupos vêm do post_migrate, ver user/permissions.py).
- Loga sem passar pela tela (cookie de sessão), exceto nos testes de login.
- Com `--js-coverage`, coleta a cobertura V8 dos arquivos de static/js via CDP
  e grava em e2e/.coverage/js-v8.json para o relatório (e2e/js_coverage.py).
"""

import json
import os
from datetime import date
from pathlib import Path

import pytest
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.management import call_command
from django.test import Client
from playwright.sync_api import Error as PlaywrightError

# O Playwright síncrono roda um event loop; sem isso o ORM recusa as chamadas.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

BASE_DIR = Path(__file__).resolve().parent.parent
CSS_TAILWIND = BASE_DIR / "theme" / "static" / "css" / "dist" / "styles.css"
COBERTURA_DIR = Path(__file__).resolve().parent / ".coverage"
SENHA = "SenhaForte123!"


# --------------------------------------------------------------------------- #
# Opções e configuração
# --------------------------------------------------------------------------- #
def pytest_addoption(parser):
    parser.addoption(
        "--js-coverage",
        action="store_true",
        default=False,
        help="Coleta a cobertura V8 dos arquivos static/js (só Chromium).",
    )


@pytest.fixture(scope="session", autouse=True)
def css_tailwind():
    """As checagens de visibilidade dependem das classes do Tailwind (ex.: hidden)."""
    if not CSS_TAILWIND.exists():
        call_command("tailwind", "build")


@pytest.fixture(autouse=True)
def _static_sem_manifest(settings):
    # Com DEBUG=False (padrão nos testes) o Manifest exige collectstatic.
    settings.STORAGES = {
        **settings.STORAGES,
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    }


@pytest.fixture(autouse=True)
def _limpa_cache():
    # O throttle da recuperação de senha usa o cache.
    cache.clear()


@pytest.fixture
def browser_context_args(browser_context_args):
    return {
        **browser_context_args,
        "viewport": {"width": 1400, "height": 900},
        "locale": "pt-BR",
        "timezone_id": "America/Fortaleza",
    }


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args):
    # Localhost não deve passar por proxy corporativo/ambiente.
    args = {**browser_type_launch_args}
    # Sem troca de processo nas navegações (bfcache), para a cobertura V8 de uma
    # página continuar disponível depois de navegar para outra.
    args["args"] = [
        *args.get("args", []),
        "--disable-features=BackForwardCache,ProactivelySwapBrowsingInstance",
    ]
    proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
    if proxy:
        args["proxy"] = {"server": proxy, "bypass": "127.0.0.1,localhost"}
    return args


# --------------------------------------------------------------------------- #
# Página com erros de console e cobertura JS
# --------------------------------------------------------------------------- #
_cobertura_js = []


@pytest.fixture
def page(page, request):
    """
    A `page` do pytest-playwright com:
    - `page.erros_js`: erros de JS (pageerror) da página, para os testes conferirem;
    - cobertura V8 quando `--js-coverage` está ligado.
    """
    page.erros_js = []
    page.on("pageerror", lambda erro: page.erros_js.append(str(erro)))
    page.set_default_timeout(5000)

    cdp = None
    if request.config.getoption("--js-coverage"):
        cdp = page.context.new_cdp_session(page)
        cdp.send("Profiler.enable")
        cdp.send("Profiler.startPreciseCoverage", {"callCount": True, "detailed": True})
        # Os scripts da página atual são descartados quando ela navega, então a
        # cobertura é lida antes de cada goto/reload. Navegações disparadas pelo
        # próprio JS passam por page.acao_que_navega() (ver abaixo).
        goto_original, reload_original = page.goto, page.reload

        def goto(*args, **kwargs):
            _coleta(cdp)
            return goto_original(*args, **kwargs)

        def reload(*args, **kwargs):
            _coleta(cdp)
            return reload_original(*args, **kwargs)

        page.goto, page.reload = goto, reload

    page.acao_que_navega = lambda acao: _acao_que_navega(page, acao, cdp)

    yield page

    if cdp:
        _coleta(cdp)


def _acao_que_navega(page, acao, cdp, timeout_ms=5000):
    """
    Executa uma ação que faz o JS navegar (redirecionar depois do login, reload...).

    A navegação é segurada (abortada) para dar tempo de ler a cobertura da página
    atual, e depois é refeita com page.goto. Devolve a URL de destino.
    Sem --js-coverage, também funciona igual, então os testes não mudam.
    """
    destino = {}

    def _segura(route):
        requisicao = route.request
        if (
            "url" not in destino
            and requisicao.is_navigation_request()
            and requisicao.frame == page.main_frame
        ):
            destino["url"] = requisicao.url
            return route.abort("aborted")
        return route.fallback()

    page.route("**/*", _segura)
    try:
        acao()
        esperado = 0
        while "url" not in destino and esperado < timeout_ms:
            page.wait_for_timeout(50)
            esperado += 50
    finally:
        page.unroute("**/*", _segura)

    assert "url" in destino, "A ação não navegou para outra página."
    page.wait_for_timeout(50)  # deixa o JS terminar o que vinha antes de navegar
    page.goto(destino["url"])  # o goto já lê a cobertura antes de navegar
    return destino["url"]


def _coleta(cdp):
    try:
        resultado = cdp.send("Profiler.takePreciseCoverage")
    except PlaywrightError:  # página já fechada
        return
    for script in resultado["result"]:
        if "/static/js/" in script["url"]:
            _cobertura_js.append(
                {"url": script["url"], "functions": script["functions"]}
            )


def pytest_sessionfinish(session):
    if not session.config.getoption("--js-coverage", default=False):
        return
    COBERTURA_DIR.mkdir(exist_ok=True)
    (COBERTURA_DIR / "js-v8.json").write_text(json.dumps(_cobertura_js))


# --------------------------------------------------------------------------- #
# Dados
# --------------------------------------------------------------------------- #
@pytest.fixture
def criar_usuario(db):
    from user.models import User
    from user.permissions import GROUPS_TYPE

    def _criar(email, grupo=GROUPS_TYPE.CIDADAO, **extra):
        dados = {
            "nome": email.split("@")[0].title(),
            "username": email,
            "is_active": True,
            "is_approved": True,
            **extra,
        }
        usuario = User.objects.create_user(email=email, password=SENHA, **dados)
        usuario.groups.add(Group.objects.get(name=grupo))
        return usuario

    return _criar


@pytest.fixture
def admin(criar_usuario):
    from user.permissions import GROUPS_TYPE

    return criar_usuario("admin@sigrah.test", GROUPS_TYPE.ADMIN, matricula="ADM-1")


@pytest.fixture
def cidadao(criar_usuario):
    return criar_usuario("cidadao@sigrah.test")


@pytest.fixture
def outro_cidadao(criar_usuario):
    return criar_usuario("vizinho@sigrah.test")


@pytest.fixture
def material(db):
    from canos.models import Material

    return Material.objects.create(tipo="PVC")


@pytest.fixture
def equipe(db):
    from canos.models import Equipe

    return Equipe.objects.create(nome="Equipe Centro")


@pytest.fixture
def criar_cano(admin, material, equipe):
    from canos.models import Cano

    contador = {"n": 0}

    def _criar(**extra):
        contador["n"] += 1
        n = contador["n"]
        dados = {
            "codigo": f"CANO-{n:03d}",
            "coordenadas": json.dumps(
                [[-6.11 + n * 0.001, -38.2], [-6.11 + n * 0.001, -38.199]]
            ),
            "diametro_mm": 100,
            "material": material,
            "equipe_responsavel": equipe,
            "data_instalacao": date(2026, 1, 1),
            "user": admin,
            **extra,
        }
        return Cano.objects.create(**dados)

    return _criar


@pytest.fixture
def criar_alerta(cidadao):
    from alertas.models import Alerta

    def _criar(cano, **extra):
        dados = {
            "cano": cano,
            "user": cidadao,
            "titulo": "Vazamento na rua",
            "descricao": "Água escorrendo pela calçada desde cedo.",
            **extra,
        }
        return Alerta.objects.create(**dados)

    return _criar


# --------------------------------------------------------------------------- #
# Login
# --------------------------------------------------------------------------- #
@pytest.fixture
def logar(transactional_db, live_server, page):
    """Loga o usuário pelo cookie de sessão (rápido) e devolve a página."""

    def _logar(usuario):
        client = Client()
        client.force_login(usuario)
        page.context.clear_cookies()
        page.context.add_cookies(
            [
                {
                    "name": "sessionid",
                    "value": client.cookies["sessionid"].value,
                    "url": live_server.url,
                }
            ]
        )
        return page

    return _logar


@pytest.fixture
def url(transactional_db, live_server):
    # transactional_db antes do live_server: o servidor roda em outra thread e só
    # enxerga os dados do teste (e pode usar o banco) com o banco transacional.
    def _url(caminho):
        return f"{live_server.url}{caminho}"

    return _url


# --------------------------------------------------------------------------- #
# Helpers de tela
# --------------------------------------------------------------------------- #
def toasts(page):
    """Os toasts do componente de feedback (templates/partials/feedback.html)."""
    return page.locator("#feedback-lista > div")


def falhar_api(page, padrao, status=500, corpo="{}", metodo=None):
    """Faz uma rota da API responder com erro (para cobrir os ramos de falha)."""

    def _handler(route):
        if metodo and route.request.method != metodo:
            return route.fallback()
        return route.fulfill(status=status, body=corpo, content_type="application/json")

    page.route(padrao, _handler)


def derrubar_rede(page, padrao, metodo=None):
    """Simula queda de conexão numa rota (fetch rejeita)."""

    def _handler(route):
        if metodo and route.request.method != metodo:
            return route.fallback()
        return route.abort("connectionrefused")

    page.route(padrao, _handler)
