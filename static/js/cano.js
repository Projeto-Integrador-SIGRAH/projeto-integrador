import { mensagemDeErro, mostrarFeedback } from "./feedback.js";
import {
    aplicarCorBadge,
    CORES_STATUS_CANO,
    criarCelula,
    formatarData,
    preencherFormulario,
} from "./utils.js";

const modal = document.querySelector("#modal-cano");
const btnEditarCano = document.querySelector("#btn-editar-cano");
const modelForm = document.querySelector("#form-cano");
const buttonCloseModal = modal?.querySelector("#close-button-modal");
const modalTitle = document.querySelector("#titulo-modal");
const submitButton = document.querySelector("#submit-button");
const closeButtonDetalhe = document.querySelector("#close-button-detalhe-cano");
const btnExcluirCano = document.querySelector("#btn-excluir-cano");
const confirmacaoCanoModal = document.querySelector("#modal-confirm-action");
const confirmacaoCanoBotao = document.querySelector("#modal-confirm-action-button");
const confirmacaoCanoTitulo = document.querySelector("#modal-confirm-action-titulo");
const confirmacaoCanoMensagem = document.querySelector("#modal-confirm-action-mensagem");
const tabela = document.querySelector("#lista-canos");
const containerTabela = document.querySelector("#container-tabela");
const painelDetalhe = document.querySelector("#painel-detalhe");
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
        getValue: (cano) => cano.diametro,
    },
];
let canoParaExcluir = null;

const baseActionUrl = modelForm?.getAttribute("action") || "";

btnEditarCano?.addEventListener("click", () => {
    if (!window.canoSelecionado) return;

    modalTitle.textContent = "Editar Cano";
    submitButton.textContent = "Salvar";
    modelForm.reset();
    preencherFormulario(window.canoSelecionado, modelForm);
    modelForm.action = `${baseActionUrl}${window.canoSelecionado.id}/`;
    modelForm.dataset.method = "PATCH";
    modal.showModal();
});

buttonCloseModal?.addEventListener("click", () => {
    modal.close();
});

submitButton?.addEventListener("click", async (event) => {
    event.preventDefault();

    if (!modelForm.reportValidity()) return;

    const formData = new FormData(modelForm);
    const payload = Object.fromEntries(formData.entries());
    const canoId = window.canoSelecionado?.id;

    try {
        const response = await fetch(modelForm.action, {
            method: modelForm.dataset.method,
            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-CSRFToken": formData.get("csrfmiddlewaretoken"),
            },
            body: JSON.stringify(payload),
        });

        const data = await response.json().catch(() => null);

        if (!response.ok) {
            mostrarFeedback(mensagemDeErro(data, "Não foi possível salvar o cano.", modelForm), "erro");
            return;
        }

        modal.close();
        mostrarFeedback("Cano salvo com sucesso.");

        await listarCanos();

        if (canoId != null) {
            tabela?.querySelector(`tr[data-cano-id="${canoId}"]`)?.click();
        }
    } catch (error) {
        console.error("Erro na requisição:", error);
        mostrarFeedback("Erro de comunicação com o servidor. Tente novamente.", "erro");
    }
});

let canos = [];
let filtrosInicializados = false;
window.canoSelecionado = null;

function normalizar(valor) {
    return String(valor ?? "")
        .trim()
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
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

    window.canoSelecionado = null;
    painelDetalhe?.classList.remove("flex");
    painelDetalhe?.classList.add("hidden");
    containerTabela?.classList.remove("w-7/10");
    containerTabela?.classList.add("w-full");
}

function aplicarFiltros({ selecionarPrimeiro = true } = {}) {
    if (!tabela) return;

    const idAnterior = window.canoSelecionado?.id;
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

if (new URLSearchParams(window.location.search).get("focus") === "busca") {
    document.querySelector("#filtro-id")?.focus();
}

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
            { valor: `${cano.diametro} mm` },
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
}

