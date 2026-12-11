const tabelaAlertas = document.querySelector("#lista-alertas");
const containerAlertas = document.querySelector("#container-tabela");
const painelAlertas = document.querySelector("#painel-detalhe");

const modalAlerta = document.querySelector("#modal-alerta");
const modalAlertaTitle = modalAlerta?.querySelector("#titulo-modal-alerta");
const formAlerta = document.querySelector("#form-alerta");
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

btnAlertar?.addEventListener("click", (event) => {
    event.preventDefault();

    if (!modalAlerta || !formAlerta) return;

    if (!window.canoSelecionado) {
        console.error("O cano selecionado não está disponível em window.");
        return;
    }
    modoEdit = false;

    formAlerta.reset();
    modalAlertaTitle.textContent = "Criar Alerta";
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

    formAlerta.action = tabelaAlertas.dataset.apiUrl;
    formAlerta.action += `${alertaSelecionado.id}/`;

    modalAlerta.showModal();
});


btnCloseAlerta?.addEventListener("click", (event) => {
    event.preventDefault();

    modalAlerta.close();
});


function formatarData(data) {
    return new Date(data).toLocaleDateString("pt-BR");
}

async function listarAlertas() {
    if (!tabelaAlertas) return;

    try {
        const response = await fetch(tabelaAlertas.dataset.apiUrl);

        if (!response.ok) {
            throw new Error("Erro ao buscar os alertas.");
        }

        alertas = await response.json();

        renderizarAlertas(alertas);
    } catch (error) {
        console.error(error);
    }
}

listarAlertas();


function renderizarAlertas(alertas) {
    if (!tabelaAlertas) return;

    tabelaAlertas.innerHTML = "";

    alertas.forEach((alerta) => {
        const linha = document.createElement("tr");

        linha.classList.add(
            "border",
            "border-gray-200",
            "cursor-pointer"
        );

        linha.dataset.alertaId = alerta.id;

        const campos = [
            alerta.cano_detalhes?.codigo ?? "-",
            alerta.status,
            alerta.gravidade?.split("_")[1],
            alerta.tipo,
            alerta.reportado_em
                ? formatarData(alerta.reportado_em)
                : "-"
        ];

        campos.forEach((valor) => {
            const coluna = document.createElement("td");

            coluna.classList.add("px-3", "py-3", "text-sm");
            coluna.textContent = valor ?? "-";

            linha.appendChild(coluna);
        });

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


    const ehAutor = alertaPertenceAoUsuario(alertaSelecionado);

    const podeEditar = podeEditarAlertas && ehAutor;
    const podeExcluir = alertaPodeSerExcluido(alertaSelecionado);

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
            valor = valor.split("_")[1];
        }

        elemento.textContent = valor ?? "-";
    });

    const cardCodigo = painelAlertas.querySelector("#card-codigo");
    const cardStatus = painelAlertas.querySelector("#card-status-detalhe");

    if (cardCodigo) {
        cardCodigo.textContent = alertaSelecionado.cano_detalhes.codigo ?? "-";
    }

    if (cardStatus) {
        cardStatus.textContent = alertaSelecionado.status ?? "-";
    }



    containerAlertas.classList.remove("w-full");
    containerAlertas.classList.add("w-7/10");

    painelAlertas.classList.remove("hidden");
    painelAlertas.classList.add("flex");
});

btnFCloseAlertaDetalhe?.addEventListener("click", (event) => {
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

});

btnExcluirAlerta?.addEventListener("click", async () => {
    if (!alertaPodeSerExcluido(alertaSelecionado)) return;

    confirmActionModalTitle.textContent = "Excluir Alerta";
    confirmActionModalMessage.textContent = "Tem certeza que deseja excluir esse Alerta?";
    confirmActionModalButton.textContent = "Excluir";
    confirmActionModal?.showModal();
});

confirmActionModalButton?.addEventListener("click", async () => {
    if (!alertaPodeSerExcluido(alertaSelecionado)) return;

    confirmActionModalButton.disabled = true;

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
            const data = await response.json().catch(() => ({}));
            throw new Error(data.detail ?? "Não foi possível excluir o alerta.");
        }

        confirmActionModal.close();
        alertaSelecionado = null;
        btnExcluirAlerta.classList.add("hidden");
        painelAlertas.classList.remove("flex");
        painelAlertas.classList.add("hidden");
        containerAlertas.classList.remove("w-7/10");
        containerAlertas.classList.add("w-full");
        await listarAlertas();
    } catch (error) {
        window.alert(error.message);
    } finally {
        confirmActionModalButton.disabled = false;
    }
});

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

        const data = await response.json();

        if (!response.ok) {
            console.error("Erro ao salvar alerta:", data);
            return;
        }
        const alertaIdAtualizado = alertaSelecionado?.id;

        modalAlerta.close();
        formAlerta.reset();

        modoEdit = false;

        await listarAlertas();

        if (alertaIdAtualizado) {
        const alertaAtualizado = alertas.find(
            (alerta) => Number(alerta.id) === Number(alertaIdAtualizado)
        );

        if (alertaAtualizado) {
            const linha = tabelaAlertas.querySelector(
                `[data-alerta-id="${alertaIdAtualizado}"]`
            );

            linha?.click();
        }
    }
    } catch (error) {
        console.error("Erro na requisição:", error);
    }
});

formAtenderResolverAlerta?.addEventListener("submit", async (event) => {
    event.preventDefault();

    if (!alertaSelecionado) return;

    const path = alertaSelecionado.status === "EM_RESOLUCAO" ? "resolver" : "atender";

    try {
        const response = await fetch(
            `${formAtenderResolverAlerta.action}${alertaSelecionado.id}/${path}/`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-CSRFToken": formAtenderResolverAlerta.querySelector('[name="csrfmiddlewaretoken"]').value,
                },
            }
        );
        const data = await response.json();

        if (!response.ok) {
            console.error("Erro ao atender alerta:", data);
            return;
        }

        window.location.reload();


    } catch (error) {
        console.error("Erro na requisição:", error);
    }
});

function atualizarBotaoAtenderResolver(alerta) {
    if (!btnAtenderResolverAlerta) return;

    const status = alerta?.status;
    const estaResolvido = !alerta || status === "RESOLVIDO";

    btnAtenderResolverAlerta.classList.toggle("hidden", estaResolvido);
    btnAtenderResolverAlerta.classList.toggle("flex", !estaResolvido);

    if (labelAtenderResolverAlerta) {
        labelAtenderResolverAlerta.textContent =
            status === "EM_RESOLUCAO" ? "Finalizar" : "Atender";
    }
}

function preencherFormulario(dados, formulario) {
    Object.entries(dados).forEach(([campo, valor]) => {
        const elemento = formulario.elements.namedItem(campo);

        if (elemento) {
            elemento.value = valor ?? "";
        }
    });
}
