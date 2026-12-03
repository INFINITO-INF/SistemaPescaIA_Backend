"""Rutas REST del módulo de búsqueda textual, categorías, filtros técnicos y visión IA."""

from flask import Blueprint, jsonify, request
from modules.busqueda_vision.service_busqueda import BusquedaService
from modules.busqueda_vision.service_vision_ia import VisionIAService

busqueda_bp = Blueprint("busqueda_vision", __name__)
service = BusquedaService()
vision_service = VisionIAService()


@busqueda_bp.route("/texto", methods=["GET"])
def buscar_por_texto():
    """Ejecuta búsqueda textual sobre nombre, marca, SKU y etiquetas técnicas."""
    termino = request.args.get("q", "")
    return jsonify(service.buscar_por_texto(termino)), 200


@busqueda_bp.route("/autocompletar", methods=["GET"])
def autocompletar():
    """Retorna sugerencias automáticas tras ingresar el mínimo de caracteres configurado."""
    texto = request.args.get("q", "")
    return jsonify(service.autocompletar(texto)), 200


@busqueda_bp.route("/limpiar", methods=["POST"])
def limpiar_busqueda():
    """Restablece el estado de búsqueda y devuelve el catálogo general de categorías."""
    return jsonify(service.limpiar_campo_busqueda()), 200


@busqueda_bp.route("/categorias", methods=["GET"])
def listar_categorias_principales():
    """Lista las categorías principales activas del catálogo."""
    return jsonify({"categorias_principales": service.listar_categorias_principales()}), 200


@busqueda_bp.route("/categorias/<int:id_categoria>/productos", methods=["GET"])
def filtrar_por_categoria(id_categoria: int):
    """Lista los productos y subcategorías pertenecientes a la categoría seleccionada."""
    return jsonify(service.seleccionar_categoria(id_categoria)), 200


@busqueda_bp.route("/categorias/volver", methods=["POST"])
def volver_menu_categorias():
    """Retorna la vista del menú principal de categorías."""
    return jsonify(service.volver_menu_principal_categorias()), 200


@busqueda_bp.route("/filtros/opciones", methods=["GET"])
def opciones_filtros_tecnicos():
    """Devuelve las marcas, potencias y entornos disponibles para los filtros dinámicos."""
    return jsonify(service.obtener_opciones_filtros()), 200


@busqueda_bp.route("/filtros", methods=["POST"])
def aplicar_filtros_tecnicos():
    """Aplica la intersección de filtros técnicos enviados por el cliente."""
    filtros = request.get_json(silent=True) or {}
    return jsonify(service.filtrar_por_atributos_tecnicos(filtros)), 200


@busqueda_bp.route("/imagen", methods=["POST"])
def identificar_por_imagen():
    """Recibe una captura fotográfica y retorna las coincidencias identificadas con su stock."""
    if "imagen" not in request.files:
        return jsonify({
            "identificado": False,
            "mensaje": "Debe adjuntar un archivo en el campo 'imagen'",
        }), 400
    archivo = request.files["imagen"]
    imagen_bytes = archivo.read()
    resultado = vision_service.identificar_producto_desde_imagen(imagen_bytes, archivo.filename or "")
    return jsonify(resultado), 200