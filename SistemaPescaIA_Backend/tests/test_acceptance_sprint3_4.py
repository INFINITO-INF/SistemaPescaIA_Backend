import pytest

# =========================================================================
# SPRINT 3: US006 (CA015-CA016), US007 (CA017-CA018), US008 (CA019-CA020), US013 (CA031-CA032)
# =========================================================================

@pytest.mark.acceptance
def test_ca015_y_ca016_listado_alternativos_con_stock_y_comparativa(client):
    """CA015 & CA016: Muestra hasta 4 productos similares con stock > 0 resaltando diferencias clave."""
    res = client.get("/api/v1/asesor/productos/3/similares")
    data = res.get_json()
    assert res.status_code == 200
    assert 1 <= data["total_alternativos"] <= 4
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
    """CA018: Para Trucha (Ultraligera), al no haber carrete/línea ultraligera en stock, sugiere alternativa cercana."""
    res = client.post("/api/v1/asesor/recomendar-escenario", json={"especie": "Trucha", "entorno": "Agua dulce"})
    data = res.get_json()
    assert res.status_code == 200
    assert data["disponibilidad_completa"] is False
    assert len(data["componentes_cubiertos_con_alternativa"]) >= 1
    assert data["equipo_recomendado"]["carrete"]["tipo_asignacion"] == "ALTERNATIVA_POR_STOCK_PARCIAL"

@pytest.mark.acceptance
def test_ca019_validacion_equipo_tecnicamente_compatible(client):
    """CA019: Caña Shimano 10-20 lb (ID 1) + Carrete 4000 (ID 3) + Línea 15 lb (ID 5) -> Compatible."""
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
    """CA031 & CA032: Agrega producto disponible e incrementa +1 si se vuelve a agregar el mismo SKU."""
    id_sesion = client.post("/api/v1/pedidos/sesion").get_json()["id_sesion"]
    res1 = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/items", json={"id_producto": 3, "cantidad": 1})
    res2 = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/items", json={"id_producto": 3, "cantidad": 1})
    data2 = res2.get_json()

    assert res1.status_code == 200
    assert res2.status_code == 200
    assert data2["cantidad_lineas"] == 1  # No duplicó el renglón
    assert data2["items"][0]["cantidad"] == 2
    assert data2["subtotal_acumulado"] == 330.00  # 2 * 165.00

# =========================================================================
# SPRINT 4: US014 (CA033-CA034), US015 (CA035-CA036), US016 (CA037-CA039),
#           US018 (CA042-CA043) y US019 (CA044-CA045)
# =========================================================================

@pytest.mark.acceptance
def test_ca033_y_ca034_ajuste_cantidad_tope_stock_y_eliminacion(client):
    """CA033 & CA034: Permite ajustar dentro del stock, bloquea al superarlo y permite eliminar ítem."""
    id_sesion = client.post("/api/v1/pedidos/sesion").get_json()["id_sesion"]
    client.post(f"/api/v1/pedidos/sesion/{id_sesion}/items", json={"id_producto": 2, "cantidad": 1})  # Stock=5

    # Ajuste válido dentro del stock (CA033)
    res_ok = client.put(f"/api/v1/pedidos/sesion/{id_sesion}/items/2", json={"cantidad": 3})
    assert res_ok.status_code == 200
    assert res_ok.get_json()["subtotal_acumulado"] == 330.00  # 3 * 110.00

    # Intento por encima del stock físico (CA034)
    res_tope = client.put(f"/api/v1/pedidos/sesion/{id_sesion}/items/2", json={"cantidad": 99})
    assert res_tope.status_code == 400
    assert res_tope.get_json()["mensaje"] == "Cantidad máxima disponible alcanzada"

    # Eliminación del ítem (CA034)
    res_del = client.delete(f"/api/v1/pedidos/sesion/{id_sesion}/items/2")
    assert res_del.status_code == 200
    assert res_del.get_json()["lista_vacia"] is True

