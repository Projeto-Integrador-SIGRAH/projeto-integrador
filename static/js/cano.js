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
window.canoSelecionado = null;

async function listarCanos() {
    const tabela = document.querySelector("#lista-canos");
    if (!tabela) return;

    try {
        const response = await fetch(tabela.dataset.apiUrl);

        if (!response.ok) {
            throw new Error("Erro ao buscar os canos.");
        }

        const data = await response.json();
        canos = Array.isArray(data) ? data : data.results;

        renderizarCanos(canos);
    } catch (error) {
        console.error(error);
        mostrarFeedback("Não foi possível carregar os canos.", "erro");
    }
}

listarCanos();

function renderizarCanos(canos) {
    const tabela = document.querySelector("#lista-canos");

    tabela.innerHTML = "";

    canos.forEach((cano) => {
        const linha = document.createElement("tr");

        linha.classList.add(
            "border",
            "border-gray-200",
            "cursor-pointer",
            "not-[.linha-selecionada]:hover:bg-sky-200"
        );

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
}

const tabela = document.querySelector("#lista-canos");
const containerTabela = document.querySelector("#container-tabela");
const painelDetalhe = document.querySelector("#painel-detalhe");

tabela?.addEventListener("click", (event) => {
    const linha = event.target.closest("tr");
    if (!linha) return;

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
