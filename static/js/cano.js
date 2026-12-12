const modal = document.querySelector("#modal-cano");
const btnEditarCano = document.querySelector("#btn-editar-cano");
const modelForm = document.querySelector("#form-cano");
const buttonCloseModal = document.querySelector("#close-button-modal");
const modalTitle = document.querySelector("#titulo-modal");
const submitButton = document.querySelector("#submit-button");
const tabela = document.querySelector("#lista-canos");
const containerTabela = document.querySelector("#container-tabela");
const painelDetalhe = document.querySelector("#painel-detalhe");
const formularioFiltros = document.querySelector("#filtros-canos");
const chipsFiltros = document.querySelector("#chips-filtros");
const resumoCanos = document.querySelector("#resumo-canos");

const camposFiltro = {
    id: document.querySelector("#filtro-codigo"),
    material: document.querySelector("#filtro-material"),
    status: document.querySelector("#filtro-status"),
    diametro: document.querySelector("#filtro-diametro"),
};
const rotulosFiltro = {
    id: "ID",
    material: "Material",
    status: "Status",
    diametro: "Diâmetro",
};

let canos = [];
let canoSelecionado = null;
let filtrosAplicados = {};

function normalizar(valor) {
    return String(valor ?? "").trim().toLocaleLowerCase("pt-BR");
}

function formatarData(data) {
    return new Date(data).toLocaleDateString("pt-BR");
}

function preencherFormulario(dados, formulario) {
    Object.entries(dados).forEach(([campo, valor]) => {
        const elemento = formulario.elements.namedItem(campo);
        if (elemento) elemento.value = valor ?? "";
    });
}

function obterFiltrosSelecionados() {
    return Object.fromEntries(
        Object.entries(camposFiltro)
            .map(([campo, select]) => [campo, select.value.trim()])
            .filter(([, valor]) => valor !== ""),
    );
}

function preencherOpcoes(select, opcoes) {
    select.length = 1;
    opcoes.forEach(({ valor, rotulo }) => {
        select.add(new Option(rotulo, valor));
    });
}

function preencherOpcoesFiltro() {
    const codigos = new Map();
    const materiais = new Map();
    const status = new Map();
    const diametros = new Set();

    canos.forEach((cano) => {
        const codigo = String(cano.codigo ?? "").trim();
        const material = String(cano.material ?? "").trim();
        const codigoKey = normalizar(codigo);
        const materialKey = normalizar(material);
        const statusValor = String(cano.status ?? "").trim();
        const statusKey = normalizar(statusValor);
        const statusRotulo = String(cano.status_display ?? statusValor).trim();
        const diametro = Number(cano.diametro);

        if (codigo && !codigos.has(codigoKey)) codigos.set(codigoKey, codigo);
        if (material && !materiais.has(materialKey)) materiais.set(materialKey, material);
        if (statusValor && !status.has(statusKey)) {
            status.set(statusKey, { valor: statusValor, rotulo: statusRotulo });
        }
        if (Number.isFinite(diametro)) diametros.add(diametro);
    });

    const compararTexto = (a, b) => a.localeCompare(b, "pt-BR", { sensitivity: "base" });
    const compararNatural = (a, b) => a.localeCompare(b, "pt-BR", { numeric: true, sensitivity: "base" });

    preencherOpcoes(
        camposFiltro.id,
        [...codigos.values()].sort(compararNatural).map((valor) => ({ valor, rotulo: valor })),
    );
    preencherOpcoes(
        camposFiltro.material,
        [...materiais.values()].sort(compararTexto).map((valor) => ({ valor, rotulo: valor })),
    );
    preencherOpcoes(
        camposFiltro.status,
        [...status.values()].sort((a, b) => compararTexto(a.rotulo, b.rotulo)),
    );
    preencherOpcoes(
        camposFiltro.diametro,
        [...diametros].sort((a, b) => a - b).map((valor) => ({
            valor: String(valor),
            rotulo: `${valor} mm`,
        })),
    );
}

function restaurarFiltrosDaUrl() {
    const parametros = new URLSearchParams(window.location.search);
    Object.entries(camposFiltro).forEach(([campo, select]) => {
        const valor = parametros.get(campo);
        if (valor === null) return;

        const opcao = [...select.options].find(
            (item) => normalizar(item.value) === normalizar(valor),
        );
        if (opcao) select.value = opcao.value;
    });
}