@pytest.mark.acceptance
def test_ca035_y_ca036_generacion_ticket_qr_y_validacion_lista_vacia(client):
    """CA035 & CA036: Impide generar QR con lista vacía y emite código único + QR al tener ítems."""
    id_sesion = client.post("/api/v1/pedidos/sesion").get_json()["id_sesion"]

    # CA036: Lista vacía
    res_vacio = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/ticket-qr")
    assert res_vacio.status_code == 400
    assert res_vacio.get_json()["mensaje"] == "Tu lista de selección está vacía"

    # CA035: Con producto proveniente de IA (también prueba trazabilidad CA044)
    client.post(
        f"/api/v1/pedidos/sesion/{id_sesion}/items",
        json={"id_producto": 1, "cantidad": 1, "origen_seleccion": "IA_VISION"},
    )
    res_qr = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/ticket-qr")
    data_qr = res_qr.get_json()
    assert res_qr.status_code == 201
    assert data_qr["generado"] is True
    assert data_qr["codigo_ticket"].startswith("TCK-2026-")
    assert data_qr["qr_imagen_base64"].startswith("data:image/png;base64,")

@pytest.mark.acceptance
def test_ca037_ca038_ca039_inactividad_advertencia_cancelacion_y_purga(client):
    """CA037, CA038 & CA039: Aviso '¿Sigues ahí?' tras 60s, cancelación con ping y purga total tras 70s."""
    id_sesion = client.post("/api/v1/pedidos/sesion").get_json()["id_sesion"]
    client.post(f"/api/v1/pedidos/sesion/{id_sesion}/items", json={"id_producto": 5, "cantidad": 1})

    # CA037: Detección a los 60 segundos -> Aviso con 10s de conteo regresivo
    res_aviso = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/inactividad", json={"segundos_simulados": 60})
    assert res_aviso.get_json()["estado"] == "ADVERTENCIA"
    assert res_aviso.get_json()["titulo_alerta"] == "¿Sigues ahí?"
    assert res_aviso.get_json()["conteo_regresivo_seg"] == 10

    # CA039: Cliente presiona "Continuar comprando" (ping) -> Conserva su lista intacta
    res_ping = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/ping")
    assert res_ping.get_json()["advertencia_cancelada"] is True
    assert res_ping.get_json()["total_unidades"] == 1

    # CA038: Conteo llega a cero (70s sin respuesta) -> Purga lista y reinicia
    res_purga = client.post(f"/api/v1/pedidos/sesion/{id_sesion}/inactividad", json={"segundos_simulados": 70})
    assert res_purga.get_json()["estado"] == "REINICIADA"
    assert res_purga.get_json()["sesion_purgada"] is True
    assert client.get(f"/api/v1/pedidos/sesion/{id_sesion}").get_json()["lista_vacia"] is True

@pytest.mark.acceptance
def test_ca042_y_ca043_reportes_busquedas_y_demanda_insatisfecha(client):
    """CA042 & CA043: Consulta ranking general de búsquedas y filtro de demanda insatisfecha (sin stock/resultados)."""
    res_general = client.get("/api/v1/admin/reportes/busquedas")
    res_insat = client.get("/api/v1/admin/reportes/busquedas?solo_insatisfecha=true")

    assert res_general.status_code == 200
    assert res_general.get_json()["total_registros"] >= 1
    assert res_insat.status_code == 200
    assert res_insat.get_json()["filtro_demanda_insatisfecha"] is True
    assert all(r["eventos_insatisfechos"] >= 1 for r in res_insat.get_json()["ranking"])

@pytest.mark.acceptance
def test_ca044_y_ca045_trazabilidad_y_tasa_conversion_ia(client):
    """CA044 & CA045: Calcula total de consultas IA, ítems convertidos en ticket y porcentaje de conversión."""
    res = client.get("/api/v1/admin/reportes/conversion-ia")
    data = res.get_json()
    assert res.status_code == 200
    assert data["total_consultas_ia"] >= 1
    assert data["productos_convertidos_en_ticket"] >= 1
    assert 0.0 <= data["tasa_conversion_porcentaje"] <= 100.0
