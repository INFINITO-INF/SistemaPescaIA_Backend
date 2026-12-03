"""Casos de prueba unitarios y de integración: Asesoría IA, Compatibilidad y Tickets QR."""

import pytest
from config.ai_client import GenericAIClient
from config.prompts import AIPromptTemplates
from modules.asesor_ia.service_asesor import AsesorIAService
from modules.pedidos_tickets.service_carrito import PedidosTicketsService


# =============================================================================
# 1. CASOS DE PRUEBA UNITARIOS (Asesor IA, Similitud, Compatibilidad y QR)
# =============================================================================

@pytest.mark.unit
def test_cp_unit_s3_01_prompt_generico_y_cliente_ia_fallback():
    """CP-UNIT-S3-01 (US005): Valida construcción del prompt y ejecución segura en modo motor local."""
    prompt = AIPromptTemplates.prompt_explicacion_producto({"nombre": "Caña Shimano FX", "potencia": "Media"})
    cliente = GenericAIClient(api_key="")
    res = cliente.generar_respuesta_texto(prompt, "Resumen técnico generado localmente.")
    assert "Caña Shimano FX" in res["prompt_preparado"]
    assert res["modo_ia"] == "MOTOR_LOCAL"
    assert res["texto_generado"] == "Resumen técnico generado localmente."


@pytest.mark.unit
def test_cp_unit_s3_02_reglas_compatibilidad_compatible_vs_incompatible():
    """CP-UNIT-S3-02 (US008): Valida matemáticamente intersección de rangos de resistencia en libras."""
    equipo_ok = [
        {"nombre": "Caña 10-20 lb", "resistencia_min_lb": 10.0, "resistencia_max_lb": 20.0, "potencia": "Media"},
        {"nombre": "Línea 15 lb", "resistencia_min_lb": 15.0, "resistencia_max_lb": 15.0, "potencia": "Media"},
    ]
    equipo_mal = [
        {"nombre": "Caña 2-6 lb", "resistencia_min_lb": 2.0, "resistencia_max_lb": 6.0, "potencia": "Ultraligera"},
        {"nombre": "Línea 50 lb", "resistencia_min_lb": 50.0, "resistencia_max_lb": 50.0, "potencia": "Pesada"},
    ]
    assert AsesorIAService.evaluar_reglas_compatibilidad(equipo_ok)["compatible"] is True
    assert AsesorIAService.evaluar_reglas_compatibilidad(equipo_mal)["compatible"] is False


@pytest.mark.unit
def test_cp_unit_s3_03_compatibilidad_requiere_minimo_dos_articulos():
    """CP-UNIT-S3-03 (US008): Verifica advertencia controlada cuando se envía menos de 2 productos."""
    solo_uno = [{"nombre": "Caña 10-20 lb", "resistencia_min_lb": 10.0, "resistencia_max_lb": 20.0, "potencia": "Media"}]
    res = AsesorIAService.evaluar_reglas_compatibilidad(solo_uno)
    assert res["compatible"] is False
    assert res["indicador_color"] == "amarillo"


@pytest.mark.unit
def test_cp_unit_s3_04_calculo_puntaje_similitud_ordenado():
    """CP-UNIT-S3-04 (US006): Verifica mayor puntaje para candidatos con igual potencia, entorno y precio cercano."""
    base = {"potencia": "Media", "entorno_recomendado": "Mar - Orilla", "precio_vigente": 150.0}
    muy_similar = {"potencia": "Media", "entorno_recomendado": "Mar - Orilla", "precio_vigente": 155.0}
    poco_similar = {"potencia": "Pesada", "entorno_recomendado": "Agua dulce", "precio_vigente": 320.0}

    p_alto = AsesorIAService.calcular_puntaje_similitud(base, muy_similar)
    p_bajo = AsesorIAService.calcular_puntaje_similitud(base, poco_similar)
    assert 0.0 <= p_bajo < p_alto <= 100.0


@pytest.mark.unit
def test_cp_unit_s4_01_generacion_codigo_qr_base64():
    """CP-UNIT-S4-01 (US015): Valida que la librería qrcode genere una imagen PNG codificada en Base64."""
    qr = PedidosTicketsService.generar_qr_base64('{"codigo_ticket":"TCK-2026-A1B2C3","total":129.90}')
    assert qr.startswith("data:image/png;base64,")
    assert len(qr) > 100


# =============================================================================
# 2. CASOS DE PRUEBA DE INTEGRACIÓN (Asesor IA y Taxonomía en SQL Server)
# =============================================================================

@pytest.mark.integration
def test_cp_int_s3_01_similitud_productos_en_bd(asesor_service):
    """CP-INT-S3-01 (US006): Verifica que todos los alternativos devueltos desde SQL Server tengan stock > 0."""
    res = asesor_service.recomendar_productos_similares(8)
    assert res is not None
    assert 1 <= len(res["alternativos"]) <= 4
    assert all(a["stock_actual"] > 0 for a in res["alternativos"])


@pytest.mark.integration
def test_cp_int_s3_02_escenarios_pesca_cargados_desde_bd(asesor_service):
    """CP-INT-S3-02 (US007): Verifica carga dinámica de especies y entornos desde Escenarios_Pesca."""
    res = asesor_service.listar_escenarios_disponibles()
    assert len(res["escenarios"]) >= 4
    assert "Corvina" in res["especies"]
    assert "Trucha" in res["especies"]
    assert "Mar - Orilla" in res["entornos"]
