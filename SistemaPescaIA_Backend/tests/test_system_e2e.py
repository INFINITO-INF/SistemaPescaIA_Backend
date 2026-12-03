"""Pruebas de sistema extremo a extremo (E2E) sobre el monolito modular completo."""

import io
import pytest
from PIL import Image, ImageDraw


def _crear_captura_nitida() -> io.BytesIO:
    """Genera una imagen JPEG válida con contraste adecuado para flujos visuales E2E."""
    img = Image.new("RGB", (320, 240), color=(215, 232, 245))
    draw = ImageDraw.Draw(img)
    draw.rectangle([45, 60, 275, 180], fill=(18, 82, 132), outline=(235, 92, 24), width=5)
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    return buf


@pytest.mark.system
def test_cp_sis_01_flujo_compra_completo_busqueda_compatibilidad_qr_y_analitica(client):
    """
    CP-SIS-01 (Flujo Cliente Extremo a Extremo):
    1. Consulta salud y configuración pública del kiosco.
    2. Busca productos por texto, aplica filtros técnicos y abre ficha técnica + explicación IA.
    3. Inicia sesión de carrito, agrega caña + carrete + línea (incluyendo origen IA).
    4. Verifica compatibilidad técnica (equipo balanceado) y valida integridad de precios contra BD.
    5. Emite Ticket con Código QR y comprueba impacto en reportes de búsquedas y conversión IA.
    """
    # 1. Verificación inicial de salud y configuración pública sin exposición de credenciales
    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "OK"

    cfg_pub = client.get("/api/v1/admin/config-publica").get_json()
    assert "pin_administrador_hash" not in cfg_pub
    assert cfg_pub["nombre_tienda"] != ""

    # 2. Búsqueda textual, filtro técnico, ficha técnica y explicación IA
    res_busq = client.get("/api/v1/busqueda/texto?q=Shimano").get_json()
    assert res_busq["tuvo_resultados"] is True

    res_filtro = client.post(
        "/api/v1/busqueda/filtros",
        json={"marca": "Shimano", "potencia": "Media", "precio_max": 170},
    ).get_json()
    assert res_filtro["tuvo_resultados"] is True

    ficha = client.get("/api/v1/catalogo/productos/1/ficha").get_json()
    assert ficha["inventario"]["boton_agregar_habilitado"] is True

    explicacion = client.get("/api/v1/asesor/productos/1/explicacion").get_json()
    assert explicacion["nivel_detalle"] == "EXPLICACION_TECNICA_COMPLETA"

    # 3. Construcción del equipo en sesión temporal de carrito
    id_sesion = client.post("/api/v1/pedidos/sesion").get_json()["id_sesion"]
    assert client.post(
        f"/api/v1/pedidos/sesion/{id_sesion}/items",
        json={"id_producto": 1, "cantidad": 1, "origen_seleccion": "BUSQUEDA"},
    ).status_code == 200
    assert client.post(
        f"/api/v1/pedidos/sesion/{id_sesion}/items",
        json={"id_producto": 3, "cantidad": 1, "origen_seleccion": "IA_RECOMENDADOR"},
    ).status_code == 200
    assert client.post(
        f"/api/v1/pedidos/sesion/{id_sesion}/items",
        json={"id_producto": 5, "cantidad": 1, "origen_seleccion": "BUSQUEDA"},
    ).status_code == 200

    # 4. Validación de compatibilidad técnica e integridad de precios contra caja
    compat = client.post(
        "/api/v1/asesor/verificar-compatibilidad",
        json={"ids_productos": [1, 3, 5]},
    ).get_json()
    assert compat["compatible"] is True
    assert compat["indicador_color"] == "verde"

    verif_precios = client.post(
        "/api/v1/catalogo/precios/verificar-lista",
        json={
            "items": [
                {"id_producto": 1, "cantidad": 1, "precio_capturado": 145.00},
                {"id_producto": 3, "cantidad": 1, "precio_capturado": 165.00},
                {"id_producto": 5, "cantidad": 1, "precio_capturado": 95.00},
            ]
        },
    ).get_json()
    assert verif_precios["integridad_100_caja"] is True
    assert verif_precios["total_sincronizado"] == 389.90

    # 5. Emisión de ticket QR y validación en analítica administrativa
    res_ticket = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/ticket-qr")
    assert res_ticket.status_code == 201
    ticket = res_ticket.get_json()
    assert ticket["monto_total"] == 389.90
    assert ticket["qr_imagen_base64"].startswith("data:image/png;base64,")

    conversion = client.get("/api/v1/admin/reportes/conversion-ia").get_json()
    assert conversion["total_consultas_ia"] >= 1
    assert conversion["productos_convertidos_en_ticket"] >= 1


