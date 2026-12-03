"""Rutas REST del módulo de administración operativa, seguridad y reportes."""

from flask import Blueprint, jsonify, request
from modules.administracion.service_admin import AdministracionService

admin_bp = Blueprint("administracion", __name__)
service = AdministracionService()


@admin_bp.route("/config-publica", methods=["GET"])
def consultar_configuracion_publica():
    """Devuelve información institucional y estado general no sensible del kiosco."""
    return jsonify(service.obtener_configuracion_publica()), 200


@admin_bp.route("/autenticar", methods=["POST"])
def autenticar_admin():
    """Verifica la credencial PIN para autorizar el ingreso al panel administrativo."""
    data = request.get_json(silent=True) or {}
    pin = data.get("pin", "")
    res = service.autenticar_administrador(pin)
    return jsonify(res), (200 if res["autorizado"] else 401)


@admin_bp.route("/mantenimiento", methods=["GET"])
def consultar_estado_mantenimiento():
    """Consulta si el kiosco se encuentra actualmente bloqueado por mantenimiento."""
    return jsonify(service.obtener_estado_mantenimiento()), 200


@admin_bp.route("/mantenimiento", methods=["POST"])
def cambiar_estado_mantenimiento():
    """Activa o desactiva el modo mantenimiento previa validación del PIN."""
    data = request.get_json(silent=True) or {}
    activar = bool(data.get("activar", False))
    pin = data.get("pin", "")
    res = service.cambiar_estado_mantenimiento(activar, pin)
    return jsonify(res), (200 if res["autorizado"] else 401)


@admin_bp.route("/inactividad", methods=["GET", "PUT"])
def gestion_inactividad():
    """Consulta o actualiza los parámetros de reinicio automático por inactividad."""
    if request.method == "GET":
        cfg = service.repo.obtener_configuracion_kiosco()
        return jsonify({
            "tiempo_inactividad_seg": cfg["tiempo_inactividad_seg"],
            "tiempo_alerta_regresiva_seg": cfg["tiempo_alerta_regresiva_seg"],
        }), 200

    data = request.get_json(silent=True) or {}
    res = service.configurar_inactividad(
        int(data.get("tiempo_inactividad_seg", 60)),
        int(data.get("tiempo_alerta_regresiva_seg", 10)),
    )
    return jsonify(res), (200 if res["actualizado"] else 400)


@admin_bp.route("/reportes/busquedas", methods=["GET"])
def reporte_busquedas():
    """Retorna el ranking de búsquedas o el reporte de demanda insatisfecha por fechas."""
    f_ini = request.args.get("fecha_inicio")
    f_fin = request.args.get("fecha_fin")
    insatisfecha = request.args.get("solo_insatisfecha", "false").lower() == "true"
    return jsonify(service.consultar_reporte_busquedas(f_ini, f_fin, insatisfecha)), 200


@admin_bp.route("/reportes/conversion-ia", methods=["GET"])
def reporte_conversion_ia():
    """Retorna los indicadores de tasa de conversión de interacciones de IA en tickets."""
    f_ini = request.args.get("fecha_inicio")
    f_fin = request.args.get("fecha_fin")
    return jsonify(service.consultar_metricas_conversion_ia(f_ini, f_fin)), 200