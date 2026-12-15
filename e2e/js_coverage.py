"""
Relatório da cobertura JS coletada pela suíte E2E (`pytest --js-coverage`).

Uso:  uv run python e2e/js_coverage.py [--md caminho.md]

Lê e2e/.coverage/js-v8.json (cobertura V8 por bloco, de cada página visitada),
junta as execuções e mostra, por arquivo:
- linhas: % das linhas com código que executaram;
- código: % dos caracteres de código (sem espaços) que executaram;
- funções: funções chamadas / total;
- trechos não executados: cada bloco contínuo que nunca rodou (um `if`, um
  `else`, um `catch`, uma função inteira...), com a linha e o início do trecho.
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = Path(__file__).resolve().parent / ".coverage" / "js-v8.json"


def localizar_fonte(url):
    caminho = urlparse(url).path  # /static/js/cano.js
    relativo = caminho.split("/static/", 1)[1]
    candidatos = [RAIZ / "static" / relativo, *RAIZ.glob(f"*/static/{relativo}")]
    for candidato in candidatos:
        if candidato.exists() and ".venv" not in candidato.parts:
            return candidato
    return None


def contagens_por_caractere(tamanho, functions):
    """Aplica os ranges do V8 do mais externo para o mais interno."""
    ranges = [r for f in functions for r in f["ranges"]]
    ranges.sort(key=lambda r: (r["startOffset"], -r["endOffset"]))
    contagens = [0] * tamanho
    for r in ranges:
        fim = min(r["endOffset"], tamanho)
        contagens[r["startOffset"] : fim] = [r["count"]] * (fim - r["startOffset"])
    return contagens


def analisar(fonte, execucoes):
    # newline="" mantém o \r dos arquivos CRLF, senão os offsets do V8 não batem.
    with open(fonte, encoding="utf-8", newline="") as arquivo:
        texto = arquivo.read()
    # O V8 conta offsets em UTF-16; os arquivos aqui são BMP, então bate com str.
    executado = [False] * len(texto)
    funcoes = {}

    for functions in execucoes:
        contagens = contagens_por_caractere(len(texto), functions)
        for i, c in enumerate(contagens):
            if c > 0:
                executado[i] = True
        for f in functions:
            r = f["ranges"][0]
            if r["startOffset"] == 0 and r["endOffset"] >= len(texto) - 1:
                continue  # o próprio script
            chave = (r["startOffset"], r["endOffset"])
            nome = f["functionName"] or "(anônima)"
            anterior = funcoes.get(chave, (nome, False))
            funcoes[chave] = (nome, anterior[1] or r["count"] > 0)

    codigo = [i for i, ch in enumerate(texto) if not ch.isspace()]
    linhas_de = [0] * len(texto)
    linha = 1
    for i, ch in enumerate(texto):
        linhas_de[i] = linha
        if ch == "\n":
            linha += 1

    linhas_codigo = defaultdict(lambda: False)
    for i in codigo:
        linhas_codigo[linhas_de[i]] |= executado[i]

    # Trechos contínuos (só código) que nunca executaram.
    trechos = []
    inicio = None
    for i in codigo:
        if not executado[i]:
            if inicio is None:
                inicio = i
            fim = i
        elif inicio is not None:
            trechos.append((inicio, fim))
            inicio = None
    if inicio is not None:
        trechos.append((inicio, fim))

    # Ignora sobras de 1-2 caracteres (ex.: "}" ou ");" de um bloco já contado).
    trechos = [(a, b) for a, b in trechos if len(texto[a : b + 1].strip()) > 2]

    return {
        "linhas": (sum(linhas_codigo.values()), len(linhas_codigo)),
        "codigo": (sum(executado[i] for i in codigo), len(codigo)),
        "funcoes": (sum(1 for _, ok in funcoes.values() if ok), len(funcoes)),
        "funcoes_nao_chamadas": sorted(
            (linhas_de[a], nome) for (a, _), (nome, ok) in funcoes.items() if not ok
        ),
        "trechos": [
            (
                linhas_de[a],
                linhas_de[b],
                " ".join(texto[a : b + 1].split())[:90],
            )
            for a, b in trechos
        ],
    }


def pct(par):
    feito, total = par
    return 100.0 if total == 0 else 100.0 * feito / total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--md", help="Também grava o relatório em Markdown")
    parser.add_argument("--entrada", default=str(ENTRADA))
    args = parser.parse_args()

    entrada = Path(args.entrada)
    if not entrada.exists():
        sys.exit(f"{entrada} não existe. Rode: uv run pytest --js-coverage")

    por_arquivo = defaultdict(list)
    for item in json.loads(entrada.read_text()):
        fonte = localizar_fonte(item["url"])
        if fonte:
            por_arquivo[fonte].append(item["functions"])

    # Arquivos de static/js que nenhum teste carregou também entram (0%).
    todos = {
        p
        for p in [*RAIZ.glob("static/js/*.js"), *RAIZ.glob("*/static/js/*.js")]
        if ".venv" not in p.parts
    }

    resultados = {}
    for fonte in sorted(todos):
        execucoes = por_arquivo.get(fonte, [])
        resultados[fonte.relative_to(RAIZ)] = analisar(fonte, execucoes)

    linhas = [
        "| Arquivo | Linhas | Código | Funções | Trechos não executados |",
        "|---|---|---|---|---|",
    ]
    soma = {"linhas": [0, 0], "codigo": [0, 0], "funcoes": [0, 0]}
    for caminho, r in resultados.items():
        for chave, total in soma.items():
            total[0] += r[chave][0]
            total[1] += r[chave][1]
        linhas.append(
            f"| `{caminho}` | {pct(r['linhas']):.1f}% ({r['linhas'][0]}/{r['linhas'][1]}) "
            f"| {pct(r['codigo']):.1f}% | {r['funcoes'][0]}/{r['funcoes'][1]} "
            f"| {len(r['trechos'])} |"
        )
    linhas.append(
        f"| **Total** | **{pct(soma['linhas']):.1f}%** ({soma['linhas'][0]}/{soma['linhas'][1]}) "
        f"| **{pct(soma['codigo']):.1f}%** | **{soma['funcoes'][0]}/{soma['funcoes'][1]}** "
        f"| **{sum(len(r['trechos']) for r in resultados.values())}** |"
    )

    detalhes = []
    for caminho, r in resultados.items():
        if not r["trechos"]:
            continue
        detalhes.append(f"\n### `{caminho}`\n")
        for ini, fim, trecho in r["trechos"]:
            faixa = f"{ini}" if ini == fim else f"{ini}-{fim}"
            detalhes.append(f"- L{faixa}: `{trecho}`")

    relatorio = "## Cobertura JS (E2E)\n\n" + "\n".join(linhas)
    if detalhes:
        relatorio += "\n\n## Trechos não executados\n" + "\n".join(detalhes)
    print(relatorio)

    if args.md:
        Path(args.md).write_text(relatorio + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
