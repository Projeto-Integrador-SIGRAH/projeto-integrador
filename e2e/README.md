# Testes E2E (Playwright)

Testes de ponta a ponta das telas, rodando num navegador de verdade contra o Django
(`live_server` do pytest-django, com banco de teste próprio). Não mexem no seu banco.

## Instalação (uma vez)

```bash
uv sync                               # instala o grupo dev (pytest, pytest-django, pytest-playwright, coverage)
uv run playwright install chromium    # baixa o Chromium do Playwright
```

Se preferir usar o Google Chrome já instalado, pule o `playwright install` e
acrescente `--browser-channel chrome` aos comandos abaixo.

O CSS do Tailwind é gerado sozinho na primeira execução (`manage.py tailwind build`),
porque as checagens de visibilidade dependem das classes (`hidden` etc.).
A tela do mapa carrega o Leaflet de `cdn.jsdelivr.net`, então precisa de internet.

## Rodando

```bash
uv run pytest                          # todos os testes E2E (headless)
uv run pytest e2e/test_canos.py        # uma tela
uv run pytest -k inativar              # por nome
uv run pytest --headed --slowmo 300    # vendo o navegador
uv run pytest --tracing retain-on-failure   # trace do Playwright quando falha (abra com `uv run playwright show-trace`)
```

Os testes unitários continuam no `uv run python manage.py test`.

## Cobertura

```bash
# Python (views, serializers, models...) + JS (static/js)
uv run coverage run -m pytest --js-coverage
uv run coverage report            # tabela no terminal (linhas e branches)
uv run coverage html              # htmlcov/index.html
uv run python e2e/js_coverage.py  # tabela do JS + trechos que não executaram
```

Para somar com os testes unitários: `uv run coverage run -a manage.py test` depois do comando acima.

A cobertura JS vem do V8 (Chrome DevTools Protocol), por bloco: cada `if`, `else`,
`catch`, `??` ou função que nunca rodou aparece listado com a linha.

## Convenções

- `pytestmark = pytest.mark.django_db(transaction=True)` em todo arquivo: o servidor
  roda em outra thread e só enxerga dados com o banco transacional.
- Login rápido com a fixture `logar(usuario)` (cookie de sessão); a tela de login
  é testada em `test_autenticacao.py`.
- Erros de API e queda de rede são simulados com `falhar_api` e `derrubar_rede`
  (`page.route`), para cobrir os ramos de falha do front.
- Ação que faz o próprio JS navegar (login, logout, reload): use
  `page.acao_que_navega(acao)`, para a cobertura JS da página não se perder.
- `page.erros_js` guarda os erros de JavaScript da página.
- Bugs conhecidos ficam como `@pytest.mark.xfail(strict=True, reason="BUG: ...")`:
  a suíte continua verde e, quando o bug for corrigido, o teste passa a falhar
  avisando que o `xfail` pode sair.