tabela?.addEventListener("click", (event) => {
    const linha = event.target.closest("tr");
    if (!linha?.dataset.canoId) return;

    const linhaAnterior = tabela.querySelector(".linha-selecionada");
    if (linhaAnterior) {
        linhaAnterior.classList.remove("bg-sky-500", "linha-selecionada");
    }

    linha.classList.add("bg-sky-500", "linha-selecionada");

    const canoId = linha.dataset.canoId;

    window.canoSelecionado = canos.find(
        (cano) => String(cano.id) === canoId
    );

    if (!window.canoSelecionado) return;

    btnExcluirCano?.classList.toggle(
        "hidden",
        window.canoSelecionado.status === "INATIVO"
    );

    painelDetalhe.querySelectorAll("[data-campo]").forEach((elemento) => {
        const campo = elemento.dataset.campo;
        let valor = window.canoSelecionado[campo];

        if (campo === "status") {
            aplicarCorBadge(elemento, CORES_STATUS_CANO, window.canoSelecionado.status);
            valor = window.canoSelecionado.status_display;
        }

        if (campo === "tipo") {
            valor = window.canoSelecionado.tipo_display;
        }

        if (campo === "material") {
            valor = window.canoSelecionado.material_nome;
        }
        if (campo === "equipe_responsavel") {
            valor = window.canoSelecionado.equipe_responsavel_nome;
        }
        if (campo === "observacoes") {
            valor = window.canoSelecionado.observacoes || "Nenhuma observação registrada";
        }

        if (["data_instalacao", "criado_em", "atualizado_em"].includes(campo) && valor) {
            valor = formatarData(valor);
        }

        elemento.textContent = valor ?? "-";
    });

    containerTabela.classList.remove("w-full");
    containerTabela.classList.add("w-7/10");

    painelDetalhe.classList.remove("hidden");
    painelDetalhe.classList.add("flex");
});

closeButtonDetalhe?.addEventListener("click", () => {
    painelDetalhe?.classList.remove("flex");
    painelDetalhe?.classList.add("hidden");

    containerTabela?.classList.remove("w-7/10");
    containerTabela?.classList.add("w-full");

    const linhaSelecionada = tabela?.querySelector(".linha-selecionada");
    linhaSelecionada?.classList.remove("bg-sky-500", "linha-selecionada");

    window.canoSelecionado = null;
});

btnExcluirCano?.addEventListener("click", async () => {
    if (!window.canoSelecionado || window.canoSelecionado.status === "INATIVO") return;

    const tabelaCanos = document.querySelector("#lista-canos");
    if (tabelaCanos?.dataset.canDelete !== "true") return;

    btnExcluirCano.disabled = true;

    try {
        const response = await fetch(tabelaCanos.dataset.alertasApiUrl, {
            headers: { Accept: "application/json" },
        });

        if (!response.ok) {
            throw new Error("Não foi possível verificar os alertas associados ao cano.");
        }

        const payload = await response.json();
        const alertas = payload.results ?? payload;
        const cano = window.canoSelecionado;
        const temAlertas = alertas.some(
            (alerta) => String(alerta.cano_detalhes?.id) === String(cano.id)
        );

        canoParaExcluir = cano;
        confirmacaoCanoTitulo.textContent = temAlertas ? "Inativar Cano" : "Excluir Cano";
        confirmacaoCanoMensagem.textContent = temAlertas
            ? "Tem certeza que deseja inativar esse Cano?"
            : "Tem certeza que deseja excluir esse Cano?";
        confirmacaoCanoBotao.textContent = temAlertas ? "Inativar" : "Excluir";
        confirmacaoCanoModal?.showModal();
    } catch (error) {
        mostrarFeedback(error.message, "erro");
    } finally {
        btnExcluirCano.disabled = false;
    }
});

confirmacaoCanoBotao?.addEventListener("click", async () => {
    if (!canoParaExcluir) return;

    confirmacaoCanoBotao.disabled = true;

    try {
        const response = await fetch(
            `${tabela.dataset.apiUrl}${canoParaExcluir.id}/`,
            {
                method: "DELETE",
                headers: {
                    Accept: "application/json",
                    "X-CSRFToken": modelForm.querySelector('[name="csrfmiddlewaretoken"]').value,
                },
            }
        );

        if (!response.ok) {
            const data = await response.json().catch(() => null);
            throw new Error(mensagemDeErro(data, "Não foi possível excluir o cano."));
        }

        mostrarFeedback(
            response.status === 204
                ? "Cano excluído com sucesso."
                : "Cano inativado. Os alertas em aberto foram cancelados."
        );

        confirmacaoCanoModal.close();
        painelDetalhe.classList.remove("flex");
        painelDetalhe.classList.add("hidden");
        containerTabela.classList.remove("w-7/10");
        containerTabela.classList.add("w-full");
        window.canoSelecionado = null;
        canoParaExcluir = null;
        await listarCanos();
    } catch (error) {
        mostrarFeedback(error.message, "erro");
    } finally {
        confirmacaoCanoBotao.disabled = false;
    }
});
