const modal = document.querySelector("#modal-cano");
const btnEditarCano = document.querySelector("#btn-editar-cano")
const modelForm = document.querySelector("#form-cano")
const buttonCloseModal = document.querySelector("#close-button-modal")
const modalTitle = document.querySelector("#titulo-modal")
const submitButton = document.querySelector("#submit-button")
const closeButtonDetalhe = document.querySelector("#close-button-detalhe-cano")
const btnExcluirCano = document.querySelector("#btn-excluir-cano")
const confirmacaoCanoModal = document.querySelector("#modal-confirm-action")
const confirmacaoCanoBotao = document.querySelector("#modal-confirm-action-button")
const confirmacaoCanoTitulo = document.querySelector("#modal-confirm-action-titulo")
const confirmacaoCanoMensagem = document.querySelector("#modal-confirm-action-mensagem")
let canoParaExcluir = null

btnEditarCano?.addEventListener("click", () => {
    modalTitle.textContent = "Editar Cano"
    submitButton.textContent = "Salvar"
    modelForm.reset();
    preencherFormulario(canoSelecionado, modelForm);
    modelForm.action += canoSelecionado.id + "/"
    modelForm.dataset.method = "PATCH"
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

        const data = await response.json();

        if (!response.ok) {
            console.error("Erro ao editar:", data);
            return;
        }

        modal.close();

        await listarCanos();

    } catch (error) {
        console.error("Erro na requisição:", error);
    }

});

function preencherFormulario(dados, formulario) {
    Object.entries(dados).forEach(([campo, valor]) => {
        const elemento = formulario.elements.namedItem(campo);

        if (elemento) {
            elemento.value = valor ?? "";
        }
    });
}

function formatarData(data) {
    return new Date(data).toLocaleDateString("pt-BR");
}

let canos = []
window.canoSelecionado = null

async function listarCanos() {
    const tabela = document.querySelector("#lista-canos")

    try {
        const response = await fetch(tabela.dataset.apiUrl);

        if (!response.ok){
            throw new Error("Erro ao buscar os canos.")
        }

        canos = await response.json()

        renderizarCanos(canos)
    } catch(error){
        console.log(error);
    }
}

listarCanos()

function renderizarCanos(canos){
    const tabela = document.querySelector("#lista-canos")

    tabela.innerHTML = ""

    canos.forEach((cano) => {
        const linha = document.createElement("tr")

        linha.classList.add("border", "border-gray-200", "cursor-pointer", "hover:bg-gray-200")

        linha.dataset.canoId = cano.id

        const campos = [
            cano.codigo,
            cano.material_nome,
            `${cano.diametro} mm`,
            cano.status,
            `${formatarData(cano.atualizado_em)}`,
        ]

        campos.forEach((valor) => {
            const coluna = document.createElement("td")

            coluna.classList.add("px-3", "py-3", "text-sm")
            coluna.textContent = valor ?? "-"

            linha.appendChild(coluna)
        })

        tabela.appendChild(linha)
    })
}

const tabela = document.querySelector("#lista-canos");
const containerTabela = document.querySelector("#container-tabela");
const painelDetalhe = document.querySelector("#painel-detalhe");

tabela.addEventListener("click", (event) => {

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
    btnExcluirCano?.classList.toggle(
        "hidden",
        window.canoSelecionado.status === "INATIVO"
    );

    painelDetalhe.querySelectorAll("[data-campo]").forEach((elemento) => {
        const campo = elemento.dataset.campo;
        let valor = canoSelecionado[campo];

        if (campo === "material") {
            valor = canoSelecionado.material_nome;
        }
        if (campo === "equipe_responsavel") {
            valor = canoSelecionado.equipe_responsavel_nome;
        }
        if (campo === "observacoes") {
            valor = canoSelecionado.observacoes || "Nenhuma observação registrada";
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
    painelDetalhe.classList.remove("flex");
    painelDetalhe.classList.add("hidden");

    containerTabela.classList.remove("w-7/10");
    containerTabela.classList.add("w-full");

    const linhaSelecionada = tabela.querySelector(".linha-selecionada");

    if (linhaSelecionada) {
        linhaSelecionada.classList.remove("bg-sky-500", "linha-selecionada");
    }

    canoSelecionado = null;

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
        window.alert(error.message);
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
            const data = await response.json().catch(() => ({}));
            throw new Error(data.detail ?? "Não foi possível excluir o cano.");
        }

        confirmacaoCanoModal.close();
        painelDetalhe.classList.remove("flex");
        painelDetalhe.classList.add("hidden");
        containerTabela.classList.remove("w-7/10");
        containerTabela.classList.add("w-full");
        window.canoSelecionado = null;
        canoParaExcluir = null;
        await listarCanos();
    } catch (error) {
        window.alert(error.message);
    } finally {
        confirmacaoCanoBotao.disabled = false;
    }
});
