"""Repositorio de persistencia en SQL Server para configuración operativa y analítica."""

from config.database import DatabaseConnection
from config.settings import Settings


class AdministracionRepository:
    """Gestiona la tabla Configuracion_Kiosco y las consultas de reportes administrativos."""

    def __init__(self, db: DatabaseConnection = None):
        """Inicializa el repositorio con la conexión configurada."""
        self.db = db or DatabaseConnection()

    def obtener_configuracion_kiosco(self) -> dict:
        """Lee los parámetros operativos y metadatos institucionales desde SQL Server."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT nombre_tienda, direccion_tienda, telefono_tienda, nombre_terminal,
                       tiempo_inactividad_seg, tiempo_alerta_regresiva_seg,
                       modo_mantenimiento, pin_administrador_hash, mensaje_mantenimiento
                FROM Configuracion_Kiosco
                WHERE id_config = 1
                """
            )
            row = cursor.fetchone()
            if not row:
                return {
                    "nombre_tienda": "Tienda de Pesca",
                    "direccion_tienda": "",
                    "telefono_tienda": "",
                    "nombre_terminal": "Kiosco Autoservicio",
                    "tiempo_inactividad_seg": 60,
                    "tiempo_alerta_regresiva_seg": 10,
                    "modo_mantenimiento": False,
                    "pin_administrador_hash": Settings.ADMIN_PIN_HASH_FALLBACK,
                    "mensaje_mantenimiento": "Sistema en actualización, consulte en mostrador",
                }
            return {
                "nombre_tienda": row.nombre_tienda,
                "direccion_tienda": row.direccion_tienda,
                "telefono_tienda": row.telefono_tienda,
                "nombre_terminal": row.nombre_terminal,
                "tiempo_inactividad_seg": row.tiempo_inactividad_seg,
                "tiempo_alerta_regresiva_seg": row.tiempo_alerta_regresiva_seg,
                "modo_mantenimiento": bool(row.modo_mantenimiento),
                "pin_administrador_hash": row.pin_administrador_hash,
                "mensaje_mantenimiento": row.mensaje_mantenimiento,
            }

    def actualizar_modo_mantenimiento(self, activar: bool) -> bool:
        """Activa o desactiva el bloqueo por mantenimiento en base de datos."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE Configuracion_Kiosco SET modo_mantenimiento = ? WHERE id_config = 1",
                (1 if activar else 0,),
            )
            actualizado = cursor.rowcount > 0
            conn.commit()
            return actualizado

    def actualizar_temporizador_inactividad(
        self, tiempo_inactividad_seg: int, tiempo_alerta_seg: int
    ) -> bool:
        """Actualiza los umbrales de inactividad y cuenta regresiva del kiosco."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE Configuracion_Kiosco
                SET tiempo_inactividad_seg = ?, tiempo_alerta_regresiva_seg = ?
                WHERE id_config = 1
                """,
                (tiempo_inactividad_seg, tiempo_alerta_seg),
            )
            ok = cursor.rowcount > 0
            conn.commit()
            return ok

    def obtener_reporte_busquedas(
        self,
        fecha_inicio: str = None,
        fecha_fin: str = None,
        solo_sin_stock_o_resultados: bool = False,
    ) -> list[dict]:
        """Genera el ranking de términos, categorías e imágenes más buscados o demanda insatisfecha."""
        condiciones = ["1 = 1"]
        params = []
        if fecha_inicio:
            condiciones.append("CAST(fecha_evento AS DATE) >= ?")
            params.append(fecha_inicio)
        if fecha_fin:
            condiciones.append("CAST(fecha_evento AS DATE) <= ?")
            params.append(fecha_fin)
        if solo_sin_stock_o_resultados:
            condiciones.append("(tenia_stock = 0 OR tuvo_resultados = 0)")

        where_sql = " AND ".join(condiciones)
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT tipo_evento,
                       termino_o_clase_buscada,
                       COUNT(*) AS frecuencia,
                       SUM(CASE WHEN tenia_stock = 0 OR tuvo_resultados = 0 THEN 1 ELSE 0 END) AS eventos_insatisfechos
                FROM Logs_Actividad_IA_Busqueda
                WHERE {where_sql}
                GROUP BY tipo_evento, termino_o_clase_buscada
                ORDER BY frecuencia DESC, termino_o_clase_buscada ASC
                """,
                params,
            )
            return [
                {
                    "tipo_evento": r.tipo_evento,
                    "termino_o_clase": r.termino_o_clase_buscada,
                    "frecuencia": int(r.frecuencia),
                    "eventos_insatisfechos": int(r.eventos_insatisfechos),
                }
                for r in cursor.fetchall()
            ]

    def obtener_metricas_conversion_ia(
        self, fecha_inicio: str = None, fecha_fin: str = None
    ) -> dict:
        """Calcula el volumen de consultas a la IA, conversiones en ticket y tasa porcentual."""
        condiciones = ["tipo_evento IN ('IMAGEN_IA', 'RECOMENDACION_IA')"]
        params = []
        if fecha_inicio:
            condiciones.append("CAST(fecha_evento AS DATE) >= ?")
            params.append(fecha_inicio)
        if fecha_fin:
            condiciones.append("CAST(fecha_evento AS DATE) <= ?")
            params.append(fecha_fin)

        where_sql = " AND ".join(condiciones)
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT COUNT(*) AS total_consultas_ia,
                       SUM(CASE WHEN convertido_en_ticket = 1 THEN 1 ELSE 0 END) AS convertidos_en_ticket
                FROM Logs_Actividad_IA_Busqueda
                WHERE {where_sql}
                """,
                params,
            )
            row = cursor.fetchone()
            total = int(row.total_consultas_ia or 0)
            convertidos = int(row.convertidos_en_ticket or 0)
            tasa = round((convertidos / total) * 100.0, 2) if total > 0 else 0.0
            return {
                "total_consultas_ia": total,
                "productos_convertidos_en_ticket": convertidos,
                "tasa_conversion_porcentaje": tasa,
            }