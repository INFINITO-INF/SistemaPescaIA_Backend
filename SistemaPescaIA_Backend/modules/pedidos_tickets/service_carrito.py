"""Lógica de negocio para carrito temporal, emisión de tickets QR y control de inactividad."""

import base64
from datetime import datetime
import io
import json
import uuid
import qrcode
from modules.pedidos_tickets.repository import PedidosRepository
from modules.administracion.repository import AdministracionRepository


class PedidosTicketsService:
    """Coordina la sesión de compra temporal, validación de stock, código QR y purga por inactividad."""

    def __init__(self, repo: PedidosRepository = None, admin_repo: AdministracionRepository = None):
        """Inicializa el servicio con los repositorios de pedidos y configuración operativa."""
        self.repo = repo or PedidosRepository()
        self.admin_repo = admin_repo or AdministracionRepository()

    def iniciar_sesion(self) -> dict:
        """Crea una sesión de carrito nueva y devuelve su estado inicial."""
        id_sesion = self.repo.crear_sesion_carrito()
        return self.obtener_resumen_carrito(id_sesion)

    def obtener_resumen_carrito(self, id_sesion: str) -> dict:
        """Calcula el resumen actualizado de líneas, unidades y subtotal de la sesión."""
        items = self.repo.obtener_items_carrito(id_sesion)
        total = round(sum(i["subtotal_linea"] for i in items), 2)
        total_unidades = sum(i["cantidad"] for i in items)
        vacia = len(items) == 0
        return {
            "id_sesion": id_sesion,
            "items": items,
            "cantidad_lineas": len(items),
            "total_unidades": total_unidades,
            "subtotal_acumulado": total,
            "lista_vacia": vacia,
            "boton_generar_qr_habilitado": not vacia,
            "mensaje": "Tu lista de selección está vacía" if vacia else "Lista activa",
        }

    def agregar_producto(
        self, id_sesion: str, id_producto: int, cantidad: int = 1, origen_seleccion: str = "BUSQUEDA"
    ) -> dict:
        """Agrega un producto con stock válido a la sesión temporal o incrementa su línea existente."""
        if cantidad <= 0:
            return {"agregado": False, "mensaje": "La cantidad debe ser mayor a cero."}

        prod = self.repo.obtener_producto_para_carrito(id_producto)
        if not prod:
            return {"agregado": False, "mensaje": "Producto no encontrado"}
        if prod["stock_actual"] <= 0:
            return {"agregado": False, "mensaje": "Producto Agotado; no se puede agregar a la lista."}

        items_actuales = self.repo.obtener_items_carrito(id_sesion)
        ya_en_lista = next((i for i in items_actuales if i["id_producto"] == id_producto), None)
        cant_actual = ya_en_lista["cantidad"] if ya_en_lista else 0

        if cant_actual + cantidad > prod["stock_actual"]:
            return {
                "agregado": False,
                "mensaje": "Cantidad máxima disponible alcanzada",
                "stock_maximo": prod["stock_actual"],
            }

        origen_valido = (
            origen_seleccion
            if origen_seleccion in ("BUSQUEDA", "IA_VISION", "IA_RECOMENDADOR")
            else "BUSQUEDA"
        )
        self.repo.insertar_o_incrementar_item(
            id_sesion, id_producto, cantidad, prod["precio_vigente"], origen_valido
        )
        resumen = self.obtener_resumen_carrito(id_sesion)
        return {"agregado": True, "mensaje": "Producto agregado a tu lista temporal", **resumen}

    def modificar_cantidad_item(self, id_sesion: str, id_producto: int, nueva_cantidad: int) -> dict:
        """Actualiza la cantidad de un artículo validando el tope real de stock en base de datos."""
        prod = self.repo.obtener_producto_para_carrito(id_producto)
        if not prod:
            return {"actualizado": False, "mensaje": "Producto no encontrado"}

        if nueva_cantidad <= 0:
            return self.eliminar_producto(id_sesion, id_producto)

        if nueva_cantidad > prod["stock_actual"]:
            return {
                "actualizado": False,
                "bloqueado_por_stock": True,
                "mensaje": "Cantidad máxima disponible alcanzada",
                "stock_maximo": prod["stock_actual"],
                **self.obtener_resumen_carrito(id_sesion),
            }

        self.repo.actualizar_cantidad_item(id_sesion, id_producto, nueva_cantidad)
        return {
            "actualizado": True,
            "bloqueado_por_stock": False,
            "mensaje": "Cantidad actualizada",
            **self.obtener_resumen_carrito(id_sesion),
        }

    def eliminar_producto(self, id_sesion: str, id_producto: int) -> dict:
        """Retira un producto de la lista temporal y recalcula el total inmediatamente."""
        eliminado = self.repo.eliminar_item(id_sesion, id_producto)
        resumen = self.obtener_resumen_carrito(id_sesion)
        return {"eliminado": eliminado, "mensaje": "Producto retirado de la lista", **resumen}

    @staticmethod
    def generar_qr_base64(contenido: str) -> str:
        """Codifica una cadena JSON en una imagen PNG de código QR en formato Data URI Base64."""
        qr = qrcode.QRCode(version=1, box_size=8, border=2)
        qr.add_data(contenido)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("utf-8")

    def generar_ticket_y_qr(self, id_sesion: str) -> dict:
        """Valida lista, precios y stock en vivo, persiste el ticket y genera su código QR."""
        resumen = self.obtener_resumen_carrito(id_sesion)
        if resumen["lista_vacia"]:
            return {
                "generado": False,
                "boton_generar_qr_habilitado": False,
                "mensaje": "Tu lista de selección está vacía",
            }

        # Revalidación de existencias físicas vigentes antes de emitir el comprobante
        for item in resumen["items"]:
            if item["cantidad"] > item["stock_actual_bd"]:
                return {
                    "generado": False,
                    "boton_generar_qr_habilitado": True,
                    "mensaje": (
                        f"Stock insuficiente para {item['nombre']} "
                        f"(disponible en tienda: {item['stock_actual_bd']} unid.)."
                    ),
                }

        anio_actual = datetime.now().year
        codigo_ticket = f"TCK-{anio_actual}-{uuid.uuid4().hex[:6].upper()}"
        payload_dict = {
            "codigo_ticket": codigo_ticket,
            "total": resumen["subtotal_acumulado"],
            "items": [
                {"sku": i["sku"], "cantidad": i["cantidad"], "subtotal": i["subtotal_linea"]}
                for i in resumen["items"]
            ],
        }
        payload_json = json.dumps(payload_dict, ensure_ascii=False)
        qr_base64 = self.generar_qr_base64(payload_json)

        id_ticket = self.repo.registrar_ticket_y_trazabilidad_ia(
            codigo_ticket, id_sesion, resumen["subtotal_acumulado"], payload_json, resumen["items"]
        )

        return {
            "generado": True,
            "id_ticket": id_ticket,
            "codigo_ticket": codigo_ticket,
            "monto_total": resumen["subtotal_acumulado"],
            "items": resumen["items"],
            "payload_qr": payload_dict,
            "qr_imagen_base64": qr_base64,
            "mensaje": "Ticket y código QR generados exitosamente. Preséntalos en caja.",
        }

    def evaluar_inactividad_sesion(self, id_sesion: str, segundos_transcurridos: int = None) -> dict:
        """Evalúa el tiempo sin interacción de la sesión para alertar o ejecutar purga automática."""
        sesion = self.repo.obtener_sesion(id_sesion)
        if not sesion:
            return {"estado": "NO_ENCONTRADA"}

        config = self.admin_repo.obtener_configuracion_kiosco()
        umbral_inact = int(config["tiempo_inactividad_seg"])
        umbral_alerta = int(config["tiempo_alerta_regresiva_seg"])
        transcurrido = (
            segundos_transcurridos
            if segundos_transcurridos is not None
            else sesion["segundos_inactivo"]
        )

        if transcurrido >= (umbral_inact + umbral_alerta):
            self.repo.purgar_y_expirar_sesion(id_sesion)
            return {
                "estado": "REINICIADA",
                "mostrar_advertencia": False,
                "sesion_purgada": True,
                "redirigir_inicio": True,
                "mensaje": "Sesión reiniciada automáticamente por inactividad.",
            }

        if transcurrido >= umbral_inact:
            restante = (umbral_inact + umbral_alerta) - transcurrido
            return {
                "estado": "ADVERTENCIA",
                "mostrar_advertencia": True,
                "titulo_alerta": "¿Sigues ahí?",
                "conteo_regresivo_seg": restante,
                "sesion_purgada": False,
            }

        return {
            "estado": "ACTIVA",
            "mostrar_advertencia": False,
            "sesion_purgada": False,
            "segundos_restantes_para_aviso": umbral_inact - transcurrido,
        }

    def cancelar_inactividad_ping(self, id_sesion: str) -> dict:
        """Reinicia el cronómetro de inactividad manteniendo intacta la lista de selección."""
        self.repo.registrar_interaccion_sesion(id_sesion)
        resumen = self.obtener_resumen_carrito(id_sesion)
        return {
            "advertencia_cancelada": True,
            "cronometro_reiniciado": True,
            "mensaje": "Sesión continuada. Tu lista de compra se mantiene intacta.",
            **resumen,
        }
