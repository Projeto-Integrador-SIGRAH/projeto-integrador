import { mensagemDeErro, mostrarFeedback } from "./feedback.js";
import {
    aplicarCorBadge,
    CORES_GRAVIDADE,
    CORES_STATUS_ALERTA,
    criarCelula,
    definirTomConfirmacao,
    definirTomConfirmacao,
    formatarData,
    preencherFormulario,
} from "./utils.js";
import { criarFiltros } from "./filtros.js";

const tabelaAlertas = document.querySelector("#lista-alertas");
const containerAlertas = document.querySelector("#container-tabela");
const painelAlertas = document.querySelector("#painel-detalhe");

const modalAlerta = document.querySelector("#modal-alerta");
const modalAlertaTitle = modalAlerta?.querySelector("#titulo-modal-alerta");
const formAlerta = document.querySelector("#form-alerta");
const baseAlertaActionUrl = formAlerta?.getAttribute("action") || "";
const btnCloseAlerta = modalAlerta?.querySelector("#close-button-modal");
const btnFCloseAlertaDetalhe = painelAlertas?.querySelector("#close-button-detalhe-alerta");
const btnAlertar = document.querySelector("#btnAlertar");
const btnEditarAlerta = document.querySelector("#btn-editar-alerta");
const submitButtonAlerta = modalAlerta?.querySelector("#submit-button-alerta");
const btnAtenderResolverAlerta = document.querySelector("#btn-atender-resolver-alerta");
const formAtenderResolverAlerta = document.querySelector("#form-atender-resolver-alerta");
const labelAtenderResolverAlerta = btnAtenderResolverAlerta?.querySelector("#label-atender-resolver-alerta");
const btnExcluirAlerta = painelAlertas?.querySelector("#btn-excluir-alerta");
const confirmActionModal = document.querySelector("#modal-confirm-action");
const confirmActionModalButton = document.querySelector("#modal-confirm-action-button");
const confirmActionModalTitle = document.querySelector("#modal-confirm-action-titulo");
const confirmActionModalMessage = document.querySelector("#modal-confirm-action-mensagem");

const podeEditarAlertas =
    tabelaAlertas?.dataset.canEdit === "true";

let alertas = [];
let alertaSelecionado = null;
let modoEdit = false;

const formFiltrosAlertas = document.querySelector("#filtros-alertas");
const filtrosAlertas = formFiltrosAlertas && criarFiltros({
    form: formFiltrosAlertas,
    chips: document.querySelector("#chips-filtros-alertas"),
    resumo: document.querySelector("#resumo-filtros-alertas"),
    limpar: document.querySelector("#limpar-filtros-alertas"),
    nomeItem: { singular: "alerta", plural: "alertas" },
    filtros: [
        {
            chave: "codigo",
            rotulo: "Código",
            campo: document.querySelector("#filtro-alerta-codigo"),
            valor: (alerta) => alerta.cano_detalhes?.codigo,
        },
        {
            chave: "status",
            rotulo: "Status",
            campo: document.querySelector("#filtro-alerta-status"),
            valor: (alerta) => alerta.status,
            texto: (alerta) => alerta.status_display,
        },
        {
            chave: "gravidade",
            rotulo: "Gravidade",
            campo: document.querySelector("#filtro-alerta-gravidade"),
            valor: (alerta) => alerta.gravidade,
            texto: (alerta) => alerta.gravidade_display,
        },
        {
            chave: "tipo",
            rotulo: "Tipo",
            campo: document.querySelector("#filtro-alerta-tipo"),
            valor: (alerta) => alerta.tipo,
            texto: (alerta) => alerta.tipo_display,
        },
    ],
    aoFiltrar: (filtrados, { filtrando }) => {
        renderizarAlertas(filtrados, filtrando);

        if (!alertaSelecionado) return;

        const continuaVisivel = filtrados.some((alerta) => alerta.id === alertaSelecionado.id);
        if (continuaVisivel) {
            tabelaAlertas
                ?.querySelector(`[data-alerta-id="${alertaSelecionado.id}"]`)
                ?.classList.add("bg-yellow-400", "linha-selecionada");
        } else {
            fecharDetalheAlerta();
        }
    },
});

