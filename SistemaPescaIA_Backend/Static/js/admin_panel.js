/**
 * Controlador del Panel de Administración del Kiosco Inteligente de Pesca.
 * Gestiona autenticación por PIN, modo mantenimiento, temporizador de inactividad,
 * etiquetado técnico, cupones de descuento, auditoría de precios y reportes de analítica.
 */

let todosLosProductosAuditoria = [];
let arbolMarcasCatalogo = {};
let catalogoGlobalEtiquetas = [];
let catalogoCupones = [];
let borradorEtiquetasModal = [];
let productoActualModal = null;

document.addEventListener("DOMContentLoaded", async () => {
    await cargarMetadatosTiendaAdmin();

    const pinGuardado = sessionStorage.getItem("admin_pin_sesion");
    if (pinGuardado) {
        const res = await fetch("/api/v1/admin/autenticar", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ pin: pinGuardado })
        });
        const data = await res.json();
        if (data.autorizado) {
            await desbloquearInterfazAdmin(pinGuardado);
            return;
        }
        sessionStorage.removeItem("admin_pin_sesion");
    }

    setTimeout(() => document.getElementById("inputPinLockScreen").focus(), 100);
});

async function cargarMetadatosTiendaAdmin() {
    try {
        const res = await fetch("/api/v1/admin/config-publica");
        if (res.status !== 200) return;
        const cfg = await res.json();
        const nombre = cfg.nombre_tienda || "Tienda de Pesca";
        const anio = new Date().getFullYear();

        const headerEl = document.getElementById("nombreTiendaAdminHeader");
        const footerEl = document.getElementById("copyrightAdminFooter");
        if (headerEl) headerEl.textContent = nombre;
        if (footerEl) footerEl.textContent = `© ${anio} ${nombre} · Panel de Gestión Administrativa.`;
    } catch {
        // Conserva encabezado estándar ante error de conexión
    }
}

/* --------------------------------------------------------------------------
 * Autenticación y control de sesión administrativa
 * -------------------------------------------------------------------------- */

async function desbloquearPanelAdminDesdeLockScreen() {
    const pin = document.getElementById("inputPinLockScreen").value;
    const err = document.getElementById("errorPinLockScreen");

    const res = await fetch("/api/v1/admin/autenticar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin })
    });
    const data = await res.json();

    if (!data.autorizado) {
        err.textContent = `⚠️ ${data.mensaje}`;
        return;
    }

    sessionStorage.setItem("admin_pin_sesion", pin);
    await desbloquearInterfazAdmin(pin);
}

async function desbloquearInterfazAdmin(pin) {
    document.getElementById("lockScreenAdmin").classList.add("hidden");
    document.getElementById("contenidoAdminProtegido").classList.remove("hidden");
    document.getElementById("inputPinMantenimiento").value = pin;

    await actualizarBadgeMantenimientoAdmin();
    await recargarCatalogoGlobalEtiquetas();
    await cargarDatosAuditoriaYCupones();
    await mostrarResumenEtiquetasProducto();
    await cargarConfigInactividadAdmin();
    await cargarReportesAnaliticaAdmin();
}

function bloquearYCerrarSesionAdmin() {
    sessionStorage.removeItem("admin_pin_sesion");
    window.location.href = "/";
}

/* --------------------------------------------------------------------------
 * Control operativo: modo mantenimiento
 * -------------------------------------------------------------------------- */

async function actualizarBadgeMantenimientoAdmin() {
    const res = await fetch("/api/v1/admin/mantenimiento");
    const data = await res.json();
    const badge = document.getElementById("badgeEstadoMantenimientoAdmin");
    if (data.modo_mantenimiento) {
        badge.className = "stock-badge stock-rojo";
        badge.textContent = "⛔ Kiosco en Mantenimiento";
    } else {
        badge.className = "stock-badge stock-verde";
        badge.textContent = "● Kiosco Operativo";
    }
}

async function cambiarModoMantenimientoUI(activar) {
    const pin = document.getElementById("inputPinMantenimiento").value || sessionStorage.getItem("admin_pin_sesion");
    const feedback = document.getElementById("feedbackMantenimiento");

    const res = await fetch("/api/v1/admin/mantenimiento", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ activar, pin })
    });
    const data = await res.json();
    feedback.style.color = data.autorizado ? "#0d9488" : "#b91c1c";
    feedback.textContent = `${data.autorizado ? "✔ " : "⚠️ "}${data.mensaje}`;
    if (data.autorizado) await actualizarBadgeMantenimientoAdmin();
}

