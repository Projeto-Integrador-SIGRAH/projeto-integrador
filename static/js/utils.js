export function formatarData(data) {
    const somenteData = /^(\d{4})-(\d{2})-(\d{2})$/.exec(data ?? "");
    const valor = somenteData
        ? new Date(Number(somenteData[1]), Number(somenteData[2]) - 1, Number(somenteData[3]))
        : new Date(data);
    return valor.toLocaleDateString("pt-BR");
}

export function preencherFormulario(dados, formulario) {
    Object.entries(dados).forEach(([campo, valor]) => {
        const elemento = formulario.elements.namedItem(campo);

        if (elemento) {
            elemento.value = valor ?? "";
        }
    });
}

export function definirTomConfirmacao(modal, destrutiva) {
    modal?.querySelectorAll("[data-confirm-tom]").forEach((elemento) => {
        elemento.classList.toggle("bg-sky-600", !destrutiva);
        elemento.classList.toggle("bg-red-600", destrutiva);
        if (elemento.tagName === "BUTTON") {
            elemento.classList.toggle("hover:bg-sky-700", !destrutiva);
            elemento.classList.toggle("hover:bg-red-700", destrutiva);
        }
    });
}

export const CORES_STATUS_CANO = {
    DISPONIVEL: ["bg-sky-100", "border-sky-600", "text-sky-700"],
    EM_OPERACAO: ["bg-sky-200", "border-sky-600", "text-sky-800"],
    MANUTENCAO: ["bg-yellow-100", "border-yellow-600", "text-yellow-800"],
    INATIVO: ["bg-gray-200", "border-gray-500", "text-gray-700"],
};

export const CORES_STATUS_ALERTA = {
    ENVIADO: ["bg-yellow-50", "border-yellow-600", "text-yellow-700"],
    EM_RESOLUCAO: ["bg-sky-100", "border-sky-600", "text-sky-700"],
    RESOLVIDO: ["bg-sky-200", "border-sky-600", "text-sky-800"],
    CANCELADO: ["bg-gray-200", "border-gray-500", "text-gray-700"],
};

export const CORES_GRAVIDADE = {
    ALTA: ["bg-red-50", "border-red-600", "text-red-600"],
    MEDIA: ["bg-orange-50", "border-orange-500", "text-orange-700"],
    BAIXA: ["bg-yellow-50", "border-yellow-600", "text-yellow-700"],
};

const CORES_PADRAO = ["bg-gray-100", "border-gray-400", "text-gray-600"];

const TODAS_AS_CORES = [
    ...new Set(
        [CORES_STATUS_CANO, CORES_STATUS_ALERTA, CORES_GRAVIDADE]
            .flatMap((cores) => Object.values(cores).flat())
            .concat(CORES_PADRAO)
    ),
];

export function aplicarCorBadge(elemento, cores, codigo) {
    elemento.classList.remove(...TODAS_AS_CORES);
    elemento.classList.add(...(cores[codigo] ?? CORES_PADRAO));
}

export function criarBadge(texto, cores, codigo) {
    const badge = document.createElement("span");
    badge.className = "px-3 py-1 border rounded-full text-xs inline-block whitespace-nowrap";
    badge.textContent = texto ?? "-";
    aplicarCorBadge(badge, cores, codigo);
    return badge;
}

export function criarCelula({ valor, badge }) {
    const coluna = document.createElement("td");
    coluna.classList.add("px-3", "py-3", "text-sm");

    if (badge) {
        coluna.appendChild(criarBadge(valor, badge.cores, badge.codigo));
    } else {
        coluna.textContent = valor ?? "-";
    }

    return coluna;
}
