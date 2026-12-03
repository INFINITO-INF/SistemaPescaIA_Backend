from flask import Blueprint, jsonify, request
from modules.administracion.service_admin import AdministracionService

admin_bp = Blueprint("administracion", __name__)
service = AdministracionService()

@admin_bp.route("/autenticar", methods=["POST"])
def autenticar_admin():
#   Valida el PIN del administrador para desbloquear el panel de gestión.
    data = request.get_json(silent=True) or {}
    pin = data.get("pin", "")
    res = service.autenticar_administrador(pin)
    return jsonify(res), (200 if res["autorizado"] else 401)

@admin_bp.route("/mantenimiento", methods=["GET"])
def consultar_estado_mantenimiento():
    return jsonify(service.obtener_estado_mantenimiento()), 200

@admin_bp.route("/mantenimiento", methods=["POST"])
def cambiar_estado_mantenimiento():
#   US017 / CA040 y CA041: Activa o desactiva el modo mantenimiento validando PIN.
    data = request.get_json(silent=True) or {}
    activar = bool(data.get("activar", False))
    pin = data.get("pin", "")
    res = service.cambiar_estado_mantenimiento(activar, pin)
    return jsonify(res), (200 if res["autorizado"] else 401)

@admin_bp.route("/inactividad", methods=["GET", "PUT"])
def gestion_inactividad():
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
#   US018 / CA042 y CA043: Ranking de búsquedas o demanda insatisfecha.
    f_ini = request.args.get("fecha_inicio")
    f_fin = request.args.get("fecha_fin")
    insatisfecha = request.args.get("solo_insatisfecha", "false").lower() == "true"
    return jsonify(service.consultar_reporte_busquedas(f_ini, f_fin, insatisfecha)), 200

@admin_bp.route("/reportes/conversion-ia", methods=["GET"])
def reporte_conversion_ia():
#   US019 / CA044 y CA045: Tasa de efectividad y conversión de la IA.
    f_ini = request.args.get("fecha_inicio")
    f_fin = request.args.get("fecha_fin")
    return jsonify(service.consultar_metricas_conversion_ia(f_ini, f_fin)), 200