/* --------------------------------------------------------------------------
 * Clasificación y gestión de etiquetas técnicas
 * -------------------------------------------------------------------------- */

async function recargarCatalogoGlobalEtiquetas() {
    const res = await fetch("/api/v1/catalogo/etiquetas");
    const data = await res.json();
    catalogoGlobalEtiquetas = data.etiquetas || [];
}

async function sugerirEtiquetasIA() {
    const descripcion = document.getElementById("txtDescripcionIA").value.trim();
    const cont = document.getElementById("resultadoSugerenciasIA");
    if (!descripcion) {
        cont.innerHTML = '<span style="color:#b91c1c; font-size:0.85rem;">Ingresa una descripción técnica para analizar.</span>';
        return;
    }
    const res = await fetch("/api/v1/catalogo/etiquetas/sugerir", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ descripcion_tecnica: descripcion })
    });
    const data = await res.json();
    cont.innerHTML = (data.sugerencias || []).length === 0
        ? '<span style="color:#64748b; font-size:0.85rem;">No se detectaron etiquetas registradas para esa descripción.</span>'
        : data.sugerencias.map(s => `<span class="tag-badge">✨ ${escaparHtml(s.nombre_etiqueta)} (${escaparHtml(s.tipo_etiqueta)})</span>`).join("");
}

function limpiarAsistenteIA() {
    document.getElementById("txtDescripcionIA").value = "";
    document.getElementById("resultadoSugerenciasIA").innerHTML = "";
}

async function crearEtiquetaManualUI() {
    const inputNombre = document.getElementById("inputNuevaEtiquetaNombre");
    const selectTipo = document.getElementById("selectNuevaEtiquetaTipo");
    const feedback = document.getElementById("mensajeCreacionEtiqueta");
    const nombre = inputNombre.value.trim();
    if (!nombre) {
        feedback.style.color = "#b91c1c";
        feedback.textContent = "⚠️ Ingresa un nombre para la etiqueta.";
        return;
    }
    const res = await fetch("/api/v1/catalogo/etiquetas", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ nombre_etiqueta: nombre, tipo_etiqueta: selectTipo.value })
    });
    const data = await res.json();
    await recargarCatalogoGlobalEtiquetas();
    inputNombre.value = "";
    feedback.style.color = data.creada ? "#0d9488" : "#0284c7";
    feedback.textContent = `✔ ${data.mensaje}: "${data.etiqueta.nombre_etiqueta}"`;
}

async function mostrarResumenEtiquetasProducto() {
    const idProd = document.getElementById("selectProdEtiqueta").value;
    if (!idProd) return;
    const res = await fetch(`/api/v1/catalogo/productos/${idProd}/ficha`);
    const ficha = await res.json();
    productoActualModal = ficha;

    const cont = document.getElementById("vistaPreviaEtiquetasProducto");
    cont.innerHTML = (!ficha.etiquetas || ficha.etiquetas.length === 0)
        ? '<span style="color:#64748b; font-size:0.85rem;">Este producto aún no tiene etiquetas vinculadas.</span>'
        : ficha.etiquetas.map(e => `<span class="tag-badge">${escaparHtml(e.nombre_etiqueta)} <small>(${escaparHtml(e.tipo_etiqueta)})</small></span>`).join("");
}

async function abrirModalGestionEtiquetas() {
    await recargarCatalogoGlobalEtiquetas();
    await mostrarResumenEtiquetasProducto();
    if (!productoActualModal) return;

    borradorEtiquetasModal = [...(productoActualModal.etiquetas || [])];
    document.getElementById("tituloModalEtiquetas").textContent = `Etiquetas de: ${productoActualModal.nombre}`;
    document.getElementById("subtituloModalEtiquetas").textContent = `SKU: ${productoActualModal.sku} · Marca: ${productoActualModal.marca}`;
    renderizarEditorEtiquetasModal();
    document.getElementById("modalGestionEtiquetas").classList.remove("hidden");
}

