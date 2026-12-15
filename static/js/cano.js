import { mostrarFeedback } from "./feedback.js";
import { CORES_STATUS_CANO, criarCelula, formatarData } from "./utils.js";
import { criarDetalheCano } from "./cano_detalhe.js";

const tabela = document.querySelector("#lista-canos");
const containerTabela = document.querySelector("#container-tabela");
const filtrosForm = document.querySelector("#filtros-canos");
const chipsFiltros = document.querySelector("#chips-filtros-canos");
const resumoFiltros = document.querySelector("#resumo-filtros-canos");
const limparFiltros = document.querySelector("#limpar-filtros-canos");
const filtros = [
    {
        key: "id",
        label: "ID",
        placeholder: "Todos os IDs",
        select: document.querySelector("#filtro-id"),
        getValue: (cano) => cano.codigo,
    },
    {
        key: "material",
        label: "Material",
        placeholder: "Todos os Materiais",
        select: document.querySelector("#filtro-material"),
        getValue: (cano) => cano.material_nome,
    },
    {
        key: "status",
        label: "Status",
        placeholder: "Todos os Status",
        select: document.querySelector("#filtro-status"),
        getValue: (cano) => cano.status_display,
    },
    {
        key: "diametro",
        label: "Diâmetro",
        placeholder: "Todos os Diâmetros",
        select: document.querySelector("#filtro-diametro"),
        getValue: (cano) => cano.diametro_mm,
    },
];

let canos = [];
let filtrosInicializados = false;
window.canoSelecionado = null;

function desmarcarLinha() {
    tabela
        ?.querySelector(".linha-selecionada")
        ?.classList.remove("bg-sky-500", "linha-selecionada");
}

function selecionarLinha(canoId) {
    desmarcarLinha();
    tabela
        ?.querySelector(`tr[data-cano-id="${canoId}"]`)
        ?.classList.add("bg-sky-500", "linha-selecionada");
}

const detalheCano = criarDetalheCano(document.querySelector("#painel-detalhe"), {
    aoAbrir: (cano) => {
        selecionarLinha(cano.id);
        containerTabela?.classList.remove("w-full");
        containerTabela?.classList.add("w-7/10");
    },
    aoFechar: () => {
        desmarcarLinha();
        containerTabela?.classList.remove("w-7/10");
        containerTabela?.classList.add("w-full");
    },
    aoSalvar: async (canoId) => {
        await listarCanos();
        const cano = canos.find((item) => String(item.id) === String(canoId));
        if (cano) detalheCano.mostrar(cano);
    },
    aoExcluir: () => listarCanos(),
});

function normalizar(valor) {
    return String(valor ?? "")
        .trim()
        .normalize("NFD")
        .replace(/[̀-ͯ]/g, "")
        .toLocaleLowerCase("pt-BR");
}

function valorFiltro(cano, filtro) {
    const valor = filtro.getValue(cano);
    return filtro.key === "diametro" ? Number(valor) : normalizar(valor);
}

function popularFiltros() {
    filtros.forEach((filtro) => {
        const valorAtual = filtro.select.value;
        const valoresUnicos = new Map();

        canos.forEach((cano) => {
            const valor = filtro.getValue(cano);
            if (valor === null || valor === undefined || valor === "") return;

            const chave = normalizar(valor);
            if (!valoresUnicos.has(chave)) {
                valoresUnicos.set(chave, String(valor));
            }
        });

        const valores = [...valoresUnicos.values()];
        valores.sort((a, b) => {
            if (filtro.key === "diametro") return Number(a) - Number(b);
            return a.localeCompare(b, "pt-BR", {
                numeric: filtro.key === "id",
                sensitivity: "base",
            });
        });

        filtro.select.replaceChildren(new Option(filtro.placeholder, ""));
        valores.forEach((valor) => {
            filtro.select.add(new Option(
                filtro.key === "diametro" ? `${valor} mm` : valor,
                valor
            ));
        });

        const opcaoAtual = [...filtro.select.options].find(
            (opcao) => normalizar(opcao.value) === normalizar(valorAtual)
        );
        filtro.select.value = opcaoAtual?.value ?? "";
    });
}

function restaurarFiltrosDaUrl() {
    const parametros = new URLSearchParams(window.location.search);

    filtros.forEach((filtro) => {
        const valorUrl = parametros.get(filtro.key);
        if (valorUrl === null) return;

        const opcao = [...filtro.select.options].find((item) => {
            if (filtro.key === "diametro") {
                return Number(item.value) === Number(valorUrl);
            }
            return normalizar(item.value) === normalizar(valorUrl);
        });
        filtro.select.value = opcao?.value ?? "";
    });
}

function atualizarUrl() {
    const url = new URL(window.location.href);

    filtros.forEach((filtro) => {
        url.searchParams.delete(filtro.key);
        if (filtro.select.value) {
            url.searchParams.set(filtro.key, filtro.select.value);
        }
    });

    window.history.replaceState(null, "", url);
}

function renderizarChips() {
    chipsFiltros.replaceChildren();

    filtros.forEach((filtro) => {
        const valor = filtro.select.value;
        if (!valor) return;

        const textoValor = filtro.key === "diametro" ? `${valor} mm` : valor;
        const chip = document.createElement("span");
        chip.className = "inline-flex items-center gap-1 px-3 py-1 bg-sky-200 rounded-2xl";

        const texto = document.createElement("span");
        texto.textContent = `${filtro.label}: ${textoValor}`;
        chip.appendChild(texto);

        const remover = document.createElement("button");
        remover.type = "button";
        remover.className = "ml-1 text-sky-900 hover:text-sky-700";
        remover.textContent = "×";
        remover.setAttribute("aria-label", `Remover filtro ${filtro.label}: ${textoValor}`);
        remover.addEventListener("click", () => {
            filtro.select.value = "";
            aplicarFiltros();
        });
        chip.appendChild(remover);
        chipsFiltros.appendChild(chip);
    });

    chipsFiltros.classList.toggle("hidden", chipsFiltros.childElementCount === 0);
}

