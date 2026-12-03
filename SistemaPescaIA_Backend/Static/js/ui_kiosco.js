/**
 * Controlador principal de la interfaz pública del Kiosco Inteligente de Pesca.
 * Gestiona búsqueda textual, categorías, filtros técnicos, visión IA, asesoría,
 * carrito temporal, emisión de tickets QR y control de inactividad.
 */

let productosEnPantalla = [];
let catalogoGlobalEtiquetas = [];
let categoriasPrincipalesCache = [];
let escenariosPescaCache = [];
let idSesionCarrito = null;
let itemsCarritoActual = [];

let segInactividadConfig = 60;
let segAlertaConfig = 10;
let segundosSinActividad = 0;
let alertaInactividadActiva = false;

document.addEventListener("DOMContentLoaded", async () => {
    await cargarConfiguracionPublicaKiosco();
    await verificarSaludBackend();
    await recargarCatalogoGlobalEtiquetas();
    await cargarCategoriasIniciales();
    await cargarOpcionesFiltrosTecnicos();
    await cargarEscenariosAsesorIA();
    await inicializarSesionCarrito();
    await iniciarMonitorInactividadKiosco();
});

/* --------------------------------------------------------------------------
 * Configuración pública, salud del servicio y mantenimiento
 * -------------------------------------------------------------------------- */

async function cargarConfiguracionPublicaKiosco() {
    try {
        const res = await fetch("/api/v1/admin/config-publica");
        if (res.status !== 200) return;
        const cfg = await res.json();

        const anio = new Date().getFullYear();
        const nombreTienda = cfg.nombre_tienda || "Tienda de Pesca";

        const headerEl = document.getElementById("nombreTiendaHeader");
        const footerEl = document.getElementById("nombreTiendaFooter");
        const dirEl = document.getElementById("direccionTiendaFooter");
        const telEl = document.getElementById("telefonoTiendaFooter");
        const termEl = document.getElementById("nombreTerminalFooter");
        const copyEl = document.getElementById("copyrightFooter");

        if (headerEl) headerEl.textContent = nombreTienda;
        if (footerEl) footerEl.textContent = nombreTienda;
        if (dirEl && cfg.direccion_tienda) dirEl.textContent = `📍 ${cfg.direccion_tienda}`;
        if (telEl && cfg.telefono_tienda) telEl.textContent = `📞 Central: ${cfg.telefono_tienda}`;
        if (termEl && cfg.nombre_terminal) termEl.textContent = cfg.nombre_terminal;
        if (copyEl) copyEl.textContent = `© ${anio} ${nombreTienda} · Sistema Inteligente de Ayuda para Tienda de Pesca.`;

        actualizarOverlayMantenimiento(cfg.modo_mantenimiento, cfg.mensaje_mantenimiento);
    } catch {
        // Mantiene valores institucionales por defecto si la carga inicial falla
    }
}

function actualizarOverlayMantenimiento(activo, mensaje) {
    const overlay = document.getElementById("overlayMantenimiento");
    if (!overlay) return;
    if (activo) {
        document.getElementById("textoBloqueoMantenimiento").textContent =
            mensaje || "Sistema en actualización, consulte en mostrador";
        overlay.classList.remove("hidden");
    } else {
        overlay.classList.add("hidden");
    }
}

async function verificarBloqueoMantenimientoInicial() {
    const res = await fetch("/api/v1/admin/mantenimiento");
    const data = await res.json();
    actualizarOverlayMantenimiento(data.modo_mantenimiento, data.mensaje_mantenimiento);
}

async function verificarSaludBackend() {
    const el = document.getElementById("estadoSaludBackend");
    if (!el) return;
    try {
        const res = await fetch("/health");
        const data = await res.json();
        el.textContent = data.modo_mantenimiento
            ? "En mantenimiento"
            : `Operativo (v${data.version})`;
    } catch {
        el.textContent = "Sin conexión";
    }
}

async function desbloquearDesdeOverlay() {
    const pin = document.getElementById("inputPinDesbloqueoOverlay").value;
    const err = document.getElementById("errorDesbloqueoOverlay");
    const res = await fetch("/api/v1/admin/mantenimiento", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ activar: false, pin })
    });
    const data = await res.json();
    if (!data.autorizado) {
        err.textContent = data.mensaje;
        return;
    }
    err.textContent = "";
    document.getElementById("inputPinDesbloqueoOverlay").value = "";
    await verificarBloqueoMantenimientoInicial();
    await regresarPaginaInicial();
}

/* --------------------------------------------------------------------------
 * Acceso al panel administrativo protegido por PIN
 * -------------------------------------------------------------------------- */

function solicitarAccesoAdministrador() {
    if (sessionStorage.getItem("admin_pin_sesion")) {
        window.location.href = "/admin";
        return;
    }
    document.getElementById("inputPinAccesoAdmin").value = "";
    document.getElementById("mensajeErrorPinAdmin").textContent = "";
    document.getElementById("modalPinAdmin").classList.remove("hidden");
    setTimeout(() => document.getElementById("inputPinAccesoAdmin").focus(), 100);
}

function cerrarModalPinAdmin() {
    document.getElementById("modalPinAdmin").classList.add("hidden");
}

async function verificarPinYEntrarAdmin() {
    const pin = document.getElementById("inputPinAccesoAdmin").value;
    const errorEl = document.getElementById("mensajeErrorPinAdmin");

    const res = await fetch("/api/v1/admin/autenticar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ pin })
    });
    const data = await res.json();

    if (!data.autorizado) {
        errorEl.textContent = `⚠️ ${data.mensaje}`;
        return;
    }

    sessionStorage.setItem("admin_pin_sesion", pin);
    window.location.href = "/admin";
}

/* --------------------------------------------------------------------------
 * Retorno a pantalla inicial y navegación de categorías
 * -------------------------------------------------------------------------- */

async function cargarCategoriasIniciales() {
    await cargarCategoriasPrincipales();
    if (categoriasPrincipalesCache.length > 0) {
        const primera = categoriasPrincipalesCache[0];
        await cargarCategoriasPrincipales(primera.id_categoria);
        await ejecutarBusquedaPorCategoria(primera.id_categoria, primera.nombre, true);
    }
}

