import { mensagemDeErro, mostrarFeedback } from "./feedback.js";
import {
    aplicarCorBadge,
    CORES_STATUS_CANO,
    definirTomConfirmacao,
    formatarData,
    preencherFormulario,
} from "./utils.js";

const CAMPOS_DATA = ["data_instalacao", "criado_em", "atualizado_em"];

function valorDoCampo(cano, campo) {
    switch (campo) {
        case "status":
            return cano.status_display;
        case "tipo":
            return cano.tipo_display;
        case "material":
            return cano.material_nome;
        case "equipe_responsavel":
            return cano.equipe_responsavel_nome;
        case "observacoes":
            return cano.observacoes || "Nenhuma observação registrada";
        default: {
            const valor = cano[campo];
            return CAMPOS_DATA.includes(campo) && valor ? formatarData(valor) : valor;
        }
    }
}

export function criarDetalheCano(container, callbacks = {}) {
    if (!container) return null;

    const { aoAbrir, aoFechar, aoSalvar, aoExcluir } = callbacks;
    const ehDialog = container instanceof HTMLDialogElement;

    const btnFechar = container.querySelector("#close-button-detalhe-cano");
    const btnEditar = container.querySelector("#btn-editar-cano");
    const btnExcluir = container.querySelector("#btn-excluir-cano");
    const btnAlertar = container.querySelector("#btnAlertar");

    const modalForm = document.querySelector("#modal-cano");
    const form = modalForm?.querySelector("#form-cano");
    const tituloForm = modalForm?.querySelector("#titulo-modal");
    const botaoForm = modalForm?.querySelector("#submit-button");
    const btnFecharForm = modalForm?.querySelector("#close-button-modal");

    const confirmacaoModal = document.querySelector("#modal-confirm-action");
    const confirmacaoBotao = document.querySelector("#modal-confirm-action-button");
    const confirmacaoTitulo = document.querySelector("#modal-confirm-action-titulo");
    const confirmacaoMensagem = document.querySelector("#modal-confirm-action-mensagem");

    const apiUrl = container.dataset.apiUrl ?? form?.getAttribute("action") ?? "";
    const alertasApiUrl = container.dataset.alertasApiUrl ?? "";

    const formOriginal = {
        action: form?.getAttribute("action") ?? "",
        titulo: tituloForm?.textContent,
        botao: botaoForm?.textContent,
    };

    let canoAtual = null;
    let canoParaExcluir = null;

    const csrfToken = () =>
        form?.querySelector('[name="csrfmiddlewaretoken"]')?.value ?? "";

    function preencher(cano) {
        const inativo = cano.status === "INATIVO";
        btnExcluir?.classList.toggle("hidden", inativo);
        btnAlertar?.classList.toggle("hidden", inativo);
        btnAlertar?.classList.toggle("flex", !inativo);

        container.querySelectorAll("[data-campo]").forEach((elemento) => {
            const campo = elemento.dataset.campo;

            if (campo === "status") {
                aplicarCorBadge(elemento, CORES_STATUS_CANO, cano.status);
            }

            elemento.textContent = valorDoCampo(cano, campo) ?? "-";
        });
    }

    function mostrar(cano) {
        if (!cano) return;

        canoAtual = cano;
        window.canoSelecionado = cano;
        preencher(cano);

        if (ehDialog) {
            if (!container.open) container.showModal();
        } else {
            container.classList.remove("hidden");
            container.classList.add("flex");
        }

        aoAbrir?.(cano);
    }

    function limpar() {
        if (!canoAtual) return;

        canoAtual = null;
        window.canoSelecionado = null;
        aoFechar?.();
    }

    function fechar() {
        if (ehDialog) {
            if (container.open) container.close();
            limpar();
            return;
        }

        container.classList.remove("flex");
        container.classList.add("hidden");
        limpar();
    }

    btnFechar?.addEventListener("click", fechar);

    if (ehDialog) {
        container.addEventListener("close", () => {
            if (!container.open) limpar();
        });
        container.addEventListener("click", (event) => {
            if (event.target === container) fechar();
        });
    }

    function travarStatus(travar) {
        const campoStatus = form?.elements.namedItem("status");
        if (!campoStatus) return;

        campoStatus.disabled = travar;
        campoStatus.title = travar
            ? "O status não pode ser alterado enquanto houver um alerta em resolução."
            : "";
    }

    function restaurarFormulario() {
        if (!form || form.dataset.method !== "PATCH") return;

        travarStatus(false);
        form.reset();
        form.action = formOriginal.action;
        delete form.dataset.method;
        if (tituloForm) tituloForm.textContent = formOriginal.titulo;
        if (botaoForm) botaoForm.textContent = formOriginal.botao;
    }

    btnEditar?.addEventListener("click", () => {
        if (!canoAtual || !form) return;

        form.reset();
        preencherFormulario(canoAtual, form);
        travarStatus(Boolean(canoAtual.possui_alerta_em_resolucao));
        form.action = `${formOriginal.action}${canoAtual.id}/`;
        form.dataset.method = "PATCH";
        tituloForm.textContent = "Editar Cano";
        botaoForm.textContent = "Salvar";
        modalForm.showModal();
    });

    btnFecharForm?.addEventListener("click", () => modalForm.close());
    modalForm?.addEventListener("close", restaurarFormulario);

    form?.addEventListener("submit", async (event) => {
        if (form.dataset.method !== "PATCH") return;

        event.preventDefault();

        if (!form.reportValidity()) return;

        const formData = new FormData(form);
        const payload = Object.fromEntries(formData.entries());
        const canoId = canoAtual?.id;

        try {
            const response = await fetch(form.action, {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-CSRFToken": formData.get("csrfmiddlewaretoken"),
                },
                body: JSON.stringify(payload),
            });

            const data = await response.json().catch(() => null);

            if (!response.ok) {
                mostrarFeedback(mensagemDeErro(data, "Não foi possível salvar o cano.", form), "erro");
                return;
            }

            modalForm.close();
            mostrarFeedback("Cano salvo com sucesso.");

            if (data && canoAtual && String(canoAtual.id) === String(canoId)) {
                mostrar({ ...canoAtual, ...data });
            }

            await aoSalvar?.(canoId, data);
        } catch (error) {
            console.error("Erro na requisição:", error);
            mostrarFeedback("Erro de comunicação com o servidor. Tente novamente.", "erro");
        }
    });

    btnExcluir?.addEventListener("click", async () => {
        if (!canoAtual || canoAtual.status === "INATIVO" || !confirmacaoModal) return;

        btnExcluir.disabled = true;

        try {
            const response = await fetch(alertasApiUrl, {
                headers: { Accept: "application/json" },
            });

            if (!response.ok) {
                throw new Error("Não foi possível verificar os alertas associados ao cano.");
            }

            const payload = await response.json();
            const alertas = payload.results ?? payload;
            const cano = canoAtual;
            const temAlertas = alertas.some(
                (alerta) => String(alerta.cano_detalhes?.id) === String(cano.id)
            );

            canoParaExcluir = cano;
            confirmacaoTitulo.textContent = temAlertas ? "Inativar Cano" : "Excluir Cano";
            confirmacaoMensagem.textContent = temAlertas
                ? "Tem certeza que deseja inativar esse Cano?"
                : "Tem certeza que deseja excluir esse Cano?";
            confirmacaoBotao.textContent = temAlertas ? "Inativar" : "Excluir";
            definirTomConfirmacao(confirmacaoModal, true);
            confirmacaoModal.showModal();
        } catch (error) {
            mostrarFeedback(error.message, "erro");
        } finally {
            btnExcluir.disabled = false;
        }
    });

    confirmacaoBotao?.addEventListener("click", async () => {
        const cano = canoParaExcluir;
        if (!cano) return;

        confirmacaoBotao.disabled = true;

        try {
            const response = await fetch(`${apiUrl}${cano.id}/`, {
                method: "DELETE",
                headers: {
                    Accept: "application/json",
                    "X-CSRFToken": csrfToken(),
                },
            });

            if (!response.ok) {
                const data = await response.json().catch(() => null);
                throw new Error(mensagemDeErro(data, "Não foi possível excluir o cano."));
            }

            mostrarFeedback(
                response.status === 204
                    ? "Cano excluído com sucesso."
                    : "Cano inativado. Os alertas em aberto foram cancelados."
            );

            canoParaExcluir = null;
            confirmacaoModal.close();
            fechar();
            await aoExcluir?.(cano.id);
        } catch (error) {
            mostrarFeedback(error.message, "erro");
        } finally {
            confirmacaoBotao.disabled = false;
        }
    });

    confirmacaoModal?.addEventListener("close", () => {
        canoParaExcluir = null;
    });

    return {
        mostrar,
        fechar,
        get canoAtual() {
            return canoAtual;
        },
    };
}