@pytest.mark.system
def test_cp_sis_02_flujo_vision_producto_agotado_alternativo_y_ticket(client):
    """
    CP-SIS-02 (Flujo Visión IA con Agotado -> Alternativo -> Carrito -> Ticket QR):
    1. Sube captura de un señuelo agotado (SEN-YOM-008) y recibe alternativos con stock > 0.
    2. Comprueba que intentar agregar el producto agotado sea rechazado por el carrito.
    3. Agrega el primer alternativo disponible con origen 'IA_VISION', valida tope de stock y emite QR.
    """
    res_vision = client.post(
        "/api/v1/busqueda/imagen",
        data={"imagen": (_crear_captura_nitida(), "senuelo_yozuri_mar.jpg")},
        content_type="multipart/form-data",
    ).get_json()

    assert res_vision["identificado"] is True
    assert res_vision["estado_stock_principal"] == "Agotado"
    assert len(res_vision["alternativos_disponibles"]) >= 1

    id_agotado = res_vision["coincidencias"][0]["id_producto"]
    alt = res_vision["alternativos_disponibles"][0]

    id_sesion = client.post("/api/v1/pedidos/sesion").get_json()["id_sesion"]

    # El producto agotado no puede ingresar al carrito
    res_rechazo = client.post(
        f"/api/v1/pedidos/sesion/{id_sesion}/items",
        json={"id_producto": id_agotado, "cantidad": 1, "origen_seleccion": "IA_VISION"},
    )
    assert res_rechazo.status_code == 400

    # El alternativo con stock sí ingresa y respeta el límite físico
    res_alt = client.post(
        f"/api/v1/pedidos/sesion/{id_sesion}/items",
        json={"id_producto": alt["id_producto"], "cantidad": 1, "origen_seleccion": "IA_VISION"},
    )
    assert res_alt.status_code == 200

    res_exceso = client.put(
        f"/api/v1/pedidos/sesion/{id_sesion}/items/{alt['id_producto']}",
        json={"cantidad": alt["stock_actual"] + 50},
    )
    assert res_exceso.status_code == 400
    assert res_exceso.get_json()["bloqueado_por_stock"] is True

    res_ticket = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/ticket-qr")
    assert res_ticket.status_code == 201
    assert res_ticket.get_json()["generado"] is True


@pytest.mark.system
def test_cp_sis_03_flujo_recomendacion_escenario_y_ciclo_inactividad(client):
    """
    CP-SIS-03 (Flujo Escenario IA + Ciclo Completo de Inactividad):
    1. Consulta escenarios dinámicos desde BD y solicita recomendación de equipo para Trucha.
    2. Agrega un artículo recomendado al carrito, dispara alerta por inactividad y la cancela.
    3. Al cumplirse el tiempo límite total, la sesión es purgada automáticamente.
    """
    escenarios = client.get("/api/v1/asesor/escenarios").get_json()
    assert "Trucha" in escenarios["especies"]

    rec = client.post(
        "/api/v1/asesor/recomendar-escenario",
        json={"especie": "Trucha", "entorno": "Agua dulce"},
    ).get_json()
    assert rec["disponibilidad_completa"] is False
    cana = rec["equipo_recomendado"]["caña"]
    assert cana is not None and cana["stock_actual"] > 0

    id_sesion = client.post("/api/v1/pedidos/sesion").get_json()["id_sesion"]
    client.post(
        f"/api/v1/pedidos/sesion/{id_sesion}/items",
        json={"id_producto": cana["id_producto"], "cantidad": 1, "origen_seleccion": "IA_RECOMENDADOR"},
    )

    alerta = client.post(
        f"/api/v1/pedidos/sesion/{id_sesion}/inactividad",
        json={"segundos_transcurridos": 60},
    ).get_json()
    assert alerta["estado"] == "ADVERTENCIA"

    ping = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/ping").get_json()
    assert ping["advertencia_cancelada"] is True
    assert ping["total_unidades"] == 1

    purga = client.post(
        f"/api/v1/pedidos/sesion/{id_sesion}/inactividad",
        json={"segundos_transcurridos": 70},
    ).get_json()
    assert purga["estado"] == "REINICIADA"
    assert client.get(f"/api/v1/pedidos/sesion/{id_sesion}").get_json()["lista_vacia"] is True


@pytest.mark.system
def test_cp_sis_04_flujo_operacion_administrativa_cupon_etiquetas_y_mantenimiento(client):
    """
    CP-SIS-04 (Flujo Administrativo Completo):
    1. Autentica al administrador mediante PIN validado contra hash SHA-256 en SQL Server.
    2. Evalúa regla de cupón modular sobre producto elegible y no elegible, restaurando estado final.
    3. Activa modo mantenimiento verificando bloqueo HTTP 503 en módulos públicos y reactiva servicio.
    """
    assert client.post("/api/v1/admin/autenticar", json={"pin": "0000"}).status_code == 401
    assert client.post("/api/v1/admin/autenticar", json={"pin": "1234"}).status_code == 200

    # Cupón ID 4 (CUPON-100: S/ 100 fijo) debe rechazar Producto 11 (S/ 100.00) y aceptar Producto 3 (S/ 165.00)
    try:
        rechazado = client.put("/api/v1/catalogo/productos/11/cupon", json={"id_cupon": 4})
        assert rechazado.status_code == 400
        assert rechazado.get_json()["aplicado"] is False

        aplicado = client.put("/api/v1/catalogo/productos/3/cupon", json={"id_cupon": 4})
        assert aplicado.status_code == 200
        assert aplicado.get_json()["precio_promocion"] == 65.00

        precio_vivo = client.get("/api/v1/catalogo/productos/3/precio").get_json()
        assert precio_vivo["precio_vigente_caja"] == 65.00
    finally:
        client.put("/api/v1/catalogo/productos/3/cupon", json={"id_cupon": None})

    # Modo mantenimiento: bloqueo global en rutas públicas y restablecimiento controlado
    try:
        assert client.post("/api/v1/admin/mantenimiento", json={"activar": True, "pin": "1234"}).status_code == 200
        assert client.get("/api/v1/busqueda/texto?q=Shimano").status_code == 503
        assert client.get("/api/v1/asesor/productos/1/explicacion").status_code == 503
        assert client.post("/api/v1/pedidos/sesion").status_code == 503
        assert client.get("/health").get_json()["status"] == "MAINTENANCE"

        assert client.post("/api/v1/admin/mantenimiento", json={"activar": False, "pin": "1234"}).status_code == 200
        assert client.get("/health").get_json()["status"] == "OK"
    finally:
        client.post("/api/v1/admin/mantenimiento", json={"activar": False, "pin": "1234"})

