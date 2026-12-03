"""Pruebas de aceptación funcionales: US006-US008, US013-US016, US018 y US019 (CA015-CA020, CA031-CA039, CA042-CA045)."""

from datetime import datetime
import pytest


# =============================================================================
# PRUEBAS DE ACEPTACIÓN - ASESORÍA IA Y CARRITO INICIAL (CA015-CA020, CA031-CA032)
# =============================================================================

@pytest.mark.acceptance
def test_ca015_y_ca016_listado_alternativos_con_stock_y_comparativa(client):
    """
    CA015 y CA016: Muestra exactamente hasta 4 productos alternativos con stock > 0
    (excluyendo agotados) y resalta diferencias clave frente al producto consultado.
    """
    res = client.get("/api/v1/asesor/productos/3/similares")
    data = res.get_json()
    assert res.status_code == 200
    assert data["total_alternativos"] == 4
    assert all(a["stock_actual"] > 0 for a in data["alternativos"])
    assert "etiqueta_precio" in data["alternativos"][0]["comparativa_vs_original"]


@pytest.mark.acceptance
def test_ca017_recomendacion_equipo_por_escenario_y_especie(client):
    """CA017: Recomienda conjunto de caña, carrete, línea y señuelo con stock para Corvina en Mar - Orilla."""
    res = client.post("/api/v1/asesor/recomendar-escenario", json={"especie": "Corvina", "entorno": "Mar - Orilla"})
    data = res.get_json()
    assert res.status_code == 200
    assert data["disponibilidad_completa"] is True
    for componente in ("caña", "carrete", "linea", "senuelo"):
        assert data["equipo_recomendado"][componente]["stock_actual"] > 0


@pytest.mark.acceptance
def test_ca018_escenario_con_disponibilidad_parcial_sugiere_alternativa(client):
    """CA018: Para Trucha (Ultraligera), al estar agotado el carrete ultraligero, sugiere alternativa cercana."""
    res = client.post("/api/v1/asesor/recomendar-escenario", json={"especie": "Trucha", "entorno": "Agua dulce"})
    data = res.get_json()
    assert res.status_code == 200
    assert data["disponibilidad_completa"] is False
    assert len(data["componentes_cubiertos_con_alternativa"]) >= 1
    assert data["equipo_recomendado"]["carrete"]["tipo_asignacion"] == "ALTERNATIVA_POR_STOCK_PARCIAL"


@pytest.mark.acceptance
def test_ca019_validacion_equipo_tecnicamente_compatible(client):
    """CA019: Caña 10-20 lb (ID 1) + Carrete 4000 (ID 3) + Línea 15 lb (ID 5) -> Equipo Compatible."""
    res = client.post("/api/v1/asesor/verificar-compatibilidad", json={"ids_productos": [1, 3, 5]})
    data = res.get_json()
    assert res.status_code == 200
    assert data["compatible"] is True
    assert data["estado_leyenda"] == "Equipo Compatible y Balanceado"
    assert data["indicador_color"] == "verde"


@pytest.mark.acceptance
def test_ca020_alerta_por_incompatibilidad_tecnica(client):
    """CA020: Caña Ultraligera 2-6 lb (ID 2) + Línea Pesada 50 lb (ID 6) -> Alerta y sugerencia de ajuste."""
    res = client.post("/api/v1/asesor/verificar-compatibilidad", json={"ids_productos": [2, 6]})
    data = res.get_json()
    assert res.status_code == 200
    assert data["compatible"] is False
    assert data["indicador_color"] == "rojo"
    assert len(data["conflictos"]) >= 1
    assert len(data["sugerencias_ajuste"]) >= 1


@pytest.mark.acceptance
def test_ca031_y_ca032_agregar_producto_e_incrementar_repetido_sin_duplicar(client):
    """CA031 y CA032: Agrega artículo con stock e incrementa en +1 al repetir el mismo producto sin duplicar línea."""
    id_sesion = client.post("/api/v1/pedidos/sesion").get_json()["id_sesion"]
    res1 = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/items", json={"id_producto": 3, "cantidad": 1})
    res2 = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/items", json={"id_producto": 3, "cantidad": 1})
    data2 = res2.get_json()

    assert res1.status_code == 200
    assert res2.status_code == 200
    assert data2["cantidad_lineas"] == 1
    assert data2["items"][0]["cantidad"] == 2
    assert data2["subtotal_acumulado"] == 330.00


# =============================================================================
# PRUEBAS DE ACEPTACIÓN - EDICIÓN, TICKET QR, INACTIVIDAD Y ANALÍTICA
# =============================================================================

