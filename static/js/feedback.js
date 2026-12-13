// Feedback global de sucesso/erro (toasts). O container fica em templates/partials/feedback.html.
//
// Uso em módulos:      import { mostrarFeedback } from "./feedback.js";
// Uso em scripts comuns: window.mostrarFeedback("Mensagem", "erro");

const DURACAO_PADRAO_MS = 3000;

const ESTILOS = {
    sucesso: { role: "status", classes: ["bg-green-50", "border-green-600", "text-green-800"] },
    erro: { role: "alert", classes: ["bg-red-50", "border-red-600", "text-red-700"] },
    aviso: { role: "status", classes: ["bg-yellow-50", "border-yellow-600", "text-yellow-800"] },
    info: { role: "status", classes: ["bg-sky-50", "border-sky-600", "text-sky-800"] },
};

const container = document.querySelector("#feedback-container");
const lista = container?.querySelector("#feedback-lista");
const suportaPopover = typeof container?.showPopover === "function";

function trazerParaFrente() {
    if (!suportaPopover) return;
    if (container.matches(":popover-open")) container.hidePopover();
    container.showPopover();
}

function esconderSeVazio() {
    if (suportaPopover && !lista.children.length && container.matches(":popover-open")) {
        container.hidePopover();
    }
}

export function mostrarFeedback(mensagem, tipo = "sucesso", { duracao = DURACAO_PADRAO_MS } = {}) {
    if (!container || !lista) {
        console.warn("Componente de feedback não encontrado na página:", mensagem);
        return;
    }

    const estilo = ESTILOS[tipo] ?? ESTILOS.info;

    const toast = document.createElement("div");
    toast.setAttribute("role", estilo.role);
    toast.className =
        "flex items-start gap-3 rounded-lg border border-l-4 px-4 py-3 text-sm shadow-lg";
    toast.classList.add(...estilo.classes);

    const texto = document.createElement("p");
    texto.className = "flex-1 whitespace-pre-line";
    texto.textContent = mensagem;

    const fechar = document.createElement("button");
    fechar.type = "button";
    fechar.className = "cursor-pointer font-bold leading-none opacity-60 transition hover:opacity-100";
    fechar.setAttribute("aria-label", "Fechar");
    fechar.textContent = "×";

    const remover = () => {
        toast.remove();
        esconderSeVazio();
    };

    fechar.addEventListener("click", remover);
    toast.append(texto, fechar);
    lista.appendChild(toast);
    trazerParaFrente();

    if (duracao > 0) {
        setTimeout(remover, duracao);
    }
}

function rotuloDoCampo(campo, formulario) {
    const elemento = formulario?.elements.namedItem(campo);
    if (!elemento) return campo;

    const rotulo =
        (elemento.id && formulario.querySelector(`label[for="${elemento.id}"]`)) ||
        elemento.parentElement?.querySelector("label");

    return rotulo?.textContent.trim() || campo;
}

export function mensagemDeErro(data, padrao = "Não foi possível concluir a operação.", formulario = null) {
    if (!data) return padrao;
    if (typeof data === "string") return data;
    if (Array.isArray(data)) return data.join("\n") || padrao;
    if (data.detail) return String(data.detail);

    const linhas = Object.entries(data).map(([campo, erros]) => {
        const texto = Array.isArray(erros) ? erros.join(" ") : String(erros);
        return campo === "non_field_errors" ? texto : `${rotuloDoCampo(campo, formulario)}: ${texto}`;
    });

    return linhas.join("\n") || padrao;
}

window.mostrarFeedback = mostrarFeedback;
window.mensagemDeErro = mensagemDeErro;

container?.querySelectorAll("[data-feedback-inicial]").forEach((elemento) => {
    mostrarFeedback(elemento.textContent.trim(), elemento.dataset.tipo);
    elemento.remove();
});
