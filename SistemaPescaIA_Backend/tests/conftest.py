"""Fixtures compartidos y auditoría automatizada de ejecución para la suite Pytest."""

import json
import logging
import pytest
from app import create_app
from modules.catalogo_inventario.service import CatalogoInventarioService
from modules.busqueda_vision.service_busqueda import BusquedaService
from modules.busqueda_vision.service_vision_ia import VisionIAService
from modules.asesor_ia.service_asesor import AsesorIAService
from modules.administracion.service_admin import AdministracionService
from modules.pedidos_tickets.service_carrito import PedidosTicketsService

logger = logging.getLogger("AuditoriaPruebas")


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Almacena el resultado real de cada fase de prueba para la bitácora de auditoría."""
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)


class VerboseTestClient:
    """Envoltorio del cliente Flask que registra peticiones HTTP y respuestas JSON en bitácora."""

    def __init__(self, flask_client):
        """Inicializa el cliente envolviendo un FlaskClient de pruebas."""
        self._client = flask_client

    def _log_exchange(self, metodo: str, url: str, payload, response):
        """Formatea y escribe en el log los detalles de entrada y salida HTTP."""
        datos_resp = response.get_json(silent=True)
        resp_formateada = (
            json.dumps(datos_resp, ensure_ascii=False, indent=2)
            if datos_resp is not None
            else response.get_data(as_text=True)
        )

        info_entrada = ""
        if isinstance(payload, dict) and any(
            hasattr(v, "read") or isinstance(v, tuple) for v in payload.values()
        ):
            info_entrada = f"\n[DATOS ENTRADA] <Archivo Multipart: {list(payload.keys())}>"
        elif payload is not None:
            info_entrada = f"\n[DATOS ENTRADA] {json.dumps(payload, ensure_ascii=False)}"

        mensaje = (
            f"\n[PETICIÓN API]  {metodo} {url}"
            f"{info_entrada}"
            f"\n[CÓDIGO HTTP]   {response.status_code}"
            f"\n[RESPUESTA JSON]\n{resp_formateada}\n"
        )
        logger.info(mensaje)
        return response

    def get(self, url: str, **kwargs):
        """Ejecuta una petición HTTP GET registrada."""
        resp = self._client.get(url, **kwargs)
        return self._log_exchange("GET", url, None, resp)

    def post(self, url: str, **kwargs):
        """Ejecuta una petición HTTP POST registrada."""
        payload = kwargs.get("json") if "json" in kwargs else kwargs.get("data")
        resp = self._client.post(url, **kwargs)
        return self._log_exchange("POST", url, payload, resp)

    def put(self, url: str, **kwargs):
        """Ejecuta una petición HTTP PUT registrada."""
        payload = kwargs.get("json")
        resp = self._client.put(url, **kwargs)
        return self._log_exchange("PUT", url, payload, resp)

    def delete(self, url: str, **kwargs):
        """Ejecuta una petición HTTP DELETE registrada."""
        resp = self._client.delete(url, **kwargs)
        return self._log_exchange("DELETE", url, None, resp)


@pytest.fixture(autouse=True)
def bitacora_automatica_prueba(request):
    """Registra el inicio, especificación y veredicto real de cada caso de prueba."""
    nombre_test = request.node.name
    descripcion = (request.node.obj.__doc__ or "Caso de prueba automatizado.").strip()
    marcadores = [m.name.upper() for m in request.node.iter_markers()]
    tipo_prueba = ", ".join(marcadores) if marcadores else "GENERAL"

    encabezado = (
        f"\n{'=' * 75}\n"
        f"EJECUTANDO PRUEBA : {nombre_test}\n"
        f"TIPO DE PRUEBA    : [{tipo_prueba}]\n"
        f"ESPECIFICACIÓN    : {descripcion}\n"
        f"{'=' * 75}"
    )
    logger.info(encabezado)
    yield

    rep_call = getattr(request.node, "rep_call", None)
    if rep_call is None:
        veredicto = "ERROR EN SETUP"
    elif rep_call.passed:
        veredicto = "APROBADO (PASSED)"
    elif rep_call.skipped:
        veredicto = "OMITIDO (SKIPPED)"
    else:
        veredicto = "FALLIDO (FAILED)"

    cierre = f"{'-' * 75}\nVEREDICTO FINAL   : {veredicto} -> {nombre_test}\n{'=' * 75}\n"
    logger.info(cierre)


@pytest.fixture(scope="session")
def flask_app():
    """Crea la instancia Flask en modo TESTING compartida durante la sesión."""
    app = create_app()
    app.config.update({"TESTING": True})
    return app


@pytest.fixture(scope="session")
def client(flask_app):
    """Provee un cliente HTTP de prueba con bitácora detallada."""
    return VerboseTestClient(flask_app.test_client())


@pytest.fixture(scope="session")
def catalogo_service():
    """Instancia del servicio de catálogo e inventario."""
    return CatalogoInventarioService()


@pytest.fixture(scope="session")
def busqueda_service():
    """Instancia del servicio de búsqueda textual y filtros."""
    return BusquedaService()


@pytest.fixture(scope="session")
def vision_service():
    """Instancia del servicio de visión artificial."""
    return VisionIAService()


@pytest.fixture(scope="session")
def asesor_service():
    """Instancia del servicio de asesoría inteligente."""
    return AsesorIAService()


@pytest.fixture(scope="session")
def admin_service():
    """Instancia del servicio administrativo."""
    return AdministracionService()


@pytest.fixture(scope="session")
def pedidos_service():
    """Instancia del servicio de pedidos, carrito y tickets QR."""
    return PedidosTicketsService()