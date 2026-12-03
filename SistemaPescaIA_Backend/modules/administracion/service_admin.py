"""Lógica de negocio del módulo de administración, seguridad por PIN y reportes."""

import hashlib
import hmac
from modules.administracion.repository import AdministracionRepository


class AdministracionService:
    """Coordina autenticación administrativa, mantenimiento, temporizador y analítica."""

    def __init__(self, repo: AdministracionRepository = None):
        """Inicializa el servicio con el repositorio administrativo."""
        self.repo = repo or AdministracionRepository()

    @staticmethod
    def generar_hash_pin(pin: str) -> str:
        """Genera el resumen criptográfico SHA-256 en hexadecimal para un PIN."""
        return hashlib.sha256(str(pin).strip().encode("utf-8")).hexdigest()

    @classmethod
    def validar_pin(cls, pin_ingresado: str, pin_esperado: str) -> bool:
        """
        Compara en tiempo constante el PIN ingresado contra la credencial almacenada.

        Soporta almacenamiento seguro mediante hash SHA-256 (64 dígitos hexadecimales)
        así como comparación directa para escenarios de prueba unitaria controlada.
        """
        if not pin_ingresado or not pin_esperado:
            return False

        ingresado = str(pin_ingresado).strip()
        esperado = str(pin_esperado).strip()
        if not ingresado or not esperado:
            return False

        es_sha256 = len(esperado) == 64 and all(c in "0123456789abcdefABCDEF" for c in esperado)
        if es_sha256:
            return hmac.compare_digest(cls.generar_hash_pin(ingresado), esperado.lower())
        return hmac.compare_digest(ingresado, esperado)

    def obtener_estado_mantenimiento(self) -> dict:
        """Retorna el estado actual del modo mantenimiento y el aviso público."""
        config = self.repo.obtener_configuracion_kiosco()
        return {
            "modo_mantenimiento": config["modo_mantenimiento"],
            "mensaje_mantenimiento": config["mensaje_mantenimiento"],
        }

    def obtener_configuracion_publica(self) -> dict:
        """Expone los metadatos institucionales no sensibles del kiosco para la interfaz."""
        config = self.repo.obtener_configuracion_kiosco()
        return {
            "nombre_tienda": config["nombre_tienda"],
            "direccion_tienda": config["direccion_tienda"],
            "telefono_tienda": config["telefono_tienda"],
            "nombre_terminal": config["nombre_terminal"],
            "modo_mantenimiento": config["modo_mantenimiento"],
            "mensaje_mantenimiento": config["mensaje_mantenimiento"],
        }

    def autenticar_administrador(self, pin: str) -> dict:
        """Valida el PIN de acceso al panel de gestión contra Configuracion_Kiosco."""
        config = self.repo.obtener_configuracion_kiosco()
        if not self.validar_pin(pin, config["pin_administrador_hash"]):
            return {
                "autorizado": False,
                "mensaje": "PIN incorrecto. Acceso denegado al panel de administración.",
            }
        return {
            "autorizado": True,
            "mensaje": "Credencial verificada. Acceso concedido.",
        }

    def cambiar_estado_mantenimiento(self, activar: bool, pin: str) -> dict:
        """Activa o desactiva el modo mantenimiento previa verificación del PIN."""
        config = self.repo.obtener_configuracion_kiosco()
        if not self.validar_pin(pin, config["pin_administrador_hash"]):
            return {
                "autorizado": False,
                "modo_mantenimiento": config["modo_mantenimiento"],
                "mensaje": "PIN de administrador inválido. Operación rechazada.",
            }

        self.repo.actualizar_modo_mantenimiento(activar)
        return {
            "autorizado": True,
            "modo_mantenimiento": bool(activar),
            "mensaje_mantenimiento": config["mensaje_mantenimiento"],
            "mensaje": (
                "Modo Fuera de Servicio / Mantenimiento activado correctamente."
                if activar
                else "Servicio público restablecido en estado limpio."
            ),
        }

    def configurar_inactividad(
        self, tiempo_inactividad_seg: int, tiempo_alerta_seg: int = 10
    ) -> dict:
        """Valida y persiste los tiempos del temporizador de reinicio automático."""
        if tiempo_inactividad_seg < 10 or tiempo_alerta_seg < 5:
            return {
                "actualizado": False,
                "mensaje": "Tiempos mínimos permitidos: 10 s de inactividad y 5 s de alerta.",
            }
        self.repo.actualizar_temporizador_inactividad(tiempo_inactividad_seg, tiempo_alerta_seg)
        return {
            "actualizado": True,
            "tiempo_inactividad_seg": tiempo_inactividad_seg,
            "tiempo_alerta_regresiva_seg": tiempo_alerta_seg,
        }

    def consultar_reporte_busquedas(
        self,
        fecha_inicio: str = None,
        fecha_fin: str = None,
        solo_insatisfecha: bool = False,
    ) -> dict:
        """Consulta el ranking de demanda o demanda insatisfecha en el periodo indicado."""
        ranking = self.repo.obtener_reporte_busquedas(fecha_inicio, fecha_fin, solo_insatisfecha)
        return {
            "filtro_demanda_insatisfecha": solo_insatisfecha,
            "total_registros": len(ranking),
            "ranking": ranking,
        }

    def consultar_metricas_conversion_ia(
        self, fecha_inicio: str = None, fecha_fin: str = None
    ) -> dict:
        """Obtiene los indicadores de efectividad y conversión de la IA en tickets."""
        return self.repo.obtener_metricas_conversion_ia(fecha_inicio, fecha_fin)