function renderizarEditorEtiquetasModal() {
    const cajaChips = document.getElementById("contenedorChipsEditables");
    const selectorAgregar = document.getElementById("selectAgregarEtiquetaModal");

    cajaChips.innerHTML = borradorEtiquetasModal.length === 0
        ? '<span style="color:#64748b; font-size:0.86rem;">Sin etiquetas vinculadas.</span>'
        : borradorEtiquetasModal.map(e => `
            <span class="tag-chip-removable">
                ${escaparHtml(e.nombre_etiqueta)} <small>(${escaparHtml(e.tipo_etiqueta)})</small>
                <button type="button" onclick="quitarEtiquetaDeBorradorModal(${e.id_etiqueta})">✕</button>
            </span>`).join("");

    const idsAsignados = new Set(borradorEtiquetasModal.map(e => e.id_etiqueta));
    const disponibles = catalogoGlobalEtiquetas.filter(e => !idsAsignados.has(e.id_etiqueta));
    selectorAgregar.innerHTML = disponibles.length === 0
        ? '<option value="">Todas las etiquetas ya están asignadas</option>'
        : disponibles.map(e => `<option value="${e.id_etiqueta}">${escaparHtml(e.nombre_etiqueta)} (${escaparHtml(e.tipo_etiqueta)})</option>`).join("");
}

function quitarEtiquetaDeBorradorModal(idEtiqueta) {
    borradorEtiquetasModal = borradorEtiquetasModal.filter(e => e.id_etiqueta !== idEtiqueta);
    renderizarEditorEtiquetasModal();
}

function agregarEtiquetaEnBorradorModal() {
    const idSel = parseInt(document.getElementById("selectAgregarEtiquetaModal").value, 10);
    const obj = catalogoGlobalEtiquetas.find(e => e.id_etiqueta === idSel);
    if (obj && !borradorEtiquetasModal.some(e => e.id_etiqueta === idSel)) {
        borradorEtiquetasModal.push(obj);
        renderizarEditorEtiquetasModal();
    }
}

function cerrarModalGestionEtiquetas() {
    borradorEtiquetasModal = [];
    document.getElementById("modalGestionEtiquetas").classList.add("hidden");
}

async function guardarCambiosEtiquetasModal() {
    if (!productoActualModal) return;
    await fetch(`/api/v1/catalogo/productos/${productoActualModal.id_producto}/etiquetas`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ids_etiquetas: borradorEtiquetasModal.map(e => e.id_etiqueta) })
    });
    document.getElementById("modalGestionEtiquetas").classList.add("hidden");
    await mostrarResumenEtiquetasProducto();
    mostrarNotificacion("✔ Etiquetas del producto actualizadas e indexadas.", "ok");
}

/* --------------------------------------------------------------------------
 * Auditoría de precios y gestión modular de cupones
 * -------------------------------------------------------------------------- */

async function cargarDatosAuditoriaYCupones() {
    const [resProd, resCup] = await Promise.all([
        fetch("/api/v1/catalogo/productos"),
        fetch("/api/v1/catalogo/cupones")
    ]);
    const dataProd = await resProd.json();
    const dataCup = await resCup.json();

    todosLosProductosAuditoria = dataProd.productos || [];
    arbolMarcasCatalogo = dataProd.arbol_marcas || {};
    catalogoCupones = dataCup.cupones || [];

    const selProdEtiq = document.getElementById("selectProdEtiqueta");
    if (selProdEtiq && selProdEtiq.options.length === 0) {
        selProdEtiq.innerHTML = todosLosProductosAuditoria
            .map(p => `<option value="${p.id_producto}">${escaparHtml(p.sku)} · ${escaparHtml(p.nombre)}</option>`)
            .join("");
    }

    const selCupon = document.getElementById("selectCuponActivo");
    selCupon.innerHTML = catalogoCupones.map(c => {
        const detalle = c.tipo_descuento === "PROMO_2X1"
            ? "2x1 -> S/ 0.00"
            : (c.tipo_descuento === "MONTO_FIJO" ? `- S/ ${c.valor_descuento.toFixed(2)}` : `- ${c.valor_descuento}%`);
        return `<option value="${c.id_cupon}">${escaparHtml(c.codigo_cupon)} · ${escaparHtml(c.nombre_cupon)} (${detalle})</option>`;
    }).join("");

    const selMarca = document.getElementById("selectFiltroMarca");
    const marcas = Object.keys(arbolMarcasCatalogo);
    const previa = selMarca.value;
    selMarca.innerHTML = marcas.map(m => `<option value="${escaparHtml(m)}">${escaparHtml(m)}</option>`).join("");
    if (marcas.includes(previa)) selMarca.value = previa;

    actualizarSelectorTiposPorMarca();
    renderizarTablaGeneralAuditoriaPrecios();
}