async function regresarPaginaInicial() {
    await fetch("/api/v1/busqueda/limpiar", { method: "POST" });
    await fetch("/api/v1/busqueda/categorias/volver", { method: "POST" });

    document.getElementById("inputBusqueda").value = "";
    document.getElementById("chkSoloDisponibles").checked = false;
    document.getElementById("selectOrdenCatalogo").value = "relevancia";
    document.getElementById("listaAutocompletado").classList.add("hidden");
    document.getElementById("alertaSinResultados").classList.add("hidden");
    document.getElementById("contenedorSubcategorias").classList.add("hidden");
    document.getElementById("btnVolverCategorias").classList.add("hidden");

    await cargarCategoriasIniciales();
    window.scrollTo({ top: 0, behavior: "smooth" });
}

function crearBotonCategoriaHTML(cat, seleccionada) {
    const icono = obtenerIconoCategoria(cat);
    const nombreSeguro = escaparHtml(cat.nombre);
    const descSegura = escaparHtml(cat.descripcion || "");
    const nombreJs = cat.nombre.replace(/'/g, "\\'");
    return `
        <button class="cat-tile ${seleccionada ? "selected" : ""}"
                onclick="ejecutarBusquedaPorCategoria(${cat.id_categoria}, '${nombreJs}')">
            <span class="cat-icon">${icono}</span>
            <div>
                <strong>${nombreSeguro}</strong>
                <span>${descSegura}</span>
            </div>
        </button>`;
}

async function cargarCategoriasPrincipales(idActiva = null) {
    const res = await fetch("/api/v1/busqueda/categorias");
    if (res.status !== 200) return;
    const data = await res.json();
    const categorias = data.categorias_principales || [];
    categoriasPrincipalesCache = categorias;

    document.getElementById("contenedorCategorias").innerHTML = categorias
        .map(c => crearBotonCategoriaHTML(c, idActiva === c.id_categoria))
        .join("");

    document.getElementById("menuDesplegableCategorias").innerHTML = categorias
        .map(c => {
            const nombreJs = c.nombre.replace(/'/g, "\\'");
            return `<a href="javascript:void(0)" onclick="ejecutarBusquedaPorCategoria(${c.id_categoria}, '${nombreJs}')">
                        ${obtenerIconoCategoria(c)} ${escaparHtml(c.nombre)}
                    </a>`;
        })
        .join("");

    const footerCats = document.getElementById("listaCategoriasFooter");
    if (footerCats) {
        footerCats.innerHTML = categorias
            .map(c => {
                const nombreJs = c.nombre.replace(/'/g, "\\'");
                return `<li onclick="ejecutarBusquedaPorCategoria(${c.id_categoria}, '${nombreJs}')">▸ ${escaparHtml(c.nombre)}</li>`;
            })
            .join("");
    }
}

async function ejecutarBusquedaPorCategoria(idCategoria, nombreCategoria, esInicio = false) {
    const res = await fetch(`/api/v1/busqueda/categorias/${idCategoria}/productos`);
    if (res.status === 503) return verificarBloqueoMantenimientoInicial();
    const data = await res.json();

    document.getElementById("alertaSinResultados").classList.add("hidden");
    document.getElementById("tituloResultados").textContent = `📂 Equipos en: ${nombreCategoria}`;
    if (!esInicio) document.getElementById("btnVolverCategorias").classList.remove("hidden");

    const esCategoriaPrincipal = categoriasPrincipalesCache.some(c => c.id_categoria === idCategoria);
    if (esCategoriaPrincipal) {
        await cargarCategoriasPrincipales(idCategoria);
    }

    const subBar = document.getElementById("contenedorSubcategorias");
    if (data.subcategorias_disponibles && data.subcategorias_disponibles.length > 0) {
        subBar.innerHTML = "<strong>🌊 Filtrar por subcategoría:</strong>" +
            data.subcategorias_disponibles.map(sub => {
                const nombreJs = sub.nombre.replace(/'/g, "\\'");
                return `
                    <button class="btn btn-outline-teal" onclick="ejecutarBusquedaPorCategoria(${sub.id_categoria}, '${nombreJs}')">
                        ${obtenerIconoCategoria(sub)} ${escaparHtml(sub.nombre)}
                    </button>`;
            }).join("");
        subBar.classList.remove("hidden");
    } else if (esCategoriaPrincipal) {
        subBar.classList.add("hidden");
    }

    productosEnPantalla = data.productos || [];
    aplicarOrdenYFiltroLocal();
}

async function volverMenuCategoriasUI() {
    await fetch("/api/v1/busqueda/categorias/volver", { method: "POST" });
    document.getElementById("contenedorSubcategorias").classList.add("hidden");
    document.getElementById("btnVolverCategorias").classList.add("hidden");
    await cargarCategoriasIniciales();
}

/* --------------------------------------------------------------------------
 * Etiquetas rápidas, autocompletado y búsqueda textual
 * -------------------------------------------------------------------------- */

async function recargarCatalogoGlobalEtiquetas() {
    const resEtiq = await fetch("/api/v1/catalogo/etiquetas");
    if (resEtiq.status !== 200) return;
    const dataEtiq = await resEtiq.json();
    catalogoGlobalEtiquetas = dataEtiq.etiquetas || [];

    const menuEtiq = document.getElementById("menuDesplegableEtiquetas");
    if (menuEtiq) {
        menuEtiq.innerHTML = catalogoGlobalEtiquetas.map(e => {
            const nombreJs = e.nombre_etiqueta.replace(/'/g, "\\'");
            return `
                <a href="javascript:void(0)" onclick="buscarTerminoRapido('${nombreJs}')">
                    🏷️ ${escaparHtml(e.nombre_etiqueta)} <small style="color:#64748b;">(${escaparHtml(e.tipo_etiqueta)})</small>
                </a>`;
        }).join("");
    }

    const barraHero = document.getElementById("barraEtiquetasRapidasHero");
    if (barraHero) {
        barraHero.innerHTML = "<span>🏷️ Etiquetas técnicas:</span>" +
            catalogoGlobalEtiquetas.map(e => {
                const nombreJs = e.nombre_etiqueta.replace(/'/g, "\\'");
                return `<button onclick="buscarTerminoRapido('${nombreJs}')">${escaparHtml(e.nombre_etiqueta)}</button>`;
            }).join("");
    }
}

async function manejarAutocompletado(texto) {
    const lista = document.getElementById("listaAutocompletado");
    const q = texto.trim();
    if (q.length < 3) {
        lista.classList.add("hidden");
        return;
    }
    const res = await fetch(`/api/v1/busqueda/autocompletar?q=${encodeURIComponent(q)}`);
    if (res.status === 503) return verificarBloqueoMantenimientoInicial();
    const data = await res.json();

    if (!data.Autocompletado_activo || data.sugerencias.length === 0) {
        lista.classList.add("hidden");
        return;
    }
    lista.innerHTML = data.sugerencias
        .map(item => `<li onclick="seleccionarSugerencia('${item.replace(/'/g, "\\'")}')">${escaparHtml(item)}</li>`)
        .join("");
    lista.classList.remove("hidden");
}

function seleccionarSugerencia(texto) {
    const limpio = texto.replace(/^Etiqueta:\s*/i, "").trim();
    document.getElementById("inputBusqueda").value = limpio;
    document.getElementById("listaAutocompletado").classList.add("hidden");
    ejecutarBusquedaTexto();
}

function buscarTerminoRapido(termino) {
    document.getElementById("inputBusqueda").value = termino;
    ejecutarBusquedaTexto();
}

async function ejecutarBusquedaTexto() {
    const q = document.getElementById("inputBusqueda").value.replace(/^Etiqueta:\s*/i, "").trim();
    document.getElementById("listaAutocompletado").classList.add("hidden");
    if (!q) return limpiarBusquedaUI();

    const res = await fetch(`/api/v1/busqueda/texto?q=${encodeURIComponent(q)}`);
    if (res.status === 503) return verificarBloqueoMantenimientoInicial();
    const data = await res.json();

    document.getElementById("tituloResultados").textContent = `🔎 Resultados para: "${data.termino_buscado}"`;
    document.getElementById("btnVolverCategorias").classList.remove("hidden");
    document.getElementById("contenedorSubcategorias").classList.add("hidden");

    if (!data.tuvo_resultados) {
        productosEnPantalla = [];
        document.getElementById("grillaProductos").innerHTML = "";
        document.getElementById("contadorResultados").textContent = "0 artículos";
        document.getElementById("alertaSinResultados").classList.remove("hidden");
        document.getElementById("categoriasSugeridasSinResultados").innerHTML = data.categorias_sugeridas
            .map(c => crearBotonCategoriaHTML(c, false))
            .join("");
        return;
    }

    document.getElementById("alertaSinResultados").classList.add("hidden");
    productosEnPantalla = data.resultados;
    aplicarOrdenYFiltroLocal();
}

async function limpiarBusquedaUI() {
    await regresarPaginaInicial();
}

/* --------------------------------------------------------------------------
 * Filtros técnicos multi-atributo
 * -------------------------------------------------------------------------- */

function togglePanelFiltrosTecnicos() {
    const panel = document.getElementById("panelFiltrosTecnicos");
    const flecha = document.getElementById("flechaFiltros");
    const oculto = panel.classList.contains("hidden");
    if (oculto) {
        panel.classList.remove("hidden");
        flecha.textContent = "▴";
    } else {
        panel.classList.add("hidden");
        flecha.textContent = "▾";
    }
}

async function cargarOpcionesFiltrosTecnicos() {
    const res = await fetch("/api/v1/busqueda/filtros/opciones");
    if (res.status !== 200) return;
    const data = await res.json();

    document.getElementById("filtroMarca").innerHTML = '<option value="">Todas las marcas</option>' +
        (data.marcas || []).map(m => `<option value="${escaparHtml(m)}">${escaparHtml(m)}</option>`).join("");
    document.getElementById("filtroPotencia").innerHTML = '<option value="">Toda potencia</option>' +
        (data.potencias || []).map(p => `<option value="${escaparHtml(p)}">${escaparHtml(p)}</option>`).join("");
}

async function ejecutarFiltrosTecnicosUI() {
    const payload = {
        termino: document.getElementById("inputBusqueda").value.trim(),
        marca: document.getElementById("filtroMarca").value,
        potencia: document.getElementById("filtroPotencia").value,
        resistencia_min_lb: document.getElementById("filtroResistenciaMin").value,
        peso_max_gr: document.getElementById("filtroPesoMax").value,
        precio_max: document.getElementById("filtroPrecioMax").value
    };

    const res = await fetch("/api/v1/busqueda/filtros", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
    });
    if (res.status === 503) return verificarBloqueoMantenimientoInicial();

    const data = await res.json();
    document.getElementById("tituloResultados").textContent = "🎛️ Resultados con Filtros Técnicos";

    if (!data.tuvo_resultados) {
        productosEnPantalla = [];
        document.getElementById("grillaProductos").innerHTML = `
            <div class="no-results-box" style="grid-column:1/-1;">
                <h3>${escaparHtml(data.mensaje)}</h3>
                <button class="btn btn-ocean" style="margin-top:0.8rem;" onclick="restablecerFiltrosTecnicosUI()">
                    🔄 Restablecer Filtros
                </button>
            </div>`;
        document.getElementById("contadorResultados").textContent = "0 artículos";
        return;
    }

    document.getElementById("alertaSinResultados").classList.add("hidden");
    productosEnPantalla = data.resultados;
    aplicarOrdenYFiltroLocal();
}

function restablecerFiltrosTecnicosUI() {
    document.getElementById("filtroMarca").value = "";
    document.getElementById("filtroPotencia").value = "";
    document.getElementById("filtroResistenciaMin").value = "";
    document.getElementById("filtroPesoMax").value = "";
    document.getElementById("filtroPrecioMax").value = "";
    regresarPaginaInicial();
}

/* --------------------------------------------------------------------------
 * Ordenamiento y renderizado del catálogo
 * -------------------------------------------------------------------------- */

function aplicarOrdenYFiltroLocal() {
    const soloDisponibles = document.getElementById("chkSoloDisponibles").checked;
    const criterioOrden = document.getElementById("selectOrdenCatalogo").value;
    let lista = [...productosEnPantalla];

    if (soloDisponibles) lista = lista.filter(p => p.stock_actual > 0);

    lista.sort((a, b) => {
        const precioA = a.precio_vigente !== undefined ? a.precio_vigente : a.precio;
        const precioB = b.precio_vigente !== undefined ? b.precio_vigente : b.precio;
        if (criterioOrden === "precio_asc") return precioA - precioB;
        if (criterioOrden === "precio_desc") return precioB - precioA;
        if (criterioOrden === "stock_desc") return b.stock_actual - a.stock_actual;
        if (criterioOrden === "nombre_asc") return a.nombre.localeCompare(b.nombre);
        return 0;
    });

    renderizarProductos(lista);
}

function renderizarProductos(productos) {
    const grilla = document.getElementById("grillaProductos");
    document.getElementById("contadorResultados").textContent = `${productos.length} artículo(s)`;

    if (productos.length === 0) {
        grilla.innerHTML = '<p style="color:#64748b; padding:1rem 0;">No hay artículos disponibles en esta vista.</p>';
        return;
    }

    grilla.innerHTML = productos.map(p => {
        const precioVigente = (p.precio_vigente !== undefined ? p.precio_vigente : p.precio).toFixed(2);
        const tienePromo = p.en_promocion && p.precio_regular !== undefined;
        const disponible = p.stock_actual > 0;
        const urlImg = p.url_imagen || "/static/img/default_no_image.jpg";
        const catInfo = categoriasPrincipalesCache.find(c => c.id_categoria === p.id_categoria);
        const iconoCat = obtenerIconoCategoria(catInfo);

        return `
            <article class="product-item-card">
                <div>
                    <div class="product-thumb-container" onclick="abrirFichaTecnica(${p.id_producto})" style="cursor:pointer;">
                        <img src="${escaparHtml(urlImg)}" alt="${escaparHtml(p.nombre)}"
                             onerror="this.style.display='none'; this.nextElementSibling.classList.remove('hidden');">
                        <div class="thumb-fallback hidden">
                            <span style="font-size:2.2rem;">${iconoCat}</span>
                            <strong>${escaparHtml(p.marca)}</strong>
                        </div>
                    </div>
                    <div class="product-card-top">
                        <span class="brand-badge">${escaparHtml(p.marca)}</span>
                        <span class="sku-code">SKU: ${escaparHtml(p.sku)}</span>
                    </div>
                    <h3 class="product-title">${escaparHtml(p.nombre)}</h3>
                    <span class="stock-badge ${disponible ? "stock-verde" : "stock-rojo"}">
                        ${disponible ? `● Disponible en tienda (${p.stock_actual} unid.)` : "● Agotado"}
                    </span>
                </div>
                <div>
                    <div class="product-price-row">
                        <span style="font-size:0.8rem; color:#64748b;">Precio caja:</span>
                        <div>
                            ${tienePromo ? `<span class="price-old-strike">S/ ${p.precio_regular.toFixed(2)}</span>` : ""}
                            <span class="price-value">S/ ${precioVigente}</span>
                        </div>
                    </div>
                    <div class="card-actions">
                        <button class="btn btn-sand" onclick="abrirFichaTecnica(${p.id_producto})">📋 Ver Ficha</button>
                        <button class="btn btn-ocean" ${!disponible ? "disabled" : ""}
                                onclick="agregarProductoAlCarritoUI(${p.id_producto}, 'BUSQUEDA')">
                            ${disponible ? "➕ Agregar" : "🚫 Agotado"}
                        </button>
                    </div>
                </div>
            </article>`;
    }).join("");
}

/* --------------------------------------------------------------------------
 * Ficha técnica, galería de imágenes, explicación IA y alternativos
 * -------------------------------------------------------------------------- */

function cambiarImagenPrincipalModal(urlImagen) {
    const img = document.getElementById("imgPrincipalModalFicha");
    if (img) {
        img.style.display = "";
        img.src = urlImagen;
    }
}

async function abrirFichaTecnica(idProducto) {
    const res = await fetch(`/api/v1/catalogo/productos/${idProducto}/ficha`);
    if (res.status !== 200) return;
    const f = await res.json();

    document.getElementById("modalCategoriaBadge").textContent = `${f.marca} · ${f.categoria}`;
    document.getElementById("modalTituloProducto").textContent = f.nombre;

    const imgPrincipal = f.galeria_imagenes[0];
    const leyendaDefault = imgPrincipal.es_default
        ? `<p style="font-size:0.82rem; color:#64748b; text-align:center; margin-top:-0.5rem; margin-bottom:0.8rem;">${escaparHtml(imgPrincipal.leyenda || "Imagen referencial no disponible")}</p>`
        : "";

    const miniaturasHTML = f.galeria_imagenes.length > 1
        ? `<div class="modal-gallery-thumbs">
               ${f.galeria_imagenes.map(img => `
                   <img src="${escaparHtml(img.url_imagen)}" alt="${escaparHtml(f.nombre)}"
                        onclick="cambiarImagenPrincipalModal('${img.url_imagen.replace(/'/g, "\\'")}')"
                        onerror="this.style.display='none';">
               `).join("")}
           </div>`
        : "";

    const etiquetasHTML = f.etiquetas && f.etiquetas.length > 0
        ? f.etiquetas.map(e => {
            const nombreJs = e.nombre_etiqueta.replace(/'/g, "\\'");
            return `<span class="tag-badge" style="cursor:pointer;" onclick="cerrarModalFicha(); buscarTerminoRapido('${nombreJs}')">🏷️ ${escaparHtml(e.nombre_etiqueta)}</span>`;
        }).join("")
        : '<span style="color:#64748b; font-size:0.85rem;">Sin etiquetas asociadas</span>';

    document.getElementById("modalCuerpoProducto").innerHTML = `
        <div class="modal-image-showcase">
            <img id="imgPrincipalModalFicha" src="${escaparHtml(imgPrincipal.url_imagen)}" alt="${escaparHtml(f.nombre)}"
                 onerror="this.style.display='none'; this.nextElementSibling.classList.remove('hidden');">
            <div class="thumb-fallback hidden" style="padding:1.5rem;">
                <span style="font-size:3rem;">🎣</span>
                <strong>${escaparHtml(f.marca)} - ${escaparHtml(f.categoria)}</strong>
                <small>Imagen referencial no disponible</small>
            </div>
        </div>
        ${leyendaDefault}
        ${miniaturasHTML}
        <p style="margin-bottom:0.85rem; line-height:1.5;">${escaparHtml(f.descripcion_tecnica)}</p>
        <div style="margin-bottom:1rem;">
            <div class="action-buttons-row" style="margin-bottom:0.85rem;">
                <button class="btn btn-ocean" onclick="solicitarExplicacionIA(${f.id_producto})">
                    🤖 Explicación Técnica / ¿Para qué sirve?
                </button>
                <button class="btn btn-outline-teal" onclick="cargarProductosSimilaresUI(${f.id_producto})">
                    🔄 Ver Similares / Alternativos
                </button>
                <button class="btn btn-sand" ${f.inventario.stock_actual <= 0 ? "disabled" : ""}
                        onclick="agregarProductoAlCarritoUI(${f.id_producto}, 'BUSQUEDA')">
                    ➕ Agregar a Mi Lista
                </button>
            </div>
            <div id="contenedorExplicacionIA"></div>
            <div id="contenedorSimilaresIA"></div>
        </div>
        <table class="specs-grid-table">
            <tr><th>Código SKU</th><td><code>${escaparHtml(f.sku)}</code></td></tr>
            <tr><th>Disponibilidad</th><td><strong>${escaparHtml(f.inventario.leyenda)}</strong> (${f.inventario.stock_actual} unid.)</td></tr>
            <tr><th>Resistencia de Línea</th><td>${f.especificaciones.resistencia_min_lb ?? "-"} a ${f.especificaciones.resistencia_max_lb ?? "-"} lb</td></tr>
            <tr><th>Peso / Potencia</th><td>${f.especificaciones.peso_gr ?? "-"} g · ${escaparHtml(f.especificaciones.potencia ?? "Estándar")}</td></tr>
            <tr><th>Acción / Entorno</th><td>${escaparHtml(f.especificaciones.accion ?? "Estándar")} · ${escaparHtml(f.especificaciones.entorno_recomendado ?? "General")}</td></tr>
        </table>
        <div class="tags-cloud" style="margin-top:0.85rem;">${etiquetasHTML}</div>
    `;
    document.getElementById("modalFicha").classList.remove("hidden");
}

function cerrarModalFicha() {
    document.getElementById("modalFicha").classList.add("hidden");
}

async function solicitarExplicacionIA(idProducto) {
    const cont = document.getElementById("contenedorExplicacionIA");
    const res = await fetch(`/api/v1/asesor/productos/${idProducto}/explicacion`);
    if (res.status === 503) return verificarBloqueoMantenimientoInicial();
    const data = await res.json();

    cont.innerHTML = `
        <div class="coupon-rule-banner" style="margin-top:0.75rem;">
            <strong>🤖 Asesor Técnico IA (${escaparHtml(data.modalidad_recomendada)}):</strong>
            <p style="margin:0.4rem 0; color:#0f172a;">${escaparHtml(data.resumen_legible)}</p>
            <ul style="margin-left:1.2rem; font-size:0.84rem;">
                ${(data.ventajas_clave || []).map(v => `<li>${escaparHtml(v)}</li>`).join("")}
            </ul>
        </div>`;
}

async function cargarProductosSimilaresUI(idProducto) {
    const cont = document.getElementById("contenedorSimilaresIA");
    const res = await fetch(`/api/v1/asesor/productos/${idProducto}/similares`);
    if (res.status === 503) return verificarBloqueoMantenimientoInicial();
    const data = await res.json();

    if (!data.alternativos || data.alternativos.length === 0) {
        cont.innerHTML = '<p style="color:#64748b; margin-top:0.6rem;">No hay otros productos disponibles en esta categoría.</p>';
        return;
    }

    const tarjetas = data.alternativos.map(a => `
        <div class="alt-card">
            <strong>${escaparHtml(a.nombre)}</strong>
            <div style="color:#475569; margin:0.25rem 0;">
                ${escaparHtml(a.marca)} · Stock: <strong>${a.stock_actual}</strong> · Similitud: <strong>${a.porcentaje_similitud}%</strong>
            </div>
            <div style="margin-bottom:0.45rem;">
                <strong style="color:#0284c7;">S/ ${a.precio_vigente.toFixed(2)}</strong>
                <small style="display:block; color:#0f766e;">${escaparHtml(a.comparativa_vs_original.etiqueta_precio)}</small>
            </div>
            <button class="btn btn-ocean" style="width:100%; padding:0.4rem; font-size:0.8rem;"
                    onclick="agregarProductoAlCarritoUI(${a.id_producto}, 'IA_RECOMENDADOR')">
                ➕ Agregar Alternativo
            </button>
        </div>`).join("");

    cont.innerHTML = `
        <div style="margin-top:0.85rem;">
            <strong style="color:#0b2540;">🔄 Alternativos Disponibles en Stock (Comparativa):</strong>
            <p style="font-size:0.84rem; color:#475569; margin-top:0.2rem;">${escaparHtml(data.analisis_comparativo_ia)}</p>
            <div class="alt-compare-grid">${tarjetas}</div>
        </div>`;
}

/* --------------------------------------------------------------------------
 * Reconocimiento visual por imagen (Visión IA)
 * -------------------------------------------------------------------------- */

function abrirModalVisionIA() {
    document.getElementById("resultadoVisionIA").innerHTML = "";
    document.getElementById("inputArchivoVisionIA").value = "";
    document.getElementById("modalVisionIA").classList.remove("hidden");
}

function cerrarModalVisionIA() {
    document.getElementById("modalVisionIA").classList.add("hidden");
}

async function procesarImagenVisionIA() {
    const input = document.getElementById("inputArchivoVisionIA");
    const box = document.getElementById("resultadoVisionIA");
    if (!input.files || !input.files[0]) {
        box.innerHTML = '<p style="color:#b91c1c;">⚠️ Selecciona primero una imagen.</p>';
        return;
    }

    const formData = new FormData();
    formData.append("imagen", input.files[0]);
    const res = await fetch("/api/v1/busqueda/imagen", { method: "POST", body: formData });
    if (res.status === 503) {
        cerrarModalVisionIA();
        return verificarBloqueoMantenimientoInicial();
    }
    const data = await res.json();

    if (!data.identificado) {
        box.innerHTML = `
            <div class="stock-badge stock-rojo">⚠️ Confianza: ${data.confianza}% (Mínimo ${data.umbral_requerido}%)</div>
            <p style="margin-top:0.5rem;"><strong>${escaparHtml(data.mensaje)}</strong></p>
            ${data.accion_sugerida ? `<p style="font-size:0.86rem; color:#475569; margin-top:0.25rem;">${escaparHtml(data.accion_sugerida)}</p>` : ""}`;
        return;
    }

    const principal = data.coincidencias[0];
    const bloqueAlternativos = (data.alternativos_disponibles || []).length > 0
        ? `
            <div style="margin-top:0.9rem;">
                <strong style="color:#0b2540;">🔄 Alternativos Disponibles en Tienda:</strong>
                <div class="alt-compare-grid">
                    ${data.alternativos_disponibles.map(alt => `
                        <div class="alt-card">
                            <strong>${escaparHtml(alt.nombre)}</strong>
                            <div style="color:#475569; margin:0.2rem 0;">
                                ${escaparHtml(alt.marca)} · Stock: <strong>${alt.stock_actual}</strong>
                            </div>
                            <strong style="color:#0284c7;">S/ ${alt.precio_vigente.toFixed(2)}</strong>
                            <button class="btn btn-ocean" style="width:100%; margin-top:0.45rem; padding:0.4rem; font-size:0.8rem;"
                                    onclick="agregarProductoAlCarritoUI(${alt.id_producto}, 'IA_VISION')">
                                ➕ Agregar Alternativo
                            </button>
                        </div>`).join("")}
                </div>
            </div>`
        : "";

    box.innerHTML = `
        <div class="coupon-rule-banner">
            <strong>✅ Coincidencia detectada:</strong> ${escaparHtml(data.mensaje)} · <strong>Confianza:</strong> ${data.confianza}%
        </div>
        <div style="margin-top:0.75rem; padding:0.85rem; border:1px solid #dbe3ec; border-radius:10px;">
            <strong>${escaparHtml(principal.nombre)}</strong> (<code>${escaparHtml(principal.sku)}</code>) ·
            <span class="stock-badge ${principal.stock_actual > 0 ? "stock-verde" : "stock-rojo"}">
                ${escaparHtml(principal.estado_stock)} (${principal.stock_actual} unid.)
            </span><br>
            <button class="btn btn-outline-teal" style="margin-top:0.65rem;" ${principal.stock_actual <= 0 ? "disabled" : ""}
                    onclick="agregarProductoAlCarritoUI(${principal.id_producto}, 'IA_VISION')">
                ➕ Agregar a Mi Lista
            </button>
            <button class="btn btn-ocean" style="margin-top:0.65rem;"
                    onclick="cerrarModalVisionIA(); abrirFichaTecnica(${principal.id_producto})">
                📋 Ver Ficha
            </button>
        </div>
        ${bloqueAlternativos}`;
}

/* --------------------------------------------------------------------------
 * Recomendador por especie y entorno (cargado desde base de datos)
 * -------------------------------------------------------------------------- */

async function cargarEscenariosAsesorIA() {
    const res = await fetch("/api/v1/asesor/escenarios");
    if (res.status !== 200) return;
    const data = await res.json();
    escenariosPescaCache = data.escenarios || [];

    const selEspecie = document.getElementById("selectEspecieIA");
    const selEntorno = document.getElementById("selectEntornoIA");

    if (selEspecie && (data.especies || []).length > 0) {
        selEspecie.innerHTML = data.especies
            .map(esp => `<option value="${escaparHtml(esp)}">${escaparHtml(esp)}</option>`)
            .join("");
    }
    if (selEntorno && (data.entornos || []).length > 0) {
        selEntorno.innerHTML = data.entornos
            .map(ent => `<option value="${escaparHtml(ent)}">${escaparHtml(ent)}</option>`)
            .join("");
    }
}

function abrirModalAsesorEscenario() {
    document.getElementById("resultadoAsesorEscenario").innerHTML = "";
    document.getElementById("modalAsesorEscenario").classList.remove("hidden");
}

function cerrarModalAsesorEscenario() {
    document.getElementById("modalAsesorEscenario").classList.add("hidden");
}

async function consultarRecomendacionEscenarioUI() {
    const especie = document.getElementById("selectEspecieIA").value;
    const entorno = document.getElementById("selectEntornoIA").value;
    const cont = document.getElementById("resultadoAsesorEscenario");

    const res = await fetch("/api/v1/asesor/recomendar-escenario", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ especie, entorno })
    });
    if (res.status === 503) {
        cerrarModalAsesorEscenario();
        return verificarBloqueoMantenimientoInicial();
    }
    const data = await res.json();

    const avisoParcial = !data.disponibilidad_completa
        ? `<div class="stock-badge stock-rojo" style="margin-bottom:0.75rem;">
               ⚠️ Disponibilidad parcial: se sugirió la alternativa más cercana en stock para ${escaparHtml(data.componentes_cubiertos_con_alternativa.join(", "))}.
           </div>`
        : `<div class="stock-badge stock-verde" style="margin-bottom:0.75rem;">
               ✅ Equipo completo ideal disponible en tienda.
           </div>`;

    const roles = [
        ["caña", "🎣 Caña"],
        ["carrete", "⚙️ Carrete"],
        ["linea", "🧵 Línea"],
        ["senuelo", "🐟 Señuelo"]
    ];

    const tarjetasEquipo = roles.map(([clave, titulo]) => {
        const item = data.equipo_recomendado[clave];
        if (!item) {
            return `<div class="scenario-item-card"><strong>${titulo}</strong><small>Sin existencias en tienda</small></div>`;
        }
        return `
            <div class="scenario-item-card">
                <div>
                    <span class="brand-badge">${titulo}</span>
                    <strong style="display:block; margin-top:0.35rem; font-size:0.9rem;">${escaparHtml(item.nombre)}</strong>
                    <small style="color:#475569; display:block; margin-top:0.2rem;">${escaparHtml(item.nota)}</small>
                </div>
                <div>
                    <strong style="color:#0284c7;">S/ ${item.precio_vigente.toFixed(2)}</strong> ·
                    <small>Stock: ${item.stock_actual}</small>
                    <button class="btn btn-ocean" style="width:100%; margin-top:0.45rem; padding:0.45rem; font-size:0.8rem;"
                            onclick="agregarProductoAlCarritoUI(${item.id_producto}, 'IA_RECOMENDADOR')">
                        ➕ Agregar a Mi Lista
                    </button>
                </div>
            </div>`;
    }).join("");

    cont.innerHTML = `
        ${avisoParcial}
        <div class="coupon-rule-banner">
            <strong>🤖 Recomendación IA (${escaparHtml(data.perfil_tecnico_sugerido.potencia)} · ${escaparHtml(data.perfil_tecnico_sugerido.resistencia_rango_lb)}):</strong>
            <p style="margin-top:0.35rem; color:#0f172a;">${escaparHtml(data.recomendacion_ia)}</p>
        </div>
        <div class="scenario-grid">${tarjetasEquipo}</div>`;
}

/* --------------------------------------------------------------------------
 * Lista de selección temporal, compatibilidad técnica y Ticket QR
 * -------------------------------------------------------------------------- */

async function inicializarSesionCarrito() {
    const guardada = sessionStorage.getItem("kiosco_id_sesion");
    if (guardada) {
        const res = await fetch(`/api/v1/pedidos/sesion/${guardada}`);
        if (res.status === 200) {
            idSesionCarrito = guardada;
            actualizarVistaCarritoDesdeResumen(await res.json());
            return;
        }
    }
    const resNueva = await fetch("/api/v1/pedidos/sesion", { method: "POST" });
    if (resNueva.status === 201) {
        const data = await resNueva.json();
        idSesionCarrito = data.id_sesion;
        sessionStorage.setItem("kiosco_id_sesion", idSesionCarrito);
        actualizarVistaCarritoDesdeResumen(data);
    }
}

async function agregarProductoAlCarritoUI(idProducto, origenSeleccion = "BUSQUEDA") {
    if (!idSesionCarrito) await inicializarSesionCarrito();
    const res = await fetch(`/api/v1/pedidos/sesion/${idSesionCarrito}/items`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id_producto: idProducto, cantidad: 1, origen_seleccion: origenSeleccion })
    });
    if (res.status === 503) return verificarBloqueoMantenimientoInicial();
    const data = await res.json();

    if (!data.agregado) {
        mostrarNotificacion(`⚠️ ${data.mensaje}`, "error");
        return;
    }
    actualizarVistaCarritoDesdeResumen(data);
    mostrarNotificacion("✔ Producto agregado a tu lista temporal.", "ok");
    const btnCarrito = document.getElementById("btnAbrirCarrito");
    btnCarrito.style.transform = "scale(1.08)";
    setTimeout(() => (btnCarrito.style.transform = ""), 220);
}

