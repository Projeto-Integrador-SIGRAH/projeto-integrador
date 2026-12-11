const modal = document.querySelector("#modal-cano");
const btnEditarCano = document.querySelector("#btn-editar-cano")
const modelForm = document.querySelector("#form-cano")
const buttonCloseModal = modal?.querySelector("#close-button-modal")
const modalTitle = document.querySelector("#titulo-modal")
const submitButton = document.querySelector("#submit-button")
const closeButtonDetalhe = document.querySelector("#close-button-detalhe-cano")
const coresStatus = {
  "DISPONIVEL": ["bg-sky-100", "border-sky-600", "text-sky-700"],
    "EM_OPERACAO": ["bg-sky-200", "border-sky-600", "text-sky-800"],
    "MANUTENCAO": ["bg-yellow-100", "border-yellow-600", "text-yellow-800"],
    "INATIVO": ["bg-gray-200", "border-gray-500", "text-gray-700"],
};

const todasClassesCor = Object.values(coresStatus).flat();

function aplicarCorBadgeCano(elemento, statusCodigo) {
    elemento.classList.remove(...todasClassesCor);
    const cores = coresStatus[statusCodigo] || ["bg-gray-100", "border-gray-400", "text-gray-600"];
    elemento.classList.add(...cores);
}

const baseActionUrl = modelForm?.getAttribute("action") || "";

btnEditarCano?.addEventListener("click", () => {
    modalTitle.textContent = "Editar Cano"
    submitButton.textContent = "Salvar"
    modelForm.reset();
    preencherFormulario(window.canoSelecionado, modelForm);
    modelForm.action = `${baseActionUrl}${window.canoSelecionado.id}/`;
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

        const linhaEditada = tabela.querySelector(`tr[data-cano-id="${window.canoSelecionado.id}"]`);
        linhaEditada?.click();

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
window.canoSelecionado = null;

async function listarCanos() {
    const tabela = document.querySelector("#lista-canos")
    if (!tabela) return;

    try {
        const response = await fetch(tabela.dataset.apiUrl);

        if (!response.ok){
            throw new Error("Erro ao buscar os canos.")
        }

        const data = await response.json();
        canos = Array.isArray(data) ? data : data.results;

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

        linha.classList.add("border", "border-gray-200", "cursor-pointer", "hover:bg-sky-200")

        linha.dataset.canoId = cano.id

            const campos = [
            cano.codigo,
            cano.material_nome,
            `${cano.diametro} mm`,
            cano.status_display,
            `${formatarData(cano.atualizado_em)}`,
        ]

        campos.forEach((valor, index) => {
            const coluna = document.createElement("td")
            coluna.classList.add("px-3", "py-3", "text-sm")

            if (index === 3) {
                const badge = document.createElement("span")
                badge.className = "px-3 py-1 border rounded-full text-xs inline-block whitespace-nowrap"
                badge.textContent = valor ?? "-";
                aplicarCorBadgeCano(badge, cano.status)
                coluna.appendChild(badge)
            } else {
                coluna.textContent = valor ?? "-"
            }

            linha.appendChild(coluna)
        })

        tabela.appendChild(linha)
    })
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

    painelDetalhe.querySelectorAll("[data-campo]").forEach((elemento) => {
        const campo = elemento.dataset.campo;
        let valor = window.canoSelecionado[campo];

        if (campo === "status") {
            aplicarCorBadgeCano(elemento, window.canoSelecionado.status);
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