function canoCombina(cano, filtros) {
    return Object.entries(filtros).every(([campo, valor]) => {
        if (campo === "diametro") return Number(cano.diametro) === Number(valor);
        const propriedade = campo === "id" ? cano.codigo : cano[campo];
        return normalizar(propriedade) === normalizar(valor);
    });
}

function atualizarUrl() {
    const url = new URL(window.location.href);
    Object.keys(camposFiltro).forEach((campo) => url.searchParams.delete(campo));
    Object.entries(filtrosAplicados).forEach(([campo, valor]) => {
        url.searchParams.set(campo, valor);
    });
    window.history.replaceState({}, "", `${url.pathname}${url.search}${url.hash}`);
}

function renderizarChips() {
    chipsFiltros.replaceChildren();
    const filtros = Object.entries(filtrosAplicados);
    chipsFiltros.classList.toggle("hidden", filtros.length === 0);
    chipsFiltros.classList.toggle("flex", filtros.length > 0);

    filtros.forEach(([campo, valor]) => {
        const chip = document.createElement("span");
        chip.className = "inline-flex items-center gap-1 rounded-full bg-sky-100 px-3 py-1 text-sm text-sky-800";

        let valorExibido = valor;
        if (campo === "diametro") valorExibido = `${Number(valor)} mm`;
        if (campo === "status") {
            const opcao = [...camposFiltro.status.options].find((item) => item.value === valor);
            if (opcao) valorExibido = opcao.textContent;
        }

        const texto = document.createElement("span");
        texto.textContent = `${rotulosFiltro[campo]}: ${valorExibido}`;

        const remover = document.createElement("button");
        remover.type = "button";
        remover.textContent = "×";
        remover.className = "rounded-full px-1 text-sky-800 hover:bg-sky-200 focus:outline-none focus:ring-2 focus:ring-sky-600";
        remover.setAttribute("aria-label", `Remover filtro de ${rotulosFiltro[campo]}: ${valorExibido}`);
        remover.addEventListener("click", () => {
            camposFiltro[campo].value = "";
            aplicarFiltros();
        });

        chip.append(texto, remover);
        chipsFiltros.append(chip);
    });
}

function atualizarResumo(quantidadeCorrespondente, total, possuiFiltros) {
    const tipoCano = total === 1 ? "cano" : "canos";
    if (possuiFiltros && quantidadeCorrespondente === 0) {
        resumoCanos.textContent = `Nenhum cano encontrado com esses filtros. Mostrando 0 de ${total} ${tipoCano} com os filtros aplicados.`;
        return;
    }
    if (total === 0) {
        resumoCanos.textContent = "Nenhum cano cadastrado.";
        return;
    }
    resumoCanos.textContent = `Mostrando ${quantidadeCorrespondente} de ${total} ${tipoCano} com os filtros aplicados.`;
}

function atualizarDetalhes(cano) {
    canoSelecionado = cano;
    if (!cano) {
        painelDetalhe.classList.add("hidden");
        painelDetalhe.classList.remove("flex");
        containerTabela.classList.add("w-full");
        containerTabela.classList.remove("w-7/10");
        return;
    }

    painelDetalhe.querySelectorAll("[data-campo]").forEach((elemento) => {
        const campo = elemento.dataset.campo;
        let valor = cano[campo];

        if (campo === "diametro" && valor !== null && valor !== undefined) {
            valor = `${Number(valor)} mm`;
        } else if (["data_instalacao", "criado_em", "atualizado_em"].includes(campo) && valor) {
            valor = formatarData(valor);
        } else if (campo === "status") {
            valor = cano.status_display ?? valor;
        }
        elemento.textContent = valor ?? "-";
    });

    containerTabela.classList.remove("w-full");
    containerTabela.classList.add("w-7/10");
    painelDetalhe.classList.remove("hidden");
    painelDetalhe.classList.add("flex");
}

function selecionarCano(cano, linha) {
    tabela.querySelector(".linha-selecionada")?.classList.remove("bg-sky-500", "linha-selecionada");
    linha.classList.add("bg-sky-500", "linha-selecionada");
    atualizarDetalhes(cano);
}