btnAlertar?.addEventListener("click", (event) => {
    event.preventDefault();

    if (!modalAlerta || !formAlerta) return;

    if (!window.canoSelecionado) {
        console.error("O cano selecionado não está disponível em window.");
        return;
    }
    modoEdit = false;

    formAlerta.reset();
    formAlerta.action = baseAlertaActionUrl;
    modalAlertaTitle.textContent = "Criar Alerta";
    submitButtonAlerta.textContent = "Alertar";
    modalAlerta.showModal();
});

btnEditarAlerta?.addEventListener("click", (event) => {
    event.preventDefault();

    if (!alertaSelecionado) return;

    modoEdit = true;

    modalAlertaTitle.textContent = "Editar Alerta";
    submitButtonAlerta.textContent = "Salvar";

    formAlerta.reset();
    preencherFormulario(alertaSelecionado, formAlerta);

    formAlerta.action = `${baseAlertaActionUrl}${alertaSelecionado.id}/`;

    modalAlerta.showModal();
});


btnCloseAlerta?.addEventListener("click", (event) => {
    event.preventDefault();

    modalAlerta.close();
});

async function listarAlertas() {
    if (!tabelaAlertas) return;

    try {
        const response = await fetch(tabelaAlertas.dataset.apiUrl);

        if (!response.ok) {
            throw new Error("Erro ao buscar os alertas.");
        }

        const data = await response.json();
        alertas = Array.isArray(data) ? data : data.results ?? [];

        if (filtrosAlertas) {
            filtrosAlertas.definirItens(alertas);
        } else {
            renderizarAlertas(alertas);
        }
    } catch (error) {
        console.error(error);
        mostrarFeedback("Não foi possível carregar os alertas.", "erro");
    }
}

listarAlertas();


function renderizarAlertas(alertas, filtrando = false) {
    if (!tabelaAlertas) return;

    tabelaAlertas.innerHTML = "";

    if (alertas.length === 0) {
        const linhaVazia = document.createElement("tr");
        const celulaVazia = document.createElement("td");
        celulaVazia.className = "px-3 py-3 text-sm text-gray-500";
        celulaVazia.colSpan = 5;
        celulaVazia.textContent = filtrando
            ? "Nenhum alerta encontrado com esses filtros."
            : "Nenhum alerta cadastrado.";
        linhaVazia.appendChild(celulaVazia);
        tabelaAlertas.appendChild(linhaVazia);
        return;
    }

    alertas.forEach((alerta) => {
        const linha = document.createElement("tr");

        linha.classList.add(
            "border",
            "border-gray-200",
            "cursor-pointer",
            "not-[.linha-selecionada]:hover:bg-yellow-200"
        );

        linha.dataset.alertaId = alerta.id;

        const colunas = [
            { valor: alerta.cano_detalhes?.codigo },
            {
                valor: alerta.status_display,
                badge: { cores: CORES_STATUS_ALERTA, codigo: alerta.status },
            },
            {
                valor: alerta.gravidade_display,
                badge: { cores: CORES_GRAVIDADE, codigo: alerta.gravidade },
            },
            { valor: alerta.tipo_display },
            { valor: alerta.reportado_em ? formatarData(alerta.reportado_em) : "-" },
        ];

        colunas.forEach((coluna) => linha.appendChild(criarCelula(coluna)));

        tabelaAlertas.appendChild(linha);
    });
}

