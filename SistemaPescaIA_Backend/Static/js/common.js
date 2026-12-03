/**
 * Utilidades compartidas entre el Kiosco de Clientes y el Panel de Administración.
 */

const ICONOS_POR_FAMILIA = {
    CANA: "🎣",
    CARRETE: "⚙️",
    SENUELO: "🐟",
    LINEA: "🧵",
    ACCESORIO: "🪝"
};

/**
 * Resuelve el ícono visual de una categoría usando su metadato de base de datos o familia.
 * @param {object} categoria
 * @returns {string}
 */
function obtenerIconoCategoria(categoria) {
    if (!categoria) return "🎣";
    if (categoria.icono) return categoria.icono;
    if (categoria.codigo_familia && ICONOS_POR_FAMILIA[categoria.codigo_familia]) {
        return ICONOS_POR_FAMILIA[categoria.codigo_familia];
    }
    return "🎣";
}

/**
 * Escapa caracteres especiales HTML para prevenir inyección en plantillas dinámicas.
 * @param {string} valor
 * @returns {string}
 */
function escaparHtml(valor) {
    return String(valor ?? "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
}

/**
 * Traduce el código interno de origen de selección a una etiqueta legible para el cliente.
 * @param {string} origen
 * @returns {string}
 */
function etiquetaOrigenSeleccion(origen) {
    if (origen === "IA_VISION") return "Identificado por IA";
    if (origen === "IA_RECOMENDADOR") return "Sugerido por IA";
    return "Catálogo";
}

let temporizadorToast = null;

/**
 * Muestra una notificación temporal no bloqueante en pantalla.
 * @param {string} mensaje
 * @param {"info"|"ok"|"error"} tipo
 */
function mostrarNotificacion(mensaje, tipo = "info") {
    const toast = document.getElementById("toastNotificacion");
    if (!toast) return;

    toast.textContent = mensaje;
    toast.className = `toast-notification toast-${tipo}`;
    toast.classList.remove("hidden");

    clearTimeout(temporizadorToast);
    temporizadorToast = setTimeout(() => {
        toast.classList.add("hidden");
    }, 3500);
}