function obtenerCuponSeleccionadoObjeto() {
    const idCupon = parseInt(document.getElementById("selectCuponActivo").value, 10);
    return catalogoCupones.find(c => c.id_cupon === idCupon) || null;
}

function esProductoElegibleParaCuponLocal(producto, cupon) {
    if (!cupon || cupon.tipo_descuento === "PROMO_2X1") return true;
    if (cupon.tipo_descuento === "MONTO_FIJO") return producto.precio_unitario > cupon.valor_descuento;
    return cupon.valor_descuento > 0 && cupon.valor_descuento < 100;
}

function actualizarElegibilidadProductosSegunCupon() {
    const cupon = obtenerCuponSeleccionadoObjeto();
    const banner = document.getElementById("infoReglaCuponSeleccionado");
    if (cupon) {
        banner.innerHTML = `<strong>${escaparHtml(cupon.codigo_cupon)}:</strong> ${escaparHtml(cupon.descripcion_accion)}`;
    }
    actualizarSelectorSKUsPorMarcaYTipo();
}

function actualizarSelectorTiposPorMarca() {
    const marca = document.getElementById("selectFiltroMarca").value;
    const tiposObj = arbolMarcasCatalogo[marca] || {};
    document.getElementById("selectFiltroTipo").innerHTML = Object.keys(tiposObj)
        .map(t => `<option value="${escaparHtml(t)}">${escaparHtml(t)} (${tiposObj[t].length} SKU)</option>`)
        .join("");
    actualizarElegibilidadProductosSegunCupon();
}

function actualizarSelectorSKUsPorMarcaYTipo() {
    const marca = document.getElementById("selectFiltroMarca").value;
    const tipo = document.getElementById("selectFiltroTipo").value;
    const cupon = obtenerCuponSeleccionadoObjeto();
    const lista = (arbolMarcasCatalogo[marca] && arbolMarcasCatalogo[marca][tipo]) || [];

    document.getElementById("selectSKUIndividual").innerHTML = lista.map(p => {
        const elegible = esProductoElegibleParaCuponLocal(p, cupon);
        const nota = !elegible
            ? ` 🚫 [No aplicable: S/ ${p.precio_unitario.toFixed(2)} ≤ S/ ${cupon.valor_descuento.toFixed(2)}]`
            : "";
        return `<option value="${p.id_producto}" ${!elegible ? "disabled" : ""}>${escaparHtml(p.sku)} · ${escaparHtml(p.nombre)} (S/ ${p.precio_unitario.toFixed(2)})${nota}</option>`;
    }).join("");
}

async function aplicarCuponSeleccionadoAlSKU() {
    const idProd = parseInt(document.getElementById("selectSKUIndividual").value, 10);
    const cupon = obtenerCuponSeleccionadoObjeto();
    const feedback = document.getElementById("mensajeResultadoCupon");
    if (!idProd || !cupon) return;

    const res = await fetch(`/api/v1/catalogo/productos/${idProd}/cupon`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id_cupon: cupon.id_cupon })
    });
    const data = await res.json();
    feedback.style.color = data.aplicado ? "#0d9488" : "#b91c1c";
    feedback.textContent = `${data.aplicado ? "✔ " : "⚠️ "}${data.mensaje}`;
    await cargarDatosAuditoriaYCupones();
}

async function quitarCuponDeSKUSeleccionado() {
    const idProd = parseInt(document.getElementById("selectSKUIndividual").value, 10);
    const feedback = document.getElementById("mensajeResultadoCupon");
    if (!idProd) return;

    const res = await fetch(`/api/v1/catalogo/productos/${idProd}/cupon`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id_cupon: null })
    });
    const data = await res.json();
    feedback.style.color = "#0284c7";
    feedback.textContent = `✔ ${data.mensaje}`;
    await cargarDatosAuditoriaYCupones();
}