tabelaAlertas?.addEventListener("click", (event) => {
    const linha = event.target.closest("tr");

    if (!linha || !linha.dataset.alertaId) return;

    const linhaAnterior = tabelaAlertas.querySelector(".linha-selecionada");

    if (linhaAnterior) {
        linhaAnterior.classList.remove(
            "bg-yellow-400",
            "linha-selecionada"
        );
    }

    linha.classList.add("bg-yellow-400", "linha-selecionada");

    const alertaId = linha.dataset.alertaId;

    alertaSelecionado = alertas.find(
        (alerta) => String(alerta.id) === alertaId
    );

    if (!alertaSelecionado) return;


    const podeExcluir = alertaPodeSerExcluido(alertaSelecionado);
    const podeEditar = podeEditarAlertas && podeExcluir;

    btnEditarAlerta?.classList.toggle("hidden", !podeEditar);
    btnEditarAlerta?.classList.toggle("flex", podeEditar);
    btnExcluirAlerta?.classList.toggle("hidden", !podeExcluir);

    atualizarBotaoAtenderResolver(alertaSelecionado);

    painelAlertas.querySelectorAll("[data-campo]").forEach((elemento) => {
        const campo = elemento.dataset.campo;
        let valor = alertaSelecionado[campo];

        if (campo === "reportado_em" && valor) {
            valor = new Date(valor).toLocaleString("pt-BR");
        }

        if (campo === "gravidade" && valor) {
            aplicarCorBadge(elemento, CORES_GRAVIDADE, valor);
            valor = alertaSelecionado.gravidade_display;
        }

        if (campo === "status" && valor) {
            aplicarCorBadge(elemento, CORES_STATUS_ALERTA, valor);
            valor = alertaSelecionado.status_display;
        }
        if (campo === "tipo" && valor) {
            valor = alertaSelecionado.tipo_display;
        }
        elemento.textContent = valor ?? "-";
    });

    const cardCodigo = painelAlertas.querySelector("#card-codigo");
    const cardStatus = painelAlertas.querySelector("#card-status-detalhe");

    if (cardCodigo) {
        cardCodigo.textContent = alertaSelecionado.cano_detalhes?.codigo ?? "-";
    }

    if (cardStatus) {
        cardStatus.textContent = alertaSelecionado.status_display ?? "-";
        aplicarCorBadge(cardStatus, CORES_STATUS_ALERTA, alertaSelecionado.status);
    }



    containerAlertas.classList.remove("w-full");
    containerAlertas.classList.add("w-7/10");

    painelAlertas.classList.remove("hidden");
    painelAlertas.classList.add("flex");
});

btnFCloseAlertaDetalhe?.addEventListener("click", fecharDetalheAlerta);

function fecharDetalheAlerta() {
    painelAlertas.classList.remove("flex");
    painelAlertas.classList.add("hidden");

    containerAlertas.classList.remove("w-7/10");
    containerAlertas.classList.add("w-full");

    const linhaSelecionada = tabelaAlertas.querySelector(".linha-selecionada");

    linhaSelecionada?.classList.remove(
        "bg-yellow-400",
        "linha-selecionada"
    );

    alertaSelecionado = null;
    btnExcluirAlerta?.classList.add("hidden");
}

const ACOES_CONFIRMACAO = {
    excluir: {
        titulo: "Excluir Alerta",
        mensagem: "Tem certeza que deseja excluir esse Alerta?",
        botao: "Excluir",
    },
    atender: {
        titulo: "Atender Alerta",
        mensagem: "Tem certeza que deseja atender esse Alerta? O status passará para Em resolução.",
        botao: "Atender",
    },
    resolver: {
        titulo: "Finalizar Alerta",
        mensagem: "Tem certeza que deseja finalizar esse Alerta? O status passará para Resolvido.",
        botao: "Finalizar",
    },
};

let acaoConfirmacao = null;

function abrirConfirmacao(acao) {
    const textos = ACOES_CONFIRMACAO[acao];
    if (!textos || !confirmActionModal) return;

    acaoConfirmacao = acao;
    confirmActionModalTitle.textContent = textos.titulo;
    confirmActionModalMessage.textContent = textos.mensagem;
    confirmActionModalButton.textContent = textos.botao;
    definirTomConfirmacao(confirmActionModal, acao === "excluir");
    confirmActionModal.showModal();
}

confirmActionModal?.addEventListener("close", () => {
    acaoConfirmacao = null;
});

