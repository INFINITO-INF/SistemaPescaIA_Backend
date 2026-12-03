import pytest
from config.ai_client import GenericAIClient
from config.prompts import AIPromptTemplates
from modules.asesor_ia.service_asesor import AsesorIAService
from modules.pedidos_tickets.service_carrito import PedidosTicketsService

@pytest.mark.unit
def test_cp_unit_s3_01_prompt_generico_y_cliente_ia_fallback():
    """Valida construcción de prompt genérico y ejecución segura del cliente de API IA en modo fallback."""
    prompt = AIPromptTemplates.prompt_explicacion_producto({"nombre": "Caña Shimano FX", "potencia": "Media"})
    cliente = GenericAIClient(api_key="")
    res = cliente.generar_respuesta_texto(prompt, "Resumen de prueba técnico.")
    assert "Caña Shimano FX" in res["prompt_preparado"]
    assert res["modo_ia"] == "FALLBACK_LOCAL_PRE_API"
    assert res["texto_generado"] == "Resumen de prueba técnico."

@pytest.mark.unit
def test_cp_unit_s3_02_reglas_compatibilidad_compatible_vs_incompatible():
    """TA13-01 (US008): Valida matemáticamente intersección de rangos en libras."""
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
def test_cp_unit_s4_01_generacion_codigo_qr_base64():
    """TA16-01 (US015): Valida que la librería qrcode genere una imagen PNG codificada en Base64."""
    qr = PedidosTicketsService.generar_qr_base64('{"codigo_ticket":"TCK-TEST-001","total":129.90}')
    assert qr.startswith("data:image/png;base64,")
    assert len(qr) > 100

@pytest.mark.integration
def test_cp_int_s3_01_similitud_productos_en_bd(asesor_service):
    """TA11-02 (US006): Verifica que todos los alternativos devueltos desde SQL Server tengan stock > 0."""
    res = asesor_service.recomendar_productos_similares(8)  # Producto 8 (Señuelo Mar Agotado)
    assert res is not None
    assert len(res["alternativos"]) >= 1
    assert all(a["stock_actual"] > 0 for a in res["alternativos"])
