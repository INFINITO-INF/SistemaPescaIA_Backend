"""Punto de entrada y factoría de la aplicación Flask (Monolito Modular)."""

from flask import Flask, jsonify, render_template, request
from config.settings import Settings
from modules.catalogo_inventario.routes import catalogo_bp
from modules.busqueda_vision.routes import busqueda_bp
from modules.asesor_ia.routes import asesor_bp
from modules.administracion.routes import admin_bp
from modules.pedidos_tickets.routes import pedidos_bp
from modules.administracion.service_admin import AdministracionService


def create_app() -> Flask:
    """Construye y configura la instancia principal de la aplicación Flask."""
    app = Flask(
        __name__,
        template_folder="Templates",
        static_folder="Static",
        static_url_path="/static",
    )
    app.config["JSON_AS_ASCII"] = False

    admin_service = AdministracionService()

    # Registro de blueprints de cada módulo de dominio
    app.register_blueprint(catalogo_bp, url_prefix="/api/v1/catalogo")
    app.register_blueprint(busqueda_bp, url_prefix="/api/v1/busqueda")
    app.register_blueprint(asesor_bp, url_prefix="/api/v1/asesor")
    app.register_blueprint(admin_bp, url_prefix="/api/v1/admin")
    app.register_blueprint(pedidos_bp, url_prefix="/api/v1/pedidos")

    @app.before_request
    def verificar_modo_mantenimiento():
        """Bloquea los endpoints públicos del kiosco cuando el modo mantenimiento está activo."""
        rutas_publicas_bloqueables = (
            "/api/v1/busqueda",
            "/api/v1/asesor",
            "/api/v1/pedidos",
        )
        if request.path.startswith(rutas_publicas_bloqueables):
            estado = admin_service.obtener_estado_mantenimiento()
            if estado["modo_mantenimiento"]:
                return jsonify({
                    "bloqueado": True,
                    "modo_mantenimiento": True,
                    "mensaje": estado["mensaje_mantenimiento"],
                }), 503
        return None

    @app.route("/", methods=["GET"])
    def index_ui():
        """Renderiza la interfaz pública de autoservicio para clientes del kiosco."""
        return render_template("ui.html")

    @app.route("/admin", methods=["GET"])
    def admin_ui():
        """Renderiza la interfaz administrativa protegida mediante credencial PIN."""
        return render_template("admin.html")

    @app.route("/health", methods=["GET"])
    def health_check():
        """Expone el estado operativo actual del servicio y del kiosco."""
        estado = admin_service.obtener_estado_mantenimiento()
        return jsonify({
            "status": "MAINTENANCE" if estado["modo_mantenimiento"] else "OK",
            "version": Settings.APP_VERSION,
            "modo_mantenimiento": estado["modo_mantenimiento"],
        }), 200

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(
        host=Settings.APP_HOST,
        port=Settings.APP_PORT,
        debug=Settings.APP_DEBUG,
    )