function criarLinha(cano, ehNaoCorrespondente, separarGrupo) {
    const linha = document.createElement("tr");
    linha.classList.add("border", "border-gray-200", "cursor-pointer");
    if (ehNaoCorrespondente) linha.classList.add("opacity-60");
    if (separarGrupo) linha.classList.add("border-t-2", "border-t-gray-400");
    linha.dataset.canoId = String(cano.id);
    linha.tabIndex = 0;

    const campos = [
        cano.codigo,
        cano.material,
        cano.diametro == null ? "-" : `${Number(cano.diametro)} mm`,
        cano.status_display ?? cano.status,
        cano.atualizado_em ? formatarData(cano.atualizado_em) : "-",
    ];

    campos.forEach((valor) => {
        const coluna = document.createElement("td");
        coluna.classList.add("px-3", "py-3", "text-sm");
        coluna.textContent = valor ?? "-";
        linha.append(coluna);
    });

    linha.addEventListener("click", () => selecionarCano(cano, linha));
    linha.addEventListener("keydown", (event) => {
        if (event.key === "Enter" || event.key === " ") {
            event.preventDefault();
            selecionarCano(cano, linha);
        }
    });
    return linha;
}

function renderizarCanos() {
    const correspondentes = canos.filter((cano) => canoCombina(cano, filtrosAplicados));
    const naoCorrespondentes = canos.filter((cano) => !canoCombina(cano, filtrosAplicados));
    const fragmento = document.createDocumentFragment();

    correspondentes.forEach((cano) => fragmento.append(criarLinha(cano, false, false)));
    naoCorrespondentes.forEach((cano, indice) => {
        fragmento.append(criarLinha(cano, true, indice === 0 && correspondentes.length > 0));
    });
    tabela.replaceChildren(fragmento);

    const selecionado = canoSelecionado && canos.find((cano) => cano.id === canoSelecionado.id);
    const proximoSelecionado = selecionado || correspondentes[0] || naoCorrespondentes[0];
    if (proximoSelecionado) {
        const linha = [...tabela.rows].find((item) => item.dataset.canoId === String(proximoSelecionado.id));
        selecionarCano(proximoSelecionado, linha);
    } else {
        atualizarDetalhes(null);
    }

    atualizarResumo(correspondentes.length, canos.length, Object.keys(filtrosAplicados).length > 0);
}

function aplicarFiltros() {
    filtrosAplicados = obterFiltrosSelecionados();
    atualizarUrl();
    renderizarChips();
    renderizarCanos();
}

async function listarCanos() {
    const url = new URL(tabela.dataset.apiUrl, window.location.origin);
    const response = await fetch(url);
    if (!response.ok) throw new Error("Erro ao buscar os canos.");

    const dados = await response.json();
    if (!Array.isArray(dados)) throw new Error("A resposta da API de canos não é uma lista.");
    canos = dados;

    preencherOpcoesFiltro();
    restaurarFiltrosDaUrl();
    filtrosAplicados = obterFiltrosSelecionados();
    renderizarChips();
    renderizarCanos();
}

formularioFiltros.addEventListener("submit", (event) => {
    event.preventDefault();
    aplicarFiltros();
});

Object.values(camposFiltro).forEach((select) => {
    select.addEventListener("change", aplicarFiltros);
});

formularioFiltros.addEventListener("reset", (event) => {
    event.preventDefault();
    Object.values(camposFiltro).forEach((select) => {
        select.value = "";
    });
    aplicarFiltros();
});

btnEditarCano?.addEventListener("click", () => {
    if (!canoSelecionado) return;
    modalTitle.textContent = "Editar Cano";
    submitButton.textContent = "Salvar";
    modelForm.reset();
    preencherFormulario(canoSelecionado, modelForm);
    modelForm.action = `${modelForm.action.replace(/\/\d+\/?$/, "").replace(/\/$/, "")}/${canoSelecionado.id}/`;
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

listarCanos().catch((error) => {
    resumoCanos.textContent = "Não foi possível carregar os canos. Tente novamente.";
    console.error(error);
});


