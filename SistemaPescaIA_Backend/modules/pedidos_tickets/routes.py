"""Rutas REST del módulo de carrito temporal, tickets QR y control de inactividad."""

from flask import Blueprint, jsonify, request
from modules.pedidos_tickets.service_carrito import PedidosTicketsService

pedidos_bp = Blueprint("pedidos_tickets", __name__)
service = PedidosTicketsService()


@pedidos_bp.route("/sesion", methods=["POST"])
def iniciar_sesion():
    """Inicia una nueva sesión de lista temporal para un cliente del kiosco."""
    return jsonify(service.iniciar_sesion()), 201


@pedidos_bp.route("/sesion/<id_sesion>", methods=["GET"])
def consultar_carrito(id_sesion: str):
    """Obtiene el resumen vigente de los productos en la lista temporal."""
    return jsonify(service.obtener_resumen_carrito(id_sesion)), 200


@pedidos_bp.route("/sesion/<id_sesion>/items", methods=["POST"])
def agregar_item(id_sesion: str):
    """Agrega un producto con stock válido a la sesión del carrito."""
    data = request.get_json(silent=True) or {}
    res = service.agregar_producto(
        id_sesion=id_sesion,
        id_producto=int(data.get("id_producto", 0)),
        cantidad=int(data.get("cantidad", 1)),
        origen_seleccion=data.get("origen_seleccion", "BUSQUEDA"),
    )
    return jsonify(res), (200 if res.get("agregado") else 400)


@pedidos_bp.route("/sesion/<id_sesion>/items/<int:id_producto>", methods=["PUT"])
def actualizar_cantidad(id_sesion: str, id_producto: int):
    """Modifica la cantidad de unidades de un artículo validando el stock en base de datos."""
    data = request.get_json(silent=True) or {}
    nueva_cant = int(data.get("cantidad", 1))
    res = service.modificar_cantidad_item(id_sesion, id_producto, nueva_cant)
    return jsonify(res), (200 if res.get("actualizado") or res.get("eliminado") else 400)


@pedidos_bp.route("/sesion/<id_sesion>/items/<int:id_producto>", methods=["DELETE"])
def eliminar_item(id_sesion: str, id_producto: int):
    """Elimina un artículo específico de la lista temporal."""
    res = service.eliminar_producto(id_sesion, id_producto)
    return jsonify(res), 200


@pedidos_bp.route("/sesion/<id_sesion>/ticket-qr", methods=["POST"])
def generar_ticket(id_sesion: str):
    """Emite el resumen de pedido y su código QR para presentación en mostrador o caja."""
    res = service.generar_ticket_y_qr(id_sesion)
    return jsonify(res), (201 if res.get("generado") else 400)


@pedidos_bp.route("/sesion/<id_sesion>/inactividad", methods=["POST"])
def evaluar_inactividad(id_sesion: str):
    """Evalúa el estado de inactividad de una sesión y ejecuta purga si corresponde."""
    data = request.get_json(silent=True) or {}
    seg = data.get("segundos_transcurridos")
    if seg is None:
        seg = data.get("segundos_simulados")
    res = service.evaluar_inactividad_sesion(id_sesion, int(seg) if seg is not None else None)
    return jsonify(res), 200


@pedidos_bp.route("/sesion/<id_sesion>/ping", methods=["POST"])
def cancelar_inactividad(id_sesion: str):
    """Registra interacción del cliente para cancelar la advertencia y conservar la sesión."""
    return jsonify(service.cancelar_inactividad_ping(id_sesion)), 200