async function abrirModalCarrito() {
    if (!idSesionCarrito) await inicializarSesionCarrito();
    const res = await fetch(`/api/v1/pedidos/sesion/${idSesionCarrito}`);
    if (res.status === 200) actualizarVistaCarritoDesdeResumen(await res.json());

    document.getElementById("alertaCarritoStock").classList.add("hidden");
    document.getElementById("contenedorResultadoCompatibilidad").innerHTML = "";
    document.getElementById("contenedorTicketQR").innerHTML = "";
    document.getElementById("modalCarrito").classList.remove("hidden");
}

function cerrarModalCarrito() {
    document.getElementById("modalCarrito").classList.add("hidden");
}

function actualizarVistaCarritoDesdeResumen(resumen) {
    itemsCarritoActual = resumen.items || [];
    document.getElementById("contadorCarritoHeader").textContent = resumen.total_unidades || 0;
    document.getElementById("montoTotalCarrito").textContent = `S/ ${(resumen.subtotal_acumulado || 0).toFixed(2)}`;
    document.getElementById("btnGenerarTicketQR").disabled = !resumen.boton_generar_qr_habilitado;

    const cont = document.getElementById("contenedorItemsCarrito");
    if (!cont) return;

    if (resumen.lista_vacia) {
        cont.innerHTML = '<p class="empty-table-msg">🛒 Tu lista de selección está vacía. Agrega productos desde el catálogo o el Asesor IA.</p>';
        return;
    }

    cont.innerHTML = itemsCarritoActual.map(item => `
        <div class="cart-item-row">
            <div>
                <strong>${escaparHtml(item.nombre)}</strong>
                <div style="font-size:0.8rem; color:#475569;">
                    SKU: <code>${escaparHtml(item.sku)}</code> · Precio: S/ ${item.precio_unitario_vigente.toFixed(2)} · Stock máx: ${item.stock_actual_bd}
                    ${item.origen_seleccion !== "BUSQUEDA" ? `<span class="tag-badge" style="margin-left:0.4rem;">🤖 ${escaparHtml(etiquetaOrigenSeleccion(item.origen_seleccion))}</span>` : ""}
                </div>
            </div>
            <div style="display:flex; align-items:center; gap:0.85rem;">
                <div class="qty-controls">
                    <button class="qty-btn" onclick="cambiarCantidadCarritoUI(${item.id_producto}, ${item.cantidad - 1})">−</button>
                    <strong>${item.cantidad}</strong>
                    <button class="qty-btn" onclick="cambiarCantidadCarritoUI(${item.id_producto}, ${item.cantidad + 1})">+</button>
                </div>
                <strong style="min-width:80px; text-align:right; color:#0284c7;">S/ ${item.subtotal_linea.toFixed(2)}</strong>
                <button class="btn btn-sand" style="padding:0.35rem 0.65rem;" onclick="eliminarItemCarritoUI(${item.id_producto})" aria-label="Eliminar artículo">🗑️</button>
            </div>
        </div>`).join("");
}

