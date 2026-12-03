"""Repositorio de acceso a datos para recomendaciones, escenarios y compatibilidad técnica."""

from config.database import DatabaseConnection
from config.settings import Settings


class AsesorIARepository:
    """Gestiona consultas de fichas técnicas, candidatos similares, escenarios y trazabilidad IA."""

    def __init__(self, db: DatabaseConnection = None):
        """Inicializa el repositorio con la conexión a SQL Server."""
        self.db = db or DatabaseConnection()

    def obtener_datos_tecnicos_producto(self, id_producto: int) -> dict | None:
        """Obtiene la ficha técnica, guía base de categoría y etiquetas de un producto."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT p.id_producto, p.sku, p.nombre, p.marca, p.id_categoria,
                       c.nombre AS categoria, c.id_categoria_padre,
                       c.codigo_familia, c.guia_tecnica_base,
                       p.precio_unitario, p.precio_promocion, p.stock_actual,
                       p.descripcion_tecnica, p.resistencia_min_lb, p.resistencia_max_lb,
                       p.peso_gr, p.potencia, p.accion, p.entorno_recomendado,
                       COALESCE(ig.url_imagen, ?) AS url_imagen
                FROM Productos p
                INNER JOIN Categorias c ON p.id_categoria = c.id_categoria
                LEFT JOIN Imagenes_Grupo_Catalogo ig ON p.marca = ig.marca AND p.id_categoria = ig.id_categoria
                WHERE p.id_producto = ? AND p.activo = 1
                """,
                (Settings.DEFAULT_IMAGE_URL, id_producto),
            )
            prod = cursor.fetchone()
            if not prod:
                return None

            cursor.execute(
                """
                SELECT e.nombre_etiqueta, e.tipo_etiqueta
                FROM Etiquetas_Tecnicas e
                INNER JOIN Producto_Etiquetas pe ON e.id_etiqueta = pe.id_etiqueta
                WHERE pe.id_producto = ?
                """,
                (id_producto,),
            )
            etiquetas = [
                {"nombre": r.nombre_etiqueta, "tipo": r.tipo_etiqueta}
                for r in cursor.fetchall()
            ]

            return {
                "id_producto": prod.id_producto,
                "sku": prod.sku,
                "nombre": prod.nombre,
                "marca": prod.marca,
                "id_categoria": prod.id_categoria,
                "id_categoria_padre": prod.id_categoria_padre,
                "codigo_familia": prod.codigo_familia,
                "categoria": prod.categoria,
                "guia_tecnica_base": prod.guia_tecnica_base,
                "precio_vigente": float(
                    prod.precio_promocion if prod.precio_promocion is not None else prod.precio_unitario
                ),
                "stock_actual": prod.stock_actual,
                "descripcion_tecnica": prod.descripcion_tecnica,
                "resistencia_min_lb": float(prod.resistencia_min_lb) if prod.resistencia_min_lb is not None else None,
                "resistencia_max_lb": float(prod.resistencia_max_lb) if prod.resistencia_max_lb is not None else None,
                "peso_gr": float(prod.peso_gr) if prod.peso_gr is not None else None,
                "potencia": prod.potencia,
                "accion": prod.accion,
                "entorno_recomendado": prod.entorno_recomendado,
                "url_imagen": prod.url_imagen,
                "etiquetas": etiquetas,
            }

    def obtener_candidatos_similares_con_stock(
        self, id_producto: int, id_categoria: int, id_categoria_padre: int | None
    ) -> list[dict]:
        """Recupera productos alternativos con stock disponible dentro de la misma categoría o familia."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT p.id_producto, p.sku, p.nombre, p.marca, p.id_categoria,
                       c.nombre AS categoria,
                       p.precio_unitario, p.precio_promocion, p.stock_actual,
                       p.resistencia_min_lb, p.resistencia_max_lb, p.peso_gr,
                       p.potencia, p.entorno_recomendado,
                       COALESCE(ig.url_imagen, ?) AS url_imagen
                FROM Productos p
                INNER JOIN Categorias c ON p.id_categoria = c.id_categoria
                LEFT JOIN Imagenes_Grupo_Catalogo ig ON p.marca = ig.marca AND p.id_categoria = ig.id_categoria
                WHERE p.activo = 1
                  AND p.stock_actual > 0
                  AND p.id_producto <> ?
                  AND (p.id_categoria = ? OR (? IS NOT NULL AND c.id_categoria_padre = ?))
                """,
                (Settings.DEFAULT_IMAGE_URL, id_producto, id_categoria, id_categoria_padre, id_categoria_padre),
            )
            return [
                {
                    "id_producto": r.id_producto,
                    "sku": r.sku,
                    "nombre": r.nombre,
                    "marca": r.marca,
                    "categoria": r.categoria,
                    "precio_vigente": float(
                        r.precio_promocion if r.precio_promocion is not None else r.precio_unitario
                    ),
                    "stock_actual": r.stock_actual,
                    "resistencia_min_lb": float(r.resistencia_min_lb) if r.resistencia_min_lb is not None else None,
                    "resistencia_max_lb": float(r.resistencia_max_lb) if r.resistencia_max_lb is not None else None,
                    "peso_gr": float(r.peso_gr) if r.peso_gr is not None else None,
                    "potencia": r.potencia,
                    "entorno_recomendado": r.entorno_recomendado,
                    "url_imagen": r.url_imagen,
                }
                for r in cursor.fetchall()
            ]

    def listar_escenarios_pesca(self) -> list[dict]:
        """Lista todos los escenarios activos configurados en base de datos."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id_escenario, especie_objetivo, entorno, modalidad_recomendada,
                       potencia_recomendada, resistencia_sugerida_min_lb, resistencia_sugerida_max_lb
                FROM Escenarios_Pesca
                WHERE activo = 1
                ORDER BY id_escenario ASC
                """
            )
            return [
                {
                    "id_escenario": r.id_escenario,
                    "especie_objetivo": r.especie_objetivo,
                    "entorno": r.entorno,
                    "modalidad_recomendada": r.modalidad_recomendada,
                    "potencia_recomendada": r.potencia_recomendada,
                    "resistencia_min_lb": float(r.resistencia_sugerida_min_lb),
                    "resistencia_max_lb": float(r.resistencia_sugerida_max_lb),
                }
                for r in cursor.fetchall()
            ]

    def obtener_escenario_pesca(self, especie: str, entorno: str) -> dict | None:
        """Busca la regla de recomendación más próxima para una especie y entorno dados."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT TOP 1 id_escenario, especie_objetivo, entorno, modalidad_recomendada,
                       potencia_recomendada, resistencia_sugerida_min_lb,
                       resistencia_sugerida_max_lb, explicacion_base_ia
                FROM Escenarios_Pesca
                WHERE activo = 1
                  AND (LOWER(especie_objetivo) LIKE LOWER(?) OR LOWER(entorno) LIKE LOWER(?))
                ORDER BY
                    CASE
                        WHEN LOWER(especie_objetivo) = LOWER(?) AND LOWER(entorno) = LOWER(?) THEN 0
                        WHEN LOWER(especie_objetivo) = LOWER(?) THEN 1
                        ELSE 2
                    END
                """,
                (f"%{especie}%", f"%{entorno}%", especie, entorno, especie),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return {
                "id_escenario": row.id_escenario,
                "especie_objetivo": row.especie_objetivo,
                "entorno": row.entorno,
                "modalidad_recomendada": row.modalidad_recomendada,
                "potencia_recomendada": row.potencia_recomendada,
                "resistencia_min_lb": float(row.resistencia_sugerida_min_lb),
                "resistencia_max_lb": float(row.resistencia_sugerida_max_lb),
                "explicacion_base_ia": row.explicacion_base_ia,
            }

    def listar_todos_productos_para_recomendacion(self) -> list[dict]:
        """Extrae el catálogo activo con su código de familia para conformar equipos completos."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT p.id_producto, p.sku, p.nombre, p.marca, p.id_categoria,
                       COALESCE(c.codigo_familia, cp.codigo_familia) AS codigo_familia,
                       c.nombre AS categoria,
                       p.precio_unitario, p.precio_promocion, p.stock_actual,
                       p.resistencia_min_lb, p.resistencia_max_lb, p.peso_gr,
                       p.potencia, p.entorno_recomendado,
                       COALESCE(ig.url_imagen, ?) AS url_imagen
                FROM Productos p
                INNER JOIN Categorias c ON p.id_categoria = c.id_categoria
                LEFT JOIN Categorias cp ON c.id_categoria_padre = cp.id_categoria
                LEFT JOIN Imagenes_Grupo_Catalogo ig ON p.marca = ig.marca AND p.id_categoria = ig.id_categoria
                WHERE p.activo = 1
                ORDER BY p.id_producto ASC
                """,
                (Settings.DEFAULT_IMAGE_URL,),
            )
            return [
                {
                    "id_producto": r.id_producto,
                    "sku": r.sku,
                    "nombre": r.nombre,
                    "marca": r.marca,
                    "id_categoria": r.id_categoria,
                    "codigo_familia": r.codigo_familia,
                    "categoria": r.categoria,
                    "precio_vigente": float(
                        r.precio_promocion if r.precio_promocion is not None else r.precio_unitario
                    ),
                    "stock_actual": r.stock_actual,
                    "resistencia_min_lb": float(r.resistencia_min_lb) if r.resistencia_min_lb is not None else None,
                    "resistencia_max_lb": float(r.resistencia_max_lb) if r.resistencia_max_lb is not None else None,
                    "peso_gr": float(r.peso_gr) if r.peso_gr is not None else None,
                    "potencia": r.potencia,
                    "entorno_recomendado": r.entorno_recomendado,
                    "url_imagen": r.url_imagen,
                }
                for r in cursor.fetchall()
            ]

    def obtener_multiples_productos_por_ids(self, ids_productos: list[int]) -> list[dict]:
        """Recupera los atributos técnicos de una lista de productos para validar compatibilidad."""
        if not ids_productos:
            return []
        placeholders = ",".join("?" for _ in ids_productos)
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                f"""
                SELECT p.id_producto, p.sku, p.nombre, p.marca,
                       COALESCE(c.codigo_familia, cp.codigo_familia) AS codigo_familia,
                       c.nombre AS categoria,
                       p.resistencia_min_lb, p.resistencia_max_lb, p.peso_gr, p.potencia, p.accion
                FROM Productos p
                INNER JOIN Categorias c ON p.id_categoria = c.id_categoria
                LEFT JOIN Categorias cp ON c.id_categoria_padre = cp.id_categoria
                WHERE p.activo = 1 AND p.id_producto IN ({placeholders})
                """,
                ids_productos,
            )
            return [
                {
                    "id_producto": r.id_producto,
                    "sku": r.sku,
                    "nombre": r.nombre,
                    "marca": r.marca,
                    "codigo_familia": r.codigo_familia,
                    "categoria": r.categoria,
                    "resistencia_min_lb": float(r.resistencia_min_lb) if r.resistencia_min_lb is not None else None,
                    "resistencia_max_lb": float(r.resistencia_max_lb) if r.resistencia_max_lb is not None else None,
                    "peso_gr": float(r.peso_gr) if r.peso_gr is not None else None,
                    "potencia": r.potencia,
                    "accion": r.accion,
                }
                for r in cursor.fetchall()
            ]

    def registrar_interaccion_recomendacion_ia(
        self, termino: str, id_producto: int | None, tenia_stock: bool
    ) -> None:
        """Registra interacciones de recomendación para el cálculo de conversión de la IA."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO Logs_Actividad_IA_Busqueda
                    (tipo_evento, termino_o_clase_buscada, id_producto_detectado, tuvo_resultados, tenia_stock)
                VALUES ('RECOMENDACION_IA', ?, ?, 1, ?)
                """,
                (termino[:150], id_producto, int(tenia_stock)),
            )
            conn.commit()