function canoCorresponde(cano) {
    return filtros.every((filtro) => {
        const selecionado = filtro.select.value;
        if (!selecionado) return true;

        if (filtro.key === "diametro") {
            return valorFiltro(cano, filtro) === Number(selecionado);
        }
        return valorFiltro(cano, filtro) === normalizar(selecionado);
    });
}

function atualizarResumo(quantidadeCorrespondente) {
    const total = canos.length;
    const substantivo = total === 1 ? "cano" : "canos";
    const resumo = `Mostrando ${quantidadeCorrespondente} de ${total} ${substantivo} com os filtros aplicados`;

    resumoFiltros.textContent =
        quantidadeCorrespondente === 0 && filtros.some((filtro) => filtro.select.value)
            ? `Nenhum cano encontrado com esses filtros. ${resumo}`
            : resumo;
}

function selecionarCanoAposRenderizacao(idAnterior, selecionarPrimeiro) {
    const linhas = [...tabela.querySelectorAll("tr[data-cano-id]")];
    const linhaAnterior = idAnterior == null
        ? null
        : linhas.find((linha) => linha.dataset.canoId === String(idAnterior));
    const linhaSelecionada =
        linhaAnterior ?? (idAnterior != null || selecionarPrimeiro ? linhas[0] : null);

    if (linhaSelecionada) {
        linhaSelecionada.click();
        return;
    }

    if (linhas.length > 0) return;

    detalheCano?.fechar();
}

function aplicarFiltros({ selecionarPrimeiro = true } = {}) {
    if (!tabela) return;

    const idAnterior = detalheCano?.canoAtual?.id;
    const correspondentes = canos.filter(canoCorresponde);
    const naoCorrespondentes = canos.filter((cano) => !canoCorresponde(cano));

    renderizarChips();
    atualizarUrl();
    atualizarResumo(correspondentes.length);
    renderizarCanos(correspondentes, naoCorrespondentes);
    selecionarCanoAposRenderizacao(idAnterior, selecionarPrimeiro);
}

filtrosForm?.addEventListener("submit", (event) => {
    event.preventDefault();
    aplicarFiltros();
});

filtros.forEach((filtro) => {
    filtro.select?.addEventListener("change", renderizarChips);
    filtro.select?.addEventListener("keydown", (event) => {
        if (event.key !== "Enter") return;
        event.preventDefault();
        filtrosForm.requestSubmit();
    });
});

limparFiltros?.addEventListener("click", (event) => {
    event.preventDefault();
    filtrosForm.reset();
    aplicarFiltros();
});

async function listarCanos() {
    if (!tabela) return;

    try {
        const response = await fetch(tabela.dataset.apiUrl);

        if (!response.ok) {
            throw new Error("Erro ao buscar os canos.");
        }

        const data = await response.json();
        canos = Array.isArray(data) ? data : data.results ?? [];
        popularFiltros();
        const primeiraCarga = !filtrosInicializados;
        if (!filtrosInicializados) {
            restaurarFiltrosDaUrl();
            filtrosInicializados = true;
        }
        aplicarFiltros({
            selecionarPrimeiro:
                !primeiraCarga || filtros.some((filtro) => filtro.select.value),
        });
    } catch (error) {
        console.error(error);
        mostrarFeedback("Não foi possível carregar os canos.", "erro");
    }
}

listarCanos();

function renderizarCanos(correspondentes, naoCorrespondentes) {
    tabela.replaceChildren();

    const linhas = [
        ...correspondentes.map((cano) => ({ cano, corresponde: true })),
        ...naoCorrespondentes.map((cano) => ({ cano, corresponde: false })),
    ];

    linhas.forEach(({ cano, corresponde }, indice) => {
        const linha = document.createElement("tr");

        linha.classList.add(
            "border",
            "border-gray-200",
            "cursor-pointer",
            "not-[.linha-selecionada]:hover:bg-sky-200"
        );

        if (!corresponde) {
            linha.classList.add("opacity-60");
            if (indice === correspondentes.length) {
                linha.classList.add("border-t-2", "border-t-gray-300");
            }
        }

        linha.dataset.canoId = cano.id;

        const colunas = [
            { valor: cano.codigo },
            { valor: cano.material_nome },
            { valor: `${cano.diametro_mm} mm` },
            {
                valor: cano.status_display,
                badge: { cores: CORES_STATUS_CANO, codigo: cano.status },
            },
            { valor: formatarData(cano.atualizado_em) },
        ];

        colunas.forEach((coluna) => linha.appendChild(criarCelula(coluna)));

        tabela.appendChild(linha);
    });

    if (linhas.length === 0) {
        const linhaVazia = document.createElement("tr");
        const celulaVazia = document.createElement("td");
        celulaVazia.className = "px-3 py-3 text-sm text-gray-500";
        celulaVazia.colSpan = 5;
        celulaVazia.textContent = "Nenhum cano cadastrado.";
        linhaVazia.appendChild(celulaVazia);
        tabela.appendChild(linhaVazia);
    }

    const selecionado = detalheCano?.canoAtual;
    if (selecionado) selecionarLinha(selecionado.id);
}

tabela?.addEventListener("click", (event) => {
    const linha = event.target.closest("tr");
    if (!linha?.dataset.canoId) return;

    const cano = canos.find((item) => String(item.id) === linha.dataset.canoId);
    detalheCano?.mostrar(cano);
});