async function cambiarCantidadCarritoUI(idProducto, nuevaCantidad) {
    const alerta = document.getElementById("alertaCarritoStock");
    alerta.classList.add("hidden");

    const res = await fetch(`/api/v1/pedidos/sesion/${idSesionCarrito}/items/${idProducto}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ cantidad: nuevaCantidad })
    });
    const data = await res.json();
    if (data.bloqueado_por_stock) {
        alerta.textContent = `⚠️ ${data.mensaje} (Stock físico en tienda: ${data.stock_maximo} unidades).`;
        alerta.classList.remove("hidden");
    }
    actualizarVistaCarritoDesdeResumen(data);
}

async function eliminarItemCarritoUI(idProducto) {
    const res = await fetch(`/api/v1/pedidos/sesion/${idSesionCarrito}/items/${idProducto}`, { method: "DELETE" });
    actualizarVistaCarritoDesdeResumen(await res.json());
}

async function verificarCompatibilidadCarritoUI() {
    const cont = document.getElementById("contenedorResultadoCompatibilidad");
    const ids = itemsCarritoActual.map(i => i.id_producto);
    const res = await fetch("/api/v1/asesor/verificar-compatibilidad", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ids_productos: ids })
    });
    const data = await res.json();

    const clase = data.compatible ? "compat-banner-ok" : "compat-banner-error";
    const conflictosHTML = (data.conflictos || []).length > 0
        ? `<ul style="margin:0.45rem 0 0 1.2rem; font-size:0.86rem;">${data.conflictos.map(c => `<li>${escaparHtml(c)}</li>`).join("")}</ul>`
        : "";

    cont.innerHTML = `
        <div class="${clase}">
            <strong>${data.compatible ? "✅" : "⚠️"} ${escaparHtml(data.estado_leyenda)}</strong>
            <p style="margin-top:0.35rem; font-size:0.88rem;">${escaparHtml(data.diagnostico_ia)}</p>
            ${conflictosHTML}
        </div>`;
}

async function generarTicketQRUI() {
    const cont = document.getElementById("contenedorTicketQR");
    const res = await fetch(`/api/v1/pedidos/sesion/${idSesionCarrito}/ticket-qr`, { method: "POST" });
    const data = await res.json();

    if (!data.generado) {
        cont.innerHTML = `<p style="color:#b91c1c; margin-top:0.75rem;">⚠️ ${escaparHtml(data.mensaje)}</p>`;
        return;
    }

    cont.innerHTML = `
        <div class="qr-ticket-card">
            <span class="stock-badge stock-verde">✅ TICKET GENERADO PARA CAJA</span>
            <h3 style="margin-top:0.5rem; color:#0b2540;">Código: <code>${escaparHtml(data.codigo_ticket)}</code></h3>
            <img src="${data.qr_imagen_base64}" alt="Código QR Pedido ${escaparHtml(data.codigo_ticket)}">
            <p style="font-size:0.9rem;"><strong>Total a pagar en caja: S/ ${data.monto_total.toFixed(2)}</strong></p>
            <small style="color:#475569;">Presenta este código QR o identificador en mostrador para el despacho inmediato.</small>
        </div>`;

    sessionStorage.removeItem("kiosco_id_sesion");
    idSesionCarrito = null;
    await inicializarSesionCarrito();
}

/* --------------------------------------------------------------------------
 * Monitor de inactividad y reinicio automático de sesión
 * -------------------------------------------------------------------------- */

async function iniciarMonitorInactividadKiosco() {
    try {
        const res = await fetch("/api/v1/admin/inactividad");
        if (res.status === 200) {
            const cfg = await res.json();
            segInactividadConfig = cfg.tiempo_inactividad_seg || 60;
            segAlertaConfig = cfg.tiempo_alerta_regresiva_seg || 10;
        }
    } catch {
        // Mantiene valores por defecto ante error de red
    }

    const reiniciarContadorLocal = () => {
        if (!alertaInactividadActiva) segundosSinActividad = 0;
    };
    ["click", "keydown", "touchstart", "mousemove"].forEach(ev =>
        document.addEventListener(ev, reiniciarContadorLocal, { passive: true })
    );

    setInterval(async () => {
        const hayActividadPendiente =
            itemsCarritoActual.length > 0 || document.getElementById("inputBusqueda").value.trim() !== "";
        if (!hayActividadPendiente) {
            segundosSinActividad = 0;
            return;
        }

        segundosSinActividad += 1;

        if (segundosSinActividad >= segInactividadConfig && !alertaInactividadActiva) {
            alertaInactividadActiva = true;
            document.getElementById("contadorRegresivoInactividad").textContent = segAlertaConfig;
            document.getElementById("modalInactividad").classList.remove("hidden");
        } else if (alertaInactividadActiva) {
            const restante = (segInactividadConfig + segAlertaConfig) - segundosSinActividad;
            document.getElementById("contadorRegresivoInactividad").textContent = Math.max(0, restante);

            if (restante <= 0) {
                alertaInactividadActiva = false;
                document.getElementById("modalInactividad").classList.add("hidden");
                if (idSesionCarrito) {
                    await fetch(`/api/v1/pedidos/sesion/${idSesionCarrito}/inactividad`, {
                        method: "POST",
                        headers: { "Content-Type": "application/json" },
                        body: JSON.stringify({ segundos_transcurridos: segInactividadConfig + segAlertaConfig })
                    });
                }
                sessionStorage.removeItem("kiosco_id_sesion");
                idSesionCarrito = null;
                segundosSinActividad = 0;
                cerrarModalCarrito();
                await inicializarSesionCarrito();
                await regresarPaginaInicial();
            }
        }
    }, 1000);
}

async function continuarComprandoCancelarInactividad() {
    alertaInactividadActiva = false;
    segundosSinActividad = 0;
    document.getElementById("modalInactividad").classList.add("hidden");
    if (idSesionCarrito) {
        await fetch(`/api/v1/pedidos/sesion/${idSesionCarrito}/ping`, { method: "POST" });
    }
}