function seleccionarProductoEnArbolDesdeTabla(idProducto, marca, categoria) {
    document.getElementById("selectFiltroMarca").value = marca;
    actualizarSelectorTiposPorMarca();
    document.getElementById("selectFiltroTipo").value = categoria;
    actualizarSelectorSKUsPorMarcaYTipo();
    document.getElementById("selectSKUIndividual").value = idProducto;
}

function renderizarTablaGeneralAuditoriaPrecios() {
    const contenedor = document.getElementById("contenedorTablaAuditoriaPrecios");
    const filas = todosLosProductosAuditoria.map(p => {
        const marcaJs = p.marca.replace(/'/g, "\\'");
        const catJs = p.categoria.replace(/'/g, "\\'");
        return `
        <tr>
            <td><code>${escaparHtml(p.sku)}</code></td>
            <td><strong>${escaparHtml(p.nombre)}</strong></td>
            <td><span class="brand-badge">${escaparHtml(p.marca)}</span> <small>${escaparHtml(p.categoria)}</small></td>
            <td style="text-align:center;">
                <span class="stock-badge ${p.stock_actual > 0 ? "stock-verde" : "stock-rojo"}">
                    ${p.stock_actual > 0 ? `${p.stock_actual} unid.` : "Agotado (0)"}
                </span>
            </td>
            <td>S/ ${p.precio_unitario.toFixed(2)}</td>
            <td>${p.precio_promocion !== null ? `<strong style="color:#0d9488;">S/ ${p.precio_promocion.toFixed(2)}</strong>` : '<span style="color:#94a3b8;">—</span>'}</td>
            <td>${p.codigo_cupon ? `<span class="tag-badge">🎟️ ${escaparHtml(p.codigo_cupon)}</span>` : '<span style="color:#94a3b8;">Ninguno</span>'}</td>
            <td style="text-align:right;"><strong style="color:#0284c7;">S/ ${p.precio_vigente_caja.toFixed(2)}</strong></td>
            <td style="text-align:center;">
                <button class="btn btn-sand" style="padding:0.35rem 0.65rem; font-size:0.78rem;"
                        onclick="seleccionarProductoEnArbolDesdeTabla(${p.id_producto}, '${marcaJs}', '${catJs}')">
                    🎯 Seleccionar
                </button>
            </td>
        </tr>`;
    }).join("");

    contenedor.innerHTML = `
        <table class="audit-prices-table">
            <thead>
                <tr>
                    <th>SKU Único</th>
                    <th>Producto</th>
                    <th>Marca / Categoría</th>
                    <th style="text-align:center;">Stock</th>
                    <th>Precio Actual</th>
                    <th>Precio Promo</th>
                    <th>Cupón</th>
                    <th style="text-align:right;">Cobro Caja</th>
                    <th style="text-align:center;">Acción</th>
                </tr>
            </thead>
            <tbody>${filas}</tbody>
        </table>`;
}

function abrirModalCrearCupon() {
    document.getElementById("inputCuponNombre").value = "";
    document.getElementById("inputCuponCodigo").value = "";
    document.getElementById("inputCuponDescripcion").value = "";
    document.getElementById("selectCuponTipo").value = "MONTO_FIJO";
    document.getElementById("inputCuponValor").value = "";
    document.getElementById("inputCuponValor").disabled = false;
    document.getElementById("modalCrearCupon").classList.remove("hidden");
}

function cerrarModalCrearCupon() {
    document.getElementById("modalCrearCupon").classList.add("hidden");
}

function ajustarInputValorSegunTipoCupon() {
    const tipo = document.getElementById("selectCuponTipo").value;
    const input = document.getElementById("inputCuponValor");
    input.disabled = tipo === "PROMO_2X1";
    if (tipo === "PROMO_2X1") {
        input.value = "100";
    } else if (input.value === "100") {
        input.value = "";
    }
}

async function guardarNuevoCuponModal() {
    const res = await fetch("/api/v1/catalogo/cupones", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            nombre_cupon: document.getElementById("inputCuponNombre").value.trim(),
            codigo_cupon: document.getElementById("inputCuponCodigo").value.trim(),
            descripcion_accion: document.getElementById("inputCuponDescripcion").value.trim(),
            tipo_descuento: document.getElementById("selectCuponTipo").value,
            valor_descuento: parseFloat(document.getElementById("inputCuponValor").value || "0")
        })
    });
    const data = await res.json();
    if (!data.creado) {
        mostrarNotificacion(`⚠️ ${data.mensaje}`, "error");
        return;
    }
    cerrarModalCrearCupon();
    await cargarDatosAuditoriaYCupones();
    document.getElementById("selectCuponActivo").value = data.cupon.id_cupon;
    actualizarElegibilidadProductosSegunCupon();
    mostrarNotificacion("✔ Cupón registrado exitosamente.", "ok");
}

