import { CORES_STATUS_CANO, aplicarCorBadge } from "./utils.js";

document.querySelectorAll('[data-cores="status-cano"]').forEach((badge) => {
    aplicarCorBadge(badge, CORES_STATUS_CANO, badge.dataset.codigo);
});
