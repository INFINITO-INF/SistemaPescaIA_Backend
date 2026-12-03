"""Repositorio de acceso a datos para búsqueda textual, categorías, filtros y visión IA."""

from config.database import DatabaseConnection
from config.settings import Settings


class BusquedaRepository:
    """Ejecuta consultas SQL parametrizadas de búsqueda, navegación y clasificación visual."""

    def __init__(self, db: DatabaseConnection = None):
        """Inicializa el repositorio con la conexión a SQL Server."""
        self.db = db or DatabaseConnection()

    def buscar_productos_por_termino(self, termino: str) -> list:
        """Busca artículos activos por coincidencia en nombre, marca, SKU o etiqueta técnica."""
        patron = f"%{termino}%"
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT DISTINCT
                    p.id_producto, p.sku, p.nombre, p.marca, p.id_categoria,
                    c.nombre AS categoria_nombre,
                    p.precio_unitario, p.precio_promocion, p.stock_actual,
                    COALESCE(ip.url_imagen, ig.url_imagen, ?) AS url_imagen_grupo
                FROM Productos p
                INNER JOIN Categorias c ON p.id_categoria = c.id_categoria
                LEFT JOIN Producto_Etiquetas pe ON p.id_producto = pe.id_producto
                LEFT JOIN Etiquetas_Tecnicas et ON pe.id_etiqueta = et.id_etiqueta
                LEFT JOIN Imagenes_Grupo_Catalogo ig ON p.marca = ig.marca AND p.id_categoria = ig.id_categoria
                OUTER APPLY (
                    SELECT TOP 1 url_imagen
                    FROM Imagenes_Producto
                    WHERE id_producto = p.id_producto AND es_principal = 1
                    ORDER BY id_imagen ASC
                ) ip
                WHERE p.activo = 1
                  AND (
                      p.nombre LIKE ?
                      OR p.marca LIKE ?
                      OR p.sku LIKE ?
                      OR et.nombre_etiqueta LIKE ?
                  )
                ORDER BY p.nombre ASC
                """,
                (Settings.DEFAULT_IMAGE_URL, patron, patron, patron, patron),
            )
            return cursor.fetchall()

    def obtener_sugerencias_autocompletado(self, texto_parcial: str) -> list[str]:
        """Recupera hasta 6 sugerencias combinadas de productos y etiquetas técnicas."""
        patron = f"%{texto_parcial}%"
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT TOP 6 sugerencia FROM (
                    SELECT nombre AS sugerencia
                    FROM Productos
                    WHERE activo = 1 AND (nombre LIKE ? OR marca LIKE ? OR sku LIKE ?)
                    UNION
                    SELECT N'Etiqueta: ' + nombre_etiqueta AS sugerencia
                    FROM Etiquetas_Tecnicas
                    WHERE nombre_etiqueta LIKE ?
                ) AS sub
                ORDER BY sugerencia ASC
                """,
                (patron, patron, patron, patron),
            )
            return [r.sugerencia for r in cursor.fetchall()]

    def obtener_categorias_principales(self) -> list:
        """Lista las categorías raíz activas del catálogo."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id_categoria, nombre, descripcion, codigo_familia, icono
                FROM Categorias
                WHERE id_categoria_padre IS NULL AND activo = 1
                ORDER BY id_categoria ASC
                """
            )
            return cursor.fetchall()

    def obtener_subcategorias(self, id_categoria_padre: int) -> list:
        """Lista las subcategorías hijas activas asociadas a una categoría padre."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT id_categoria, nombre, descripcion, codigo_familia, icono
                FROM Categorias
                WHERE id_categoria_padre = ? AND activo = 1
                ORDER BY id_categoria ASC
                """,
                (id_categoria_padre,),
            )
            return cursor.fetchall()

    def obtener_nombre_categoria(self, id_categoria: int) -> str | None:
        """Obtiene el nombre descriptivo de una categoría por su identificador."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT nombre FROM Categorias WHERE id_categoria = ? AND activo = 1",
                (id_categoria,),
            )
            row = cursor.fetchone()
            return row.nombre if row else None

    def obtener_productos_por_categoria(self, id_categoria: int) -> list:
        """Lista los artículos activos pertenecientes a una categoría o sus subcategorías."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT p.id_producto, p.sku, p.nombre, p.marca, p.id_categoria,
                       c.nombre AS categoria_nombre, p.precio_unitario, p.precio_promocion, p.stock_actual,
                       COALESCE(ip.url_imagen, ig.url_imagen, ?) AS url_imagen_grupo
                FROM Productos p
                INNER JOIN Categorias c ON p.id_categoria = c.id_categoria
                LEFT JOIN Imagenes_Grupo_Catalogo ig ON p.marca = ig.marca AND p.id_categoria = ig.id_categoria
                OUTER APPLY (
                    SELECT TOP 1 url_imagen
                    FROM Imagenes_Producto
                    WHERE id_producto = p.id_producto AND es_principal = 1
                    ORDER BY id_imagen ASC
                ) ip
                WHERE p.activo = 1 AND (p.id_categoria = ? OR c.id_categoria_padre = ?)
                ORDER BY p.nombre ASC
                """,
                (Settings.DEFAULT_IMAGE_URL, id_categoria, id_categoria),
            )
            return cursor.fetchall()

    def filtrar_productos_multi_atributo(
        self,
        termino: str = None,
        id_categoria: int = None,
        marca: str = None,
        resistencia_min_lb: float = None,
        resistencia_max_lb: float = None,
        peso_max_gr: float = None,
        precio_min: float = None,
        precio_max: float = None,
        potencia: str = None,
        entorno: str = None,
    ) -> list:
        """Ejecuta una consulta parametrizada intersectando todos los filtros técnicos activos."""
        condiciones = ["p.activo = 1"]
        parametros = [Settings.DEFAULT_IMAGE_URL]

        if termino:
            patron = f"%{termino}%"
            condiciones.append(
                "(p.nombre LIKE ? OR p.marca LIKE ? OR p.sku LIKE ? OR et.nombre_etiqueta LIKE ?)"
            )
            parametros.extend([patron, patron, patron, patron])

        if id_categoria is not None:
            condiciones.append("(p.id_categoria = ? OR c.id_categoria_padre = ?)")
            parametros.extend([id_categoria, id_categoria])

        if marca:
            condiciones.append("p.marca = ?")
            parametros.append(marca)

        if resistencia_min_lb is not None:
            condiciones.append("p.resistencia_max_lb >= ?")
            parametros.append(resistencia_min_lb)

        if resistencia_max_lb is not None:
            condiciones.append("p.resistencia_min_lb <= ?")
            parametros.append(resistencia_max_lb)

        if peso_max_gr is not None:
            condiciones.append("p.peso_gr <= ?")
            parametros.append(peso_max_gr)

        if precio_min is not None:
            condiciones.append("COALESCE(p.precio_promocion, p.precio_unitario) >= ?")
            parametros.append(precio_min)

        if precio_max is not None:
            condiciones.append("COALESCE(p.precio_promocion, p.precio_unitario) <= ?")
            parametros.append(precio_max)

        if potencia:
            condiciones.append("p.potencia = ?")
            parametros.append(potencia)

        if entorno:
            condiciones.append("p.entorno_recomendado LIKE ?")
            parametros.append(f"%{entorno}%")

        where_sql = " AND ".join(condiciones)
        query = f"""
            SELECT DISTINCT
                p.id_producto, p.sku, p.nombre, p.marca, p.id_categoria,
                c.nombre AS categoria_nombre,
                p.precio_unitario, p.precio_promocion, p.stock_actual,
                p.resistencia_min_lb, p.resistencia_max_lb, p.peso_gr,
                p.potencia, p.entorno_recomendado,
                COALESCE(ip.url_imagen, ig.url_imagen, ?) AS url_imagen_grupo
            FROM Productos p
            INNER JOIN Categorias c ON p.id_categoria = c.id_categoria
            LEFT JOIN Producto_Etiquetas pe ON p.id_producto = pe.id_producto
            LEFT JOIN Etiquetas_Tecnicas et ON pe.id_etiqueta = et.id_etiqueta
            LEFT JOIN Imagenes_Grupo_Catalogo ig ON p.marca = ig.marca AND p.id_categoria = ig.id_categoria
            OUTER APPLY (
                SELECT TOP 1 url_imagen
                FROM Imagenes_Producto
                WHERE id_producto = p.id_producto AND es_principal = 1
                ORDER BY id_imagen ASC
            ) ip
            WHERE {where_sql}
            ORDER BY p.nombre ASC
        """
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, parametros)
            return cursor.fetchall()

    def obtener_opciones_filtros_tecnicos(self) -> dict:
        """Retorna los valores únicos disponibles en base de datos para poblar filtros técnicos."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT DISTINCT marca FROM Productos WHERE activo = 1 ORDER BY marca")
            marcas = [r.marca for r in cursor.fetchall()]

            cursor.execute(
                "SELECT DISTINCT potencia FROM Productos WHERE activo = 1 AND potencia IS NOT NULL ORDER BY potencia"
            )
            potencias = [r.potencia for r in cursor.fetchall()]

            cursor.execute(
                "SELECT DISTINCT entorno_recomendado FROM Productos WHERE activo = 1 AND entorno_recomendado IS NOT NULL ORDER BY entorno_recomendado"
            )
            entornos = [r.entorno_recomendado for r in cursor.fetchall()]

            return {"marcas": marcas, "potencias": potencias, "entornos": entornos}

    def obtener_clases_vision_activas(self) -> list[dict]:
        """Recupera la taxonomía de clasificación visual registrada en base de datos."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT clase_ia_vision, patron_referencia, sku_prioritario, confianza_referencia, descripcion
                FROM Clases_Vision_IA
                WHERE activo = 1
                ORDER BY
                    CASE WHEN sku_prioritario IS NOT NULL THEN 0 ELSE 1 END,
                    LEN(patron_referencia) DESC,
                    confianza_referencia DESC
                """
            )
            return [
                {
                    "clase_ia_vision": r.clase_ia_vision,
                    "patron_referencia": r.patron_referencia,
                    "sku_prioritario": r.sku_prioritario,
                    "confianza_referencia": float(r.confianza_referencia),
                    "descripcion": r.descripcion,
                }
                for r in cursor.fetchall()
            ]

    def buscar_productos_por_clase_vision(self, clase_ia: str, sku_especifico: str = None) -> list:
        """Consulta en inventario los productos asociados a una clase visual detectada."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            if sku_especifico:
                cursor.execute(
                    """
                    SELECT p.id_producto, p.sku, p.nombre, p.marca, p.id_categoria,
                           c.nombre AS categoria_nombre, p.precio_unitario, p.precio_promocion,
                           p.stock_actual, p.clase_ia_vision,
                           COALESCE(ig.url_imagen, ?) AS url_imagen_grupo
                    FROM Productos p
                    INNER JOIN Categorias c ON p.id_categoria = c.id_categoria
                    LEFT JOIN Imagenes_Grupo_Catalogo ig ON p.marca = ig.marca AND p.id_categoria = ig.id_categoria
                    WHERE p.activo = 1 AND p.sku = ?
                    """,
                    (Settings.DEFAULT_IMAGE_URL, sku_especifico),
                )
            else:
                cursor.execute(
                    """
                    SELECT p.id_producto, p.sku, p.nombre, p.marca, p.id_categoria,
                           c.nombre AS categoria_nombre, p.precio_unitario, p.precio_promocion,
                           p.stock_actual, p.clase_ia_vision,
                           COALESCE(ig.url_imagen, ?) AS url_imagen_grupo
                    FROM Productos p
                    INNER JOIN Categorias c ON p.id_categoria = c.id_categoria
                    LEFT JOIN Imagenes_Grupo_Catalogo ig ON p.marca = ig.marca AND p.id_categoria = ig.id_categoria
                    WHERE p.activo = 1 AND p.clase_ia_vision = ?
                    ORDER BY p.stock_actual DESC, p.nombre ASC
                    """,
                    (Settings.DEFAULT_IMAGE_URL, clase_ia),
                )
            return cursor.fetchall()

    def obtener_alternativos_disponibles_categoria(
        self, id_categoria: int, excluir_id_producto: int
    ) -> list:
        """Obtiene hasta cuatro productos equivalentes con existencias de la misma categoría."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT TOP 4 p.id_producto, p.sku, p.nombre, p.marca, p.id_categoria,
                       c.nombre AS categoria_nombre, p.precio_unitario, p.precio_promocion,
                       p.stock_actual, COALESCE(ig.url_imagen, ?) AS url_imagen_grupo
                FROM Productos p
                INNER JOIN Categorias c ON p.id_categoria = c.id_categoria
                LEFT JOIN Imagenes_Grupo_Catalogo ig ON p.marca = ig.marca AND p.id_categoria = ig.id_categoria
                WHERE p.activo = 1 AND p.id_categoria = ? AND p.id_producto <> ? AND p.stock_actual > 0
                ORDER BY p.stock_actual DESC
                """,
                (Settings.DEFAULT_IMAGE_URL, id_categoria, excluir_id_producto),
            )
            return cursor.fetchall()

    def registrar_log_busqueda(
        self,
        tipo_evento: str,
        termino_o_clase: str,
        tuvo_resultados: bool,
        tenia_stock: bool,
        id_categoria_consultada: int | None = None,
        id_producto_detectado: int | None = None,
    ) -> None:
        """Registra eventos de búsqueda textual o navegación por categoría para analítica administrativa."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO Logs_Actividad_IA_Busqueda
                    (tipo_evento, termino_o_clase_buscada, id_categoria_consultada,
                     id_producto_detectado, tuvo_resultados, tenia_stock)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    tipo_evento,
                    termino_o_clase[:150],
                    id_categoria_consultada,
                    id_producto_detectado,
                    int(tuvo_resultados),
                    int(tenia_stock),
                ),
            )
            conn.commit()

    def registrar_log_vision_ia(
        self,
        clase_detectada: str,
        id_producto_detectado: int | None,
        confianza: float,
        tuvo_resultados: bool,
        tenia_stock: bool,
        id_categoria_consultada: int | None = None,
    ) -> None:
        """Registra una clasificación visual en los logs de actividad para reportes y conversión."""
        with self.db.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO Logs_Actividad_IA_Busqueda
                    (tipo_evento, termino_o_clase_buscada, id_categoria_consultada,
                     id_producto_detectado, confianza_ia, tuvo_resultados, tenia_stock)
                VALUES ('IMAGEN_IA', ?, ?, ?, ?, ?, ?)
                """,
                (
                    clase_detectada,
                    id_categoria_consultada,
                    id_producto_detectado,
                    confianza,
                    int(tuvo_resultados),
                    int(tenia_stock),
                ),
            )
            conn.commit()