@pytest.mark.acceptance
def test_ca033_y_ca034_ajuste_cantidad_tope_stock_y_eliminacion(client):
    """CA033 y CA034: Permite ajustar dentro del stock, bloquea al superarlo y permite eliminar ítems."""
    id_sesion = client.post("/api/v1/pedidos/sesion").get_json()["id_sesion"]
    client.post(f"/api/v1/pedidos/sesion/{id_sesion}/items", json={"id_producto": 2, "cantidad": 1})

    res_ok = client.put(f"/api/v1/pedidos/sesion/{id_sesion}/items/2", json={"cantidad": 3})
    assert res_ok.status_code == 200
    assert res_ok.get_json()["subtotal_acumulado"] == 330.00

    res_tope = client.put(f"/api/v1/pedidos/sesion/{id_sesion}/items/2", json={"cantidad": 99})
    assert res_tope.status_code == 400
    assert res_tope.get_json()["mensaje"] == "Cantidad máxima disponible alcanzada"

    res_del = client.delete(f"/api/v1/pedidos/sesion/{id_sesion}/items/2")
    assert res_del.status_code == 200
    assert res_del.get_json()["lista_vacia"] is True


@pytest.mark.acceptance
def test_ca035_y_ca036_generacion_ticket_qr_y_validacion_lista_vacia(client):
    """CA035 y CA036: Impide emitir QR con lista vacía y genera código único + QR con trazabilidad IA."""
    id_sesion = client.post("/api/v1/pedidos/sesion").get_json()["id_sesion"]

    res_vacio = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/ticket-qr")
    assert res_vacio.status_code == 400
    assert res_vacio.get_json()["mensaje"] == "Tu lista de selección está vacía"

    client.post(
        f"/api/v1/pedidos/sesion/{id_sesion}/items",
        json={"id_producto": 1, "cantidad": 1, "origen_seleccion": "IA_VISION"},
    )
    res_qr = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/ticket-qr")
    data_qr = res_qr.get_json()
    assert res_qr.status_code == 201
    assert data_qr["generado"] is True
    assert data_qr["codigo_ticket"].startswith(f"TCK-{datetime.now().year}-")
    assert data_qr["qr_imagen_base64"].startswith("data:image/png;base64,")


@pytest.mark.acceptance
def test_ca037_ca038_ca039_inactividad_advertencia_cancelacion_y_purga(client):
    """CA037, CA038 y CA039: Aviso '¿Sigues ahí?' a los 60 s, cancelación por ping y purga total a los 70 s."""
    id_sesion = client.post("/api/v1/pedidos/sesion").get_json()["id_sesion"]
    client.post(f"/api/v1/pedidos/sesion/{id_sesion}/items", json={"id_producto": 5, "cantidad": 1})

    res_aviso = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/inactividad", json={"segundos_transcurridos": 60})
    assert res_aviso.get_json()["estado"] == "ADVERTENCIA"
    assert res_aviso.get_json()["titulo_alerta"] == "¿Sigues ahí?"
    assert res_aviso.get_json()["conteo_regresivo_seg"] == 10

    res_ping = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/ping")
    assert res_ping.get_json()["advertencia_cancelada"] is True
    assert res_ping.get_json()["total_unidades"] == 1

    res_purga = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/inactividad", json={"segundos_transcurridos": 70})
    assert res_purga.get_json()["estado"] == "REINICIADA"
    assert res_purga.get_json()["sesion_purgada"] is True
    assert client.get(f"/api/v1/pedidos/sesion/{id_sesion}").get_json()["lista_vacia"] is True


@pytest.mark.acceptance
def test_ca042_y_ca043_reportes_busquedas_y_demanda_insatisfecha(client):
    """CA042 y CA043: Consulta ranking general de búsquedas y filtro de demanda insatisfecha."""
    res_general = client.get("/api/v1/admin/reportes/busquedas")
    res_insat = client.get("/api/v1/admin/reportes/busquedas?solo_insatisfecha=true")

    assert res_general.status_code == 200
    assert res_general.get_json()["total_registros"] >= 1
    assert res_insat.status_code == 200
    assert res_insat.get_json()["filtro_demanda_insatisfecha"] is True
    assert all(r["eventos_insatisfechos"] >= 1 for r in res_insat.get_json()["ranking"])


@pytest.mark.acceptance
def test_ca044_y_ca045_trazabilidad_y_tasa_conversion_ia(client):
    """CA044 y CA045: Calcula total de consultas IA, ítems convertidos en ticket y porcentaje de conversión."""
    res = client.get("/api/v1/admin/reportes/conversion-ia")
    data = res.get_json()
    assert res.status_code == 200
    assert data["total_consultas_ia"] >= 1
    assert data["productos_convertidos_en_ticket"] >= 1
    assert 0.0 <= data["tasa_conversion_porcentaje"] <= 100.0
