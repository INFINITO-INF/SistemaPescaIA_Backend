from config.database import DatabaseConnection

class PedidosRepository:
#   Acceso a SQL Server para Sesiones_Carrito, Detalle_Carrito_Temporal y Tickets_Pedido.

    def __init__(self, db: DatabaseConnection = None):
        self.db = db or DatabaseConnection()

    def crear_sesion_carrito(self) -> str:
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
            r = cursor.fetchone()
            if not r:
                return None
            return {
                "id_sesion": r.id_sesion,
                "estado_sesion": r.estado_sesion,
                "segundos_inactivo": int(r.segundos_inactivo or 0),
            }

    def registrar_interaccion_sesion(self, id_sesion: str) -> bool:
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE Sesiones_Carrito SET ultima_interaccion = GETDATE() WHERE id_sesion = ? AND estado_sesion = 'ACTIVA'",
                (id_sesion,),
            )
            ok = cursor.rowcount > 0
            conn.commit()
            return ok

    def purgar_y_expirar_sesion(self, id_sesion: str) -> bool:
#       TA17-02 / CA038: Vacía la lista temporal y marca la sesión como EXPIRADA.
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
            r = cursor.fetchone()
            if not r:
                return None
            return {
                "id_producto": r.id_producto,
                "sku": r.sku,
                "nombre": r.nombre,
                "marca": r.marca,
                "precio_vigente": float(r.precio_promocion if r.precio_promocion is not None else r.precio_unitario),
                "stock_actual": r.stock_actual,
            }

    def obtener_items_carrito(self, id_sesion: str) -> list[dict]:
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
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id_detalle_carrito, cantidad FROM Detalle_Carrito_Temporal WHERE id_sesion = ? AND id_producto = ?",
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
                    INSERT INTO Detalle_Carrito_Temporal (id_sesion, id_producto, cantidad, precio_capturado, origen_seleccion)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (id_sesion, id_producto, cantidad_sumar, precio_vigente, origen),
                )
            cursor.execute("UPDATE Sesiones_Carrito SET ultima_interaccion = GETDATE() WHERE id_sesion = ?", (id_sesion,))
            conn.commit()
            return {"ok": True}

    def actualizar_cantidad_item(self, id_sesion: str, id_producto: int, nueva_cantidad: int) -> bool:
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE Detalle_Carrito_Temporal SET cantidad = ? WHERE id_sesion = ? AND id_producto = ?",
                (nueva_cantidad, id_sesion, id_producto),
            )
            ok = cursor.rowcount > 0
            cursor.execute("UPDATE Sesiones_Carrito SET ultima_interaccion = GETDATE() WHERE id_sesion = ?", (id_sesion,))
            conn.commit()
            return ok

    def eliminar_item(self, id_sesion: str, id_producto: int) -> bool:
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM Detalle_Carrito_Temporal WHERE id_sesion = ? AND id_producto = ?",
                (id_sesion, id_producto),
            )
            ok = cursor.rowcount > 0
            cursor.execute("UPDATE Sesiones_Carrito SET ultima_interaccion = GETDATE() WHERE id_sesion = ?", (id_sesion,))
            conn.commit()
            return ok

    def registrar_ticket_y_trazabilidad_ia(
        self, codigo_ticket: str, id_sesion: str, monto_total: float, payload_qr: str, items: list[dict]
    ) -> int:
#       TA16-02 y TA19-01 / CA035 y CA044: Guarda el ticket y marca ítems convertidos por IA.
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

            cursor.execute("UPDATE Sesiones_Carrito SET estado_sesion = 'FINALIZADA' WHERE id_sesion = ?", (id_sesion,))

            # CA044: Trazabilidad automática para ítems provenientes de IA_VISION o IA_RECOMENDADOR
            for item in items:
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
            conn.commit()
            return id_ticket