btnExcluirAlerta?.addEventListener("click", () => {
    if (!alertaPodeSerExcluido(alertaSelecionado)) return;

    abrirConfirmacao("excluir");
    abrirConfirmacao("excluir");
});

confirmActionModalButton?.addEventListener("click", async () => {
    const acao = acaoConfirmacao;

    if (!acao || !alertaSelecionado) return;
    const acao = acaoConfirmacao;

    if (!acao || !alertaSelecionado) return;

    confirmActionModalButton.disabled = true;

    try {
        if (acao === "excluir") {
            await excluirAlertaSelecionado();
        } else {
            await alterarStatusAlertaSelecionado(acao);
        }
    } finally {
        confirmActionModalButton.disabled = false;
    }
});

async function excluirAlertaSelecionado() {
    if (!alertaPodeSerExcluido(alertaSelecionado)) return;

    try {
        if (acao === "excluir") {
            await excluirAlertaSelecionado();
        } else {
            await alterarStatusAlertaSelecionado(acao);
        }
    } finally {
        confirmActionModalButton.disabled = false;
    }
});

async function excluirAlertaSelecionado() {
    if (!alertaPodeSerExcluido(alertaSelecionado)) return;

    try {
        const response = await fetch(
            `${tabelaAlertas.dataset.apiUrl}${alertaSelecionado.id}/`,
            {
                method: "DELETE",
                headers: {
                    Accept: "application/json",
                    "X-CSRFToken": formAlerta.querySelector('[name="csrfmiddlewaretoken"]').value,
                },
            }
        );

        if (!response.ok) {
            const data = await response.json().catch(() => null);
            throw new Error(mensagemDeErro(data, "Não foi possível excluir o alerta."));
        }

        mostrarFeedback("Alerta excluído com sucesso.");
        confirmActionModal.close();
        alertaSelecionado = null;
        btnExcluirAlerta.classList.add("hidden");
        painelAlertas.classList.remove("flex");
        painelAlertas.classList.add("hidden");
        containerAlertas.classList.remove("w-7/10");
        containerAlertas.classList.add("w-full");
        await listarAlertas();
    } catch (error) {
        mostrarFeedback(error.message, "erro");
    }
}

async function alterarStatusAlertaSelecionado(acao) {
    if (!formAtenderResolverAlerta) return;

    const alertaId = alertaSelecionado.id;
    const mensagens = {
        atender: { sucesso: "Alerta atendido com sucesso.", erro: "Não foi possível atender o alerta." },
        resolver: { sucesso: "Alerta finalizado com sucesso.", erro: "Não foi possível finalizar o alerta." },
    }[acao];

    try {
        const response = await fetch(
            `${formAtenderResolverAlerta.action}${alertaId}/${acao}/`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-CSRFToken": formAtenderResolverAlerta.querySelector('[name="csrfmiddlewaretoken"]').value,
                },
            }
        );
        const data = await response.json().catch(() => null);

        confirmActionModal.close();

        if (!response.ok) {
            mostrarFeedback(mensagemDeErro(data, mensagens.erro), "erro");
            return;
        }

        mostrarFeedback(mensagens.sucesso);

        await listarAlertas();

        tabelaAlertas
            ?.querySelector(`[data-alerta-id="${alertaId}"]`)
            ?.click();
    } catch (error) {
        console.error("Erro na requisição:", error);
        confirmActionModal.close();
        mostrarFeedback("Erro de comunicação com o servidor. Tente novamente.", "erro");
    }
}
    }
}

