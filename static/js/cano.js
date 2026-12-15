import { mostrarFeedback } from "./feedback.js";
import { CORES_STATUS_CANO, criarCelula, formatarData } from "./utils.js";
import { criarDetalheCano } from "./cano_detalhe.js";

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

async function listarCanos() {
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

    const selecionado = detalheCano?.canoAtual;
    if (selecionado) selecionarLinha(selecionado.id);
}

tabela?.addEventListener("click", (event) => {
    const linha = event.target.closest("tr");
    if (!linha) return;

    const cano = canos.find((item) => String(item.id) === linha.dataset.canoId);
    detalheCano?.mostrar(cano);
});