/* --------------------------------------------------------------------------
 * Temporizador de inactividad y reportes de analítica
 * -------------------------------------------------------------------------- */

async function cargarConfigInactividadAdmin() {
    const res = await fetch("/api/v1/admin/inactividad");
    if (res.status !== 200) return;
    const cfg = await res.json();
    document.getElementById("inputSegInactividad").value = cfg.tiempo_inactividad_seg;
    document.getElementById("inputSegAlerta").value = cfg.tiempo_alerta_regresiva_seg;
}

async function guardarConfigInactividadUI() {
    const tiempo_inactividad_seg = parseInt(document.getElementById("inputSegInactividad").value || "60", 10);
    const tiempo_alerta_regresiva_seg = parseInt(document.getElementById("inputSegAlerta").value || "10", 10);
    const feedback = document.getElementById("feedbackInactividad");

    const res = await fetch("/api/v1/admin/inactividad", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tiempo_inactividad_seg, tiempo_alerta_regresiva_seg })
    });
    const data = await res.json();
    feedback.style.color = data.actualizado ? "#0d9488" : "#b91c1c";
    feedback.textContent = data.actualizado
        ? `✔ Temporizador guardado (${data.tiempo_inactividad_seg}s + ${data.tiempo_alerta_regresiva_seg}s alerta).`
        : `⚠️ ${data.mensaje}`;
}

async function cargarReportesAnaliticaAdmin() {
    const fIni = document.getElementById("filtroFechaIniReporte").value;
    const fFin = document.getElementById("filtroFechaFinReporte").value;
    const soloInsat = document.getElementById("chkSoloDemandaInsatisfecha").checked;

    const params = new URLSearchParams();
    if (fIni) params.append("fecha_inicio", fIni);
    if (fFin) params.append("fecha_fin", fFin);

    const paramsBusq = new URLSearchParams(params);
    paramsBusq.append("solo_insatisfecha", soloInsat ? "true" : "false");

    const [resBusq, resConv] = await Promise.all([
        fetch(`/api/v1/admin/reportes/busquedas?${paramsBusq.toString()}`),
        fetch(`/api/v1/admin/reportes/conversion-ia?${params.toString()}`)
    ]);

    const dataBusq = await resBusq.json();
    const dataConv = await resConv.json();

    document.getElementById("kpiTotalConsultasIA").textContent = dataConv.total_consultas_ia;
    document.getElementById("kpiConvertidosIA").textContent = dataConv.productos_convertidos_en_ticket;
    document.getElementById("kpiTasaConversionIA").textContent = `${dataConv.tasa_conversion_porcentaje}%`;

    const cont = document.getElementById("contenedorTablaReportesBusquedas");
    if (!dataBusq.ranking || dataBusq.ranking.length === 0) {
        cont.innerHTML = '<p class="empty-table-msg">No se encontraron registros para el criterio seleccionado.</p>';
        return;
    }

    const filas = dataBusq.ranking.map(r => `
        <tr>
            <td><span class="brand-badge">${escaparHtml(r.tipo_evento)}</span></td>
            <td><strong>${escaparHtml(r.termino_o_clase)}</strong></td>
            <td style="text-align:center;"><strong>${r.frecuencia}</strong></td>
            <td style="text-align:center;">
                ${r.eventos_insatisfechos > 0
                    ? `<span class="stock-badge stock-rojo">${r.eventos_insatisfechos} sin stock/coincidencia</span>`
                    : '<span class="stock-badge stock-verde">Atendido</span>'}
            </td>
        </tr>`).join("");

    cont.innerHTML = `
        <table class="audit-prices-table">
            <thead>
                <tr>
                    <th>Tipo de Evento</th>
                    <th>Término / Categoría / Clase Visual</th>
                    <th style="text-align:center;">Frecuencia</th>
                    <th style="text-align:center;">Estado de Demanda</th>
                </tr>
            </thead>
            <tbody>${filas}</tbody>
        </table>`;
}
