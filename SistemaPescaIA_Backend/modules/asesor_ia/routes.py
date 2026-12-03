"""Rutas REST del módulo de asesoría inteligente, recomendaciones y compatibilidad."""

from flask import Blueprint, jsonify, request
from modules.asesor_ia.service_asesor import AsesorIAService

asesor_bp = Blueprint("asesor_ia", __name__)
service = AsesorIAService()


@asesor_bp.route("/productos/<int:id_producto>/explicacion", methods=["GET"])
def obtener_explicacion_tecnica(id_producto: int):
    """Genera una explicación técnica simplificada para el artículo consultado."""
    res = service.generar_explicacion_producto(id_producto)
    if not res:
        return jsonify({"error": "Producto no encontrado"}), 404
    return jsonify(res), 200


@asesor_bp.route("/productos/<int:id_producto>/similares", methods=["GET"])
def obtener_similares(id_producto: int):
    """Retorna hasta cuatro productos alternativos con stock y cuadro comparativo."""
    res = service.recomendar_productos_similares(id_producto)
    if not res:
        return jsonify({"error": "Producto no encontrado"}), 404
    return jsonify(res), 200


@asesor_bp.route("/escenarios", methods=["GET"])
def listar_escenarios():
    """Devuelve las especies objetivo y entornos de pesca disponibles en base de datos."""
    return jsonify(service.listar_escenarios_disponibles()), 200


@asesor_bp.route("/recomendar-escenario", methods=["POST"])
def recomendar_por_escenario():
    """Sugiere un equipo completo de pesca según especie objetivo y entorno."""
    data = request.get_json(silent=True) or {}
    especie = data.get("especie", "")
    entorno = data.get("entorno", "")
    res = service.recomendar_equipo_por_escenario(especie, entorno)
    return jsonify(res), 200


@asesor_bp.route("/verificar-compatibilidad", methods=["POST"])
def verificar_compatibilidad():
    """Evalúa la compatibilidad técnica entre dos o más artículos seleccionados."""
    data = request.get_json(silent=True) or {}
    ids = data.get("ids_productos", [])
    res = service.verificar_compatibilidad_equipo([int(i) for i in ids])
    return jsonify(res), 200