async function alterarStatusAlertaSelecionado(acao) {
    if (!formAtenderResolverAlerta) return;

    const alertaId = alertaSelecionado.id;
    const mensagens = {
        atender: { sucesso: "Alerta atendido com sucesso.", erro: "Não foi possível atender o alerta." },
        resolver: { sucesso: "Alerta finalizado com sucesso.", erro: "Não foi possível finalizar o alerta." },
    }[acao];

    try {
        const response = await fetch(
            `${formAtenderResolverAlerta.action}${alertaId}/${acao}/`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-CSRFToken": formAtenderResolverAlerta.querySelector('[name="csrfmiddlewaretoken"]').value,
                },
            }
        );
        const data = await response.json().catch(() => null);

        confirmActionModal.close();

        if (!response.ok) {
            mostrarFeedback(mensagemDeErro(data, mensagens.erro), "erro");
            return;
        }

        mostrarFeedback(mensagens.sucesso);

        await listarAlertas();

        tabelaAlertas
            ?.querySelector(`[data-alerta-id="${alertaId}"]`)
            ?.click();
    } catch (error) {
        console.error("Erro na requisição:", error);
        confirmActionModal.close();
        mostrarFeedback("Erro de comunicação com o servidor. Tente novamente.", "erro");
    }
}

function alertaPertenceAoUsuario(alerta) {
    const idAutor =
        alerta?.user?.id ?? alerta?.user?.pk ?? alerta?.user_id ?? alerta?.user;
    const idUsuarioAtual = tabelaAlertas?.dataset.userId;

    return idAutor != null && idUsuarioAtual != null &&
        String(idAutor).trim() === String(idUsuarioAtual).trim();
}

function alertaPodeSerExcluido(alerta) {
    return alertaPertenceAoUsuario(alerta) &&
        String(alerta?.status ?? "").trim().toUpperCase() === "ENVIADO";
}

formAlerta?.addEventListener("submit", async (event) => {
    event.preventDefault();

    if (!formAlerta.reportValidity()) return;

    const formData = new FormData(formAlerta);
    const payload = Object.fromEntries(formData.entries());

    delete payload.csrfmiddlewaretoken;

    if (!modoEdit) {
        if (!window.canoSelecionado) return;

        payload.cano = window.canoSelecionado.id;
    }

    try {
        const response = await fetch(formAlerta.action, {
            method: modoEdit ? "PATCH" : "POST",
            headers: {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "X-CSRFToken": formData.get("csrfmiddlewaretoken"),
            },
            body: JSON.stringify(payload),
        });

        const data = await response.json().catch(() => null);

        if (!response.ok) {
            mostrarFeedback(mensagemDeErro(data, "Não foi possível salvar o alerta.", formAlerta), "erro");
            return;
        }
        const alertaIdAtualizado = modoEdit ? alertaSelecionado?.id : null;

        mostrarFeedback(modoEdit ? "Alerta atualizado com sucesso." : "Alerta criado com sucesso.");
        document.dispatchEvent(new CustomEvent("alerta-salvo", { detail: data }));
        document.dispatchEvent(new CustomEvent("alerta-salvo", { detail: data }));
        modalAlerta.close();
        formAlerta.reset();

        modoEdit = false;

        await listarAlertas();

        if (alertaIdAtualizado) {
            tabelaAlertas
                ?.querySelector(`[data-alerta-id="${alertaIdAtualizado}"]`)
                ?.click();
        }
    } catch (error) {
        console.error("Erro na requisição:", error);
        mostrarFeedback("Erro de comunicação com o servidor. Tente novamente.", "erro");
    }
});

formAtenderResolverAlerta?.addEventListener("submit", (event) => {
formAtenderResolverAlerta?.addEventListener("submit", (event) => {
    event.preventDefault();

    if (!alertaSelecionado) return;

    abrirConfirmacao(alertaSelecionado.status === "EM_RESOLUCAO" ? "resolver" : "atender");
    abrirConfirmacao(alertaSelecionado.status === "EM_RESOLUCAO" ? "resolver" : "atender");
});

function atualizarBotaoAtenderResolver(alerta) {
    if (!btnAtenderResolverAlerta) return;

    const status = alerta?.status;
    const estaResolvido = !alerta || status === "RESOLVIDO" || status === "CANCELADO";

    btnAtenderResolverAlerta.classList.toggle("hidden", estaResolvido);
    btnAtenderResolverAlerta.classList.toggle("flex", !estaResolvido);

    if (labelAtenderResolverAlerta) {
        labelAtenderResolverAlerta.textContent =
            status === "EM_RESOLUCAO" ? "Finalizar" : "Atender";
    }
}
