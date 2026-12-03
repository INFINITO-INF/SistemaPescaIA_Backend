"""Repositorio de persistencia en SQL Server para carrito temporal, sesiones y tickets QR."""

from config.database import DatabaseConnection


class PedidosRepository:
    """Gestiona sesiones de compra temporal, ítems de carrito, tickets y trazabilidad IA."""

    def __init__(self, db: DatabaseConnection = None):
        """Inicializa el repositorio con la conexión configurada."""
        self.db = db or DatabaseConnection()

    def crear_sesion_carrito(self) -> str:
        """Crea una nueva sesión temporal activa y retorna su UUID."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO Sesiones_Carrito (estado_sesion)
                OUTPUT CONVERT(VARCHAR(36), INSERTED.id_sesion)
                VALUES ('ACTIVA')
                """
            )
            id_sesion = cursor.fetchone()[0]
            conn.commit()
            return id_sesion

    def obtener_sesion(self, id_sesion: str) -> dict | None:
        """Consulta el estado actual de una sesión y los segundos transcurridos sin interacción."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT CONVERT(VARCHAR(36), id_sesion) AS id_sesion,
                       estado_sesion,
                       DATEDIFF(SECOND, ultima_interaccion, GETDATE()) AS segundos_inactivo
                FROM Sesiones_Carrito
                WHERE id_sesion = ?
                """,
                (id_sesion,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return {
                "id_sesion": row.id_sesion,
                "estado_sesion": row.estado_sesion,
                "segundos_inactivo": int(row.segundos_inactivo or 0),
            }

    def registrar_interaccion_sesion(self, id_sesion: str) -> bool:
        """Actualiza la marca temporal de última interacción para mantener viva la sesión."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE Sesiones_Carrito
                SET ultima_interaccion = GETDATE()
                WHERE id_sesion = ? AND estado_sesion = 'ACTIVA'
                """,
                (id_sesion,),
            )
            ok = cursor.rowcount > 0
            conn.commit()
            return ok

    def purgar_y_expirar_sesion(self, id_sesion: str) -> bool:
        """Elimina los ítems de la lista temporal y marca la sesión como expirada."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM Detalle_Carrito_Temporal WHERE id_sesion = ?", (id_sesion,))
            cursor.execute(
                "UPDATE Sesiones_Carrito SET estado_sesion = 'EXPIRADA' WHERE id_sesion = ?",
                (id_sesion,),
            )
            ok = cursor.rowcount > 0
            conn.commit()
            return ok

    def obtener_producto_para_carrito(self, id_producto: int) -> dict | None:
        """Consulta precio vigente y stock físico de un artículo para validación del carrito."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id_producto, sku, nombre, marca, precio_unitario, precio_promocion, stock_actual
                FROM Productos
                WHERE id_producto = ? AND activo = 1
                """,
                (id_producto,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return {
                "id_producto": row.id_producto,
                "sku": row.sku,
                "nombre": row.nombre,
                "marca": row.marca,
                "precio_vigente": float(
                    row.precio_promocion if row.precio_promocion is not None else row.precio_unitario
                ),
                "stock_actual": row.stock_actual,
            }

    def obtener_items_carrito(self, id_sesion: str) -> list[dict]:
        """Retorna las líneas del carrito temporal sincronizadas con precios y stock reales de BD."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT d.id_detalle_carrito, d.id_producto, p.sku, p.nombre, p.marca,
                       d.cantidad,
                       COALESCE(p.precio_promocion, p.precio_unitario) AS precio_actual_bd,
                       p.stock_actual, d.origen_seleccion
                FROM Detalle_Carrito_Temporal d
                INNER JOIN Productos p ON d.id_producto = p.id_producto
                WHERE d.id_sesion = ?
                ORDER BY d.id_detalle_carrito ASC
                """,
                (id_sesion,),
            )
            return [
                {
                    "id_detalle_carrito": r.id_detalle_carrito,
                    "id_producto": r.id_producto,
                    "sku": r.sku,
                    "nombre": r.nombre,
                    "marca": r.marca,
                    "cantidad": r.cantidad,
                    "precio_unitario_vigente": float(r.precio_actual_bd),
                    "subtotal_linea": round(float(r.precio_actual_bd) * r.cantidad, 2),
                    "stock_actual_bd": r.stock_actual,
                    "origen_seleccion": r.origen_seleccion,
                }
                for r in cursor.fetchall()
            ]

    def insertar_o_incrementar_item(
        self, id_sesion: str, id_producto: int, cantidad_sumar: int, precio_vigente: float, origen: str
    ) -> dict:
        """Inserta una nueva línea en el carrito o incrementa la cantidad del producto existente."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id_detalle_carrito, cantidad
                FROM Detalle_Carrito_Temporal
                WHERE id_sesion = ? AND id_producto = ?
                """,
                (id_sesion, id_producto),
            )
            existente = cursor.fetchone()
            if existente:
                nueva_cant = existente.cantidad + cantidad_sumar
                cursor.execute(
                    """
                    UPDATE Detalle_Carrito_Temporal
                    SET cantidad = ?, precio_capturado = ?
                    WHERE id_detalle_carrito = ?
                    """,
                    (nueva_cant, precio_vigente, existente.id_detalle_carrito),
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO Detalle_Carrito_Temporal
                        (id_sesion, id_producto, cantidad, precio_capturado, origen_seleccion)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (id_sesion, id_producto, cantidad_sumar, precio_vigente, origen),
                )
            cursor.execute(
                "UPDATE Sesiones_Carrito SET ultima_interaccion = GETDATE() WHERE id_sesion = ?",
                (id_sesion,),
            )
            conn.commit()
            return {"ok": True}

    def actualizar_cantidad_item(self, id_sesion: str, id_producto: int, nueva_cantidad: int) -> bool:
        """Modifica la cantidad de unidades de un artículo en la sesión temporal."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE Detalle_Carrito_Temporal SET cantidad = ? WHERE id_sesion = ? AND id_producto = ?",
                (nueva_cantidad, id_sesion, id_producto),
            )
            ok = cursor.rowcount > 0
            cursor.execute(
                "UPDATE Sesiones_Carrito SET ultima_interaccion = GETDATE() WHERE id_sesion = ?",
                (id_sesion,),
            )
            conn.commit()
            return ok

    def eliminar_item(self, id_sesion: str, id_producto: int) -> bool:
        """Elimina una línea específica del carrito temporal."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM Detalle_Carrito_Temporal WHERE id_sesion = ? AND id_producto = ?",
                (id_sesion, id_producto),
            )
            ok = cursor.rowcount > 0
            cursor.execute(
                "UPDATE Sesiones_Carrito SET ultima_interaccion = GETDATE() WHERE id_sesion = ?",
                (id_sesion,),
            )
            conn.commit()
            return ok

    def registrar_ticket_y_trazabilidad_ia(
        self, codigo_ticket: str, id_sesion: str, monto_total: float, payload_qr: str, items: list[dict]
    ) -> int:
        """Persiste el ticket, su detalle normalizado, finaliza la sesión y registra conversión IA."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO Tickets_Pedido (codigo_ticket, id_sesion, monto_total, payload_qr, estado_ticket)
                OUTPUT INSERTED.id_ticket
                VALUES (?, ?, ?, ?, 'PENDIENTE_CAJA')
                """,
                (codigo_ticket, id_sesion, monto_total, payload_qr),
            )
            id_ticket = cursor.fetchone()[0]

            for item in items:
                cursor.execute(
                    """
                    INSERT INTO Detalle_Ticket_Pedido
                        (id_ticket, id_producto, sku_snapshot, cantidad, precio_unitario, subtotal_linea, origen_seleccion)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        id_ticket,
                        item["id_producto"],
                        item["sku"],
                        item["cantidad"],
                        item["precio_unitario_vigente"],
                        item["subtotal_linea"],
                        item["origen_seleccion"],
                    ),
                )

                if item["origen_seleccion"] in ("IA_VISION", "IA_RECOMENDADOR"):
                    tipo_evento = "IMAGEN_IA" if item["origen_seleccion"] == "IA_VISION" else "RECOMENDACION_IA"
                    cursor.execute(
                        """
                        INSERT INTO Logs_Actividad_IA_Busqueda
                            (tipo_evento, termino_o_clase_buscada, id_producto_detectado,
                             tuvo_resultados, tenia_stock, convertido_en_ticket, id_ticket_asociado)
                        VALUES (?, ?, ?, 1, 1, 1, ?)
                        """,
                        (tipo_evento, f"convertido:{item['sku']}", item["id_producto"], id_ticket),
                    )

            cursor.execute(
                "UPDATE Sesiones_Carrito SET estado_sesion = 'FINALIZADA' WHERE id_sesion = ?",
                (id_sesion,),
            )
            conn.commit()
            return id_ticket
