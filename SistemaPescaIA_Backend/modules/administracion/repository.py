from config.database import DatabaseConnection

class AdministracionRepository:

    def __init__(self, db: DatabaseConnection = None):
        self.db = db or DatabaseConnection()

    def obtener_configuracion_kiosco(self) -> dict:
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT tiempo_inactividad_seg, tiempo_alerta_regresiva_seg,
                       modo_mantenimiento, pin_administrador_hash, mensaje_mantenimiento
                FROM Configuracion_Kiosco
                WHERE id_config = 1
                """
            )
            row = cursor.fetchone()
            if not row:
                return {
                    "tiempo_inactividad_seg": 60,
                    "tiempo_alerta_regresiva_seg": 10,
                    "modo_mantenimiento": False,
                    "pin_administrador_hash": "Nova56712",
                    "mensaje_mantenimiento": "Sistema en actualización, consulte en mostrador",
                }
            return {
                "tiempo_inactividad_seg": row.tiempo_inactividad_seg,
                "tiempo_alerta_regresiva_seg": row.tiempo_alerta_regresiva_seg,
                "modo_mantenimiento": bool(row.modo_mantenimiento),
                "pin_administrador_hash": row.pin_administrador_hash,
                "mensaje_mantenimiento": row.mensaje_mantenimiento,
            }

    def actualizar_modo_mantenimiento(self, activar: bool) -> bool:
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE Configuracion_Kiosco SET modo_mantenimiento = ? WHERE id_config = 1",
                (1 if activar else 0,),
            )
            actualizado = cursor.rowcount > 0
            conn.commit()
            return actualizado

    def actualizar_temporizador_inactividad(self, tiempo_inactividad_seg: int, tiempo_alerta_seg: int) -> bool:
#       US016: Guarda configuración de temporizador de inactividad en SQL Server.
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
        self, fecha_inicio: str = None, fecha_fin: str = None, solo_sin_stock_o_resultados: bool = False
    ) -> list[dict]:
#       TA18-02 / US018 (CA042 y CA043): Ranking de términos, categorías e imágenes o demanda insatisfecha.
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

    def obtener_metricas_conversion_ia(self, fecha_inicio: str = None, fecha_fin: str = None) -> dict:
#       TA19-02 / US019 (CA044 y CA045): Calcula consultas IA vs convertidas en ticket.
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