function normalizar(valor) {
    return String(valor ?? "")
        .trim()
        .normalize("NFD")
        .replace(/[̀-ͯ]/g, "")
        .toLocaleLowerCase("pt-BR");
}

function vazio(valor) {
    return valor === null || valor === undefined || valor === "";
}

export function criarFiltros({
    form,
    chips,
    resumo,
    limpar,
    filtros,
    nomeItem = { singular: "item", plural: "itens" },
    aoFiltrar,
}) {
    const ativos = filtros.filter((filtro) => filtro.campo);
    const ehTexto = (filtro) => filtro.campo instanceof HTMLInputElement;
    let itens = [];
    let inicializado = false;

    const textoPadrao = new Map(
        ativos
            .filter((filtro) => !ehTexto(filtro))
            .map((filtro) => [filtro, filtro.campo.options[0]?.textContent ?? ""])
    );

    function valorAtual(filtro) {
        return ehTexto(filtro) ? filtro.campo.value.trim() : filtro.campo.value;
    }

    function selecionados() {
        return ativos.filter((filtro) => valorAtual(filtro) !== "");
    }

    function popularOpcoes() {
        ativos.filter((filtro) => !ehTexto(filtro)).forEach((filtro) => {
            const atual = filtro.campo.value;
            const opcoes = new Map();

            itens.forEach((item) => {
                const valor = filtro.valor(item);
                if (vazio(valor)) return;

                const chave = normalizar(valor);
                if (!opcoes.has(chave)) {
                    opcoes.set(chave, {
                        valor: String(valor),
                        texto: String(filtro.texto?.(item) ?? valor),
                    });
                }
            });

            const ordenadas = [...opcoes.values()].sort((a, b) =>
                filtro.numerico
                    ? Number(a.valor) - Number(b.valor)
                    : a.texto.localeCompare(b.texto, "pt-BR", {
                        numeric: true,
                        sensitivity: "base",
                    })
            );

            filtro.campo.replaceChildren(new Option(textoPadrao.get(filtro), ""));
            ordenadas.forEach(({ valor, texto }) => filtro.campo.add(new Option(texto, valor)));

            definirValor(filtro, atual);
        });
    }

    function definirValor(filtro, valor) {
        if (ehTexto(filtro)) {
            filtro.campo.value = valor ?? "";
            return;
        }

        const opcao = [...filtro.campo.options].find(
            (item) => item.value !== "" && normalizar(item.value) === normalizar(valor)
        );
        filtro.campo.value = opcao?.value ?? "";
    }

    function restaurarDaUrl() {
        const parametros = new URLSearchParams(window.location.search);
        ativos.forEach((filtro) => {
            if (parametros.has(filtro.chave)) {
                definirValor(filtro, parametros.get(filtro.chave));
            }
        });
    }

    function atualizarUrl() {
        const url = new URL(window.location.href);
        ativos.forEach((filtro) => {
            url.searchParams.delete(filtro.chave);
            const valor = valorAtual(filtro);
            if (valor) url.searchParams.set(filtro.chave, valor);
        });
        window.history.replaceState(null, "", url);
    }

    function renderizarChips() {
        if (!chips) return;

        chips.replaceChildren(
            ...selecionados().map((filtro) => {
                const valor = ehTexto(filtro)
                    ? `${valorAtual(filtro)}${filtro.sufixo ?? ""}`
                    : filtro.campo.selectedOptions[0]?.textContent ?? "";
                const texto = `${filtro.rotulo}: ${valor}`;

                const chip = document.createElement("span");
                chip.className = "inline-flex items-center gap-1 px-3 py-1 bg-sky-200 rounded-2xl";
                chip.textContent = texto;

                const remover = document.createElement("button");
                remover.type = "button";
                remover.className = "ml-2 text-sky-900 hover:text-sky-700 cursor-pointer";
                remover.textContent = " ×";
                remover.setAttribute("aria-label", `Remover filtro ${texto}`);
                remover.addEventListener("click", () => {
                    filtro.campo.value = "";
                    aplicar();
                });

                chip.appendChild(remover);
                return chip;
            })
        );
        chips.classList.toggle("hidden", chips.childElementCount === 0);
    }

    function renderizarResumo(quantidade) {
        if (!resumo) return;

        const filtrando = selecionados().length > 0;
        resumo.classList.toggle("hidden", !filtrando);
        if (!filtrando) {
            resumo.textContent = "";
            return;
        }

        const nome = itens.length === 1 ? nomeItem.singular : nomeItem.plural;
        resumo.textContent = `Mostrando ${quantidade} de ${itens.length} ${nome}`;
    }

    function corresponde(item) {
        return selecionados().every((filtro) => {
            const valorItem = normalizar(filtro.valor(item));
            const buscado = normalizar(valorAtual(filtro));
            return ehTexto(filtro) ? valorItem.includes(buscado) : valorItem === buscado;
        });
    }

    function aplicar() {
        const filtrados = itens.filter(corresponde);

        renderizarChips();
        renderizarResumo(filtrados.length);
        atualizarUrl();
        aoFiltrar?.(filtrados, { filtrando: selecionados().length > 0 });
    }

    let espera = null;
    function aplicarAoDigitar() {
        clearTimeout(espera);
        espera = setTimeout(aplicar, 200);
    }

    ativos.forEach((filtro) => {
        if (ehTexto(filtro)) {
            filtro.campo.addEventListener("input", aplicarAoDigitar);
        } else {
            filtro.campo.addEventListener("change", aplicar);
        }
    });

    form?.addEventListener("submit", (event) => {
        event.preventDefault();
        aplicar();
    });

    limpar?.addEventListener("click", (event) => {
        event.preventDefault();
        clearTimeout(espera);
        ativos.forEach((filtro) => {
            filtro.campo.value = "";
        });
        aplicar();
    });

    return {
        /** Recebe a lista vinda da API, atualiza as opções e reaplica os filtros. */
        definirItens(novosItens) {
            itens = novosItens ?? [];
            popularOpcoes();
            if (!inicializado) {
                restaurarDaUrl();
                inicializado = true;
            }
            aplicar();
        },
        get filtrando() {
            return selecionados().length > 0;
        },
    };
}
