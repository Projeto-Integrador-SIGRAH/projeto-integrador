import { mostrarFeedback } from "./feedback.js";
import { CORES_STATUS_CANO, criarCelula, formatarData } from "./utils.js";
import { criarDetalheCano } from "./cano_detalhe.js";
import { criarFiltros } from "./filtros.js";

const tabela = document.querySelector("#lista-canos");
const containerTabela = document.querySelector("#container-tabela");

let canos = [];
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

const filtros = criarFiltros({
    form: document.querySelector("#filtros-canos"),
    chips: document.querySelector("#chips-filtros-canos"),
    resumo: document.querySelector("#resumo-filtros-canos"),
    limpar: document.querySelector("#limpar-filtros-canos"),
    nomeItem: { singular: "cano", plural: "canos" },
    filtros: [
        {
            chave: "codigo",
            rotulo: "Código",
            campo: document.querySelector("#filtro-codigo"),
            valor: (cano) => cano.codigo,
        },
        {
            chave: "material",
            rotulo: "Material",
            campo: document.querySelector("#filtro-material"),
            valor: (cano) => cano.material_nome,
        },
        {
            chave: "status",
            rotulo: "Status",
            campo: document.querySelector("#filtro-status"),
            valor: (cano) => cano.status,
            texto: (cano) => cano.status_display,
        },
        {
            chave: "diametro",
            rotulo: "Diâmetro",
            campo: document.querySelector("#filtro-diametro"),
            valor: (cano) => cano.diametro_mm,
            sufixo: " mm",
        },
    ],
    aoFiltrar: (filtrados, { filtrando }) => {
        renderizarCanos(filtrados, filtrando);

        const selecionado = detalheCano?.canoAtual;
        if (selecionado && !filtrados.some((cano) => cano.id === selecionado.id)) {
            detalheCano.fechar();
        }
    },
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

        filtros.definirItens(canos);
    } catch (error) {
        console.error(error);
        mostrarFeedback("Não foi possível carregar os canos.", "erro");
    }
}

listarCanos();

function renderizarCanos(lista, filtrando) {
    tabela.replaceChildren();

    lista.forEach((cano) => {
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
            { valor: `${cano.diametro_mm} mm` },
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

    if (lista.length === 0) {
        const linhaVazia = document.createElement("tr");
        const celulaVazia = document.createElement("td");
        celulaVazia.className = "px-3 py-3 text-sm text-gray-500";
        celulaVazia.colSpan = 5;
        celulaVazia.textContent = filtrando
            ? "Nenhum cano encontrado com esses filtros."
            : "Nenhum cano cadastrado.";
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
