"""Lógica de negocio para gestión de catálogo, stock en tiempo real, fichas, etiquetas y cupones."""

from config.settings import Settings
from modules.catalogo_inventario.repository import CatalogoRepository


class CatalogoInventarioService:
    """Coordina las reglas de negocio del módulo de catálogo e inventario."""

    def __init__(self, repo: CatalogoRepository = None):
        """Inicializa el servicio con el repositorio de catálogo."""
        self.repo = repo or CatalogoRepository()

    def listar_resumen_productos(self) -> list[dict]:
        """Devuelve la lista completa de productos activos con su estado de stock y precios."""
        return self.repo.obtener_todos_los_productos_auditoria()

    def obtener_arbol_marca_categoria_productos(self) -> dict:
        """Agrupa los productos activos jerárquicamente por marca, categoría y SKU individual."""
        productos = self.repo.obtener_todos_los_productos_auditoria()
        arbol = {}
        for prod in productos:
            arbol.setdefault(prod["marca"], {}).setdefault(prod["categoria"], []).append(prod)
        return arbol

    # ------------------------------------------------------------------
    # Gestión de cupones y reglas de elegibilidad
    # ------------------------------------------------------------------

    def listar_cupones_disponibles(self) -> list[dict]:
        """Lista los cupones de descuento activos disponibles para asignación."""
        return self.repo.listar_cupones()

    def crear_nuevo_cupon(
        self, codigo: str, nombre: str, descripcion: str, tipo: str, valor: float
    ) -> dict:
        """Valida y registra un nuevo cupón de descuento en la base de datos."""
        codigo_limpio = (codigo or "").strip().upper()
        nombre_limpio = (nombre or "").strip()
        desc_limpia = (descripcion or "").strip()
        tipo_limpio = (tipo or "MONTO_FIJO").strip().upper()

        if not codigo_limpio or not nombre_limpio or not desc_limpia:
            return {
                "creado": False,
                "mensaje": "Nombre, código y descripción del cupón son obligatorios.",
            }
        if tipo_limpio not in ("MONTO_FIJO", "PORCENTAJE", "PROMO_2X1"):
            return {"creado": False, "mensaje": "Tipo de cupón no válido."}
        if float(valor) < 0:
            return {"creado": False, "mensaje": "El valor del descuento no puede ser negativo."}

        return self.repo.crear_cupon(codigo_limpio, nombre_limpio, desc_limpia, tipo_limpio, float(valor))

    @staticmethod
    def evaluar_elegibilidad_cupon(
        precio_unitario: float, tipo_descuento: str, valor_descuento: float
    ) -> dict:
        """
        Evalúa si un cupón es aplicable a un artículo según su tipo y precio regular.

        Reglas:
        - ``PROMO_2X1``: bonifica la unidad promocional a S/ 0.00.
        - ``MONTO_FIJO``: el precio regular debe ser estrictamente mayor al monto del descuento.
        - ``PORCENTAJE``: el porcentaje debe encontrarse en el rango abierto (0, 100).
        """
        precio = float(precio_unitario)
        valor = float(valor_descuento)

        if tipo_descuento == "PROMO_2X1":
            return {
                "elegible": True,
                "nuevo_precio_promocion": 0.00,
                "motivo": "Promoción 2x1 aplicada (unidad bonificada a S/ 0.00)",
            }

        if tipo_descuento == "MONTO_FIJO":
            if precio <= valor:
                return {
                    "elegible": False,
                    "nuevo_precio_promocion": None,
                    "motivo": (
                        f"Bloqueado: el producto cuesta S/ {precio:.2f} y el cupón descuenta S/ {valor:.2f}. "
                        f"Requiere un precio mayor a S/ {valor:.2f}."
                    ),
                }
            return {
                "elegible": True,
                "nuevo_precio_promocion": round(precio - valor, 2),
                "motivo": "Cupón de monto fijo aplicable",
            }

        if tipo_descuento == "PORCENTAJE":
            if valor <= 0 or valor >= 100:
                return {
                    "elegible": False,
                    "nuevo_precio_promocion": None,
                    "motivo": "El porcentaje debe ser mayor a 0% y menor al 100% (use PROMO_2X1 para S/ 0.00).",
                }
            nuevo = round(precio * (1.0 - (valor / 100.0)), 2)
            return {
                "elegible": True,
                "nuevo_precio_promocion": nuevo,
                "motivo": f"Descuento del {valor:.0f}% aplicable",
            }

        return {"elegible": False, "nuevo_precio_promocion": None, "motivo": "Tipo de cupón desconocido"}

    def aplicar_cupon_a_producto(self, id_producto: int, id_cupon: int | None) -> dict:
        """Asigna o remueve un cupón en un SKU individual validando las reglas de elegibilidad."""
        prod = self.repo.obtener_precios_producto(id_producto)
        if not prod:
            return {"aplicado": False, "mensaje": "Producto no encontrado"}

        if not id_cupon:
            self.repo.guardar_cupon_en_producto(id_producto, None, None)
            return {
                "aplicado": True,
                "id_producto": id_producto,
                "sku": prod.sku,
                "precio_regular": float(prod.precio_unitario),
                "precio_promocion": None,
                "mensaje": "Cupón removido; producto restaurado a su precio regular.",
            }

        cupon = self.repo.obtener_cupon_por_id(id_cupon)
        if not cupon:
            return {"aplicado": False, "mensaje": "El cupón seleccionado no existe"}

        evaluacion = self.evaluar_elegibilidad_cupon(
            float(prod.precio_unitario), cupon.tipo_descuento, float(cupon.valor_descuento)
        )
        if not evaluacion["elegible"]:
            return {
                "aplicado": False,
                "id_producto": id_producto,
                "sku": prod.sku,
                "mensaje": evaluacion["motivo"],
            }

        nuevo_precio = evaluacion["nuevo_precio_promocion"]
        self.repo.guardar_cupon_en_producto(id_producto, cupon.id_cupon, nuevo_precio)
        return {
            "aplicado": True,
            "id_producto": id_producto,
            "sku": prod.sku,
            "codigo_cupon": cupon.codigo_cupon,
            "precio_regular": float(prod.precio_unitario),
            "precio_promocion": nuevo_precio,
            "mensaje": f"Cupón {cupon.codigo_cupon} aplicado a {prod.sku}. Nuevo precio: S/ {nuevo_precio:.2f}",
        }

    # ------------------------------------------------------------------
    # Clasificación y etiquetado técnico (US009)
    # ------------------------------------------------------------------

    def listar_todas_las_etiquetas(self) -> list[dict]:
        """Obtiene todas las etiquetas técnicas normalizadas del catálogo."""
        return self.repo.obtener_catalogo_etiquetas()

    def crear_etiqueta_tecnica(
        self, nombre_etiqueta: str, tipo_etiqueta: str, palabras_clave: str = ""
    ) -> dict:
        """Valida y registra una nueva etiqueta técnica en la base de datos."""
        nombre = (nombre_etiqueta or "").strip()
        tipo = (tipo_etiqueta or "General").strip()
        if not nombre:
            return {"creada": False, "mensaje": "El nombre de la etiqueta es obligatorio"}
        return self.repo.crear_nueva_etiqueta(nombre, tipo, palabras_clave)

    @staticmethod
    def sugerir_etiquetas_desde_catalogo(
        descripcion_tecnica: str, catalogo_etiquetas: list[dict]
    ) -> list[dict]:
        """
        Analiza una descripción técnica y sugiere etiquetas normalizadas a partir
        del catálogo de etiquetas y sus palabras clave registradas.
        """
        if not descripcion_tecnica or not descripcion_tecnica.strip():
            return []

        texto = descripcion_tecnica.lower()
        sugeridas = []
        ids_vistos = set()

        for etiqueta in catalogo_etiquetas:
            id_etiqueta = etiqueta["id_etiqueta"]
            if id_etiqueta in ids_vistos:
                continue

            claves_raw = etiqueta.get("palabras_clave") or etiqueta.get("nombre_etiqueta", "")
            tokens = [t.strip().lower() for t in claves_raw.split(",") if t.strip()]
            nombre_norm = etiqueta.get("nombre_etiqueta", "").strip().lower()
            if nombre_norm and nombre_norm not in tokens:
                tokens.append(nombre_norm)

            if any(token in texto for token in tokens):
                sugeridas.append({
                    "id_etiqueta": id_etiqueta,
                    "nombre_etiqueta": etiqueta["nombre_etiqueta"],
                    "tipo_etiqueta": etiqueta["tipo_etiqueta"],
                })
                ids_vistos.add(id_etiqueta)

        return sugeridas

    def sugerir_etiquetas_ia(self, descripcion_tecnica: str) -> list[dict]:
        """Consulta las etiquetas normalizadas en la base de datos y sugiere coincidencias."""
        if not descripcion_tecnica or not descripcion_tecnica.strip():
            return []
        catalogo = self.repo.obtener_catalogo_etiquetas()
        return self.sugerir_etiquetas_desde_catalogo(descripcion_tecnica, catalogo)

    def asignar_etiqueta_manual(self, id_producto: int, id_etiqueta: int) -> dict:
        """Vincula manualmente una etiqueta técnica a un producto e indexa el cambio."""
        exito = self.repo.vincular_etiqueta_producto(id_producto, id_etiqueta)
        if not exito:
            return {"indexado": False, "mensaje": "Producto o etiqueta no válidos"}
        etiquetas_actuales = self.repo.obtener_etiquetas_por_producto(id_producto)
        return {
            "indexado": True,
            "id_producto": id_producto,
            "etiquetas_indexadas": etiquetas_actuales,
        }

    def actualizar_etiquetas_producto(self, id_producto: int, ids_etiquetas: list[int]) -> dict:
        """Actualiza el conjunto completo de etiquetas de un producto sin reiniciar el servicio."""
        exito = self.repo.reemplazar_etiquetas_producto(id_producto, ids_etiquetas)
        if not exito:
            return {"actualizado": False, "mensaje": "Producto no encontrado"}
        return {
            "actualizado": True,
            "indice_ia_sincronizado": True,
            "id_producto": id_producto,
            "etiquetas_vigentes": self.repo.obtener_etiquetas_por_producto(id_producto),
        }

    # ------------------------------------------------------------------
    # Disponibilidad de stock en tiempo real (US010)
    # ------------------------------------------------------------------

    @staticmethod
    def evaluar_regla_stock(stock_actual: int) -> dict:
        """Determina el estado visual y habilitación de compra a partir del stock físico."""
        if stock_actual > 0:
            return {
                "stock_actual": stock_actual,
                "leyenda": "Disponible en tienda",
                "indicador_color": "verde",
                "boton_agregar_habilitado": True,
            }
        return {
            "stock_actual": 0,
            "leyenda": "Agotado",
            "indicador_color": "rojo",
            "boton_agregar_habilitado": False,
        }

    def consultar_disponibilidad_tiempo_real(self, id_producto: int) -> dict | None:
        """Consulta el stock vigente de un producto directamente contra SQL Server."""
        fila = self.repo.obtener_stock_producto(id_producto)
        if not fila:
            return None
        estado = self.evaluar_regla_stock(fila.stock_actual)
        return {
            "id_producto": fila.id_producto,
            "sku": fila.sku,
            "nombre": fila.nombre,
            **estado,
        }

    # ------------------------------------------------------------------
    # Ficha técnica y galería de imágenes (US011)
    # ------------------------------------------------------------------

    def obtener_ficha_tecnica_y_galeria(self, id_producto: int) -> dict | None:
        """Construye la ficha técnica completa y galería de imágenes de un artículo."""
        prod = self.repo.obtener_detalle_producto(id_producto)
        if not prod:
            return None

        galeria = self.repo.obtener_imagenes_por_grupo_y_producto(
            prod.id_producto, prod.marca, prod.id_categoria
        )
        if not galeria:
            galeria = [
                {
                    "url_imagen": Settings.DEFAULT_IMAGE_URL,
                    "es_principal": True,
                    "resolucion": "1920x1080",
                    "leyenda": "Imagen referencial no disponible",
                    "origen": "Por Defecto",
                    "es_default": True,
                }
            ]

        precio_vigente = (
            float(prod.precio_promocion)
            if prod.precio_promocion is not None
            else float(prod.precio_unitario)
        )

        return {
            "id_producto": prod.id_producto,
            "sku": prod.sku,
            "nombre": prod.nombre,
            "marca": prod.marca,
            "id_categoria": prod.id_categoria,
            "categoria": prod.categoria,
            "precio_unitario": float(prod.precio_unitario),
            "precio_vigente": precio_vigente,
            "descripcion_tecnica": prod.descripcion_tecnica or "Especificaciones estándar de categoría",
            "especificaciones": {
                "resistencia_min_lb": float(prod.resistencia_min_lb) if prod.resistencia_min_lb is not None else None,
                "resistencia_max_lb": float(prod.resistencia_max_lb) if prod.resistencia_max_lb is not None else None,
                "peso_gr": float(prod.peso_gr) if prod.peso_gr is not None else None,
                "potencia": prod.potencia,
                "accion": prod.accion,
                "entorno_recomendado": prod.entorno_recomendado,
            },
            "inventario": self.evaluar_regla_stock(prod.stock_actual),
            "galeria_imagenes": galeria,
            "etiquetas": self.repo.obtener_etiquetas_por_producto(id_producto),
        }

    # ------------------------------------------------------------------
    # Sincronización e integridad de precios (US012)
    # ------------------------------------------------------------------

    @staticmethod
    def calcular_precio_vigente(precio_unitario: float, precio_promocion: float | None) -> dict:
        """Calcula el precio final de cobro en caja priorizando promociones válidas."""
        en_promo = precio_promocion is not None and precio_promocion < precio_unitario
        precio_final = float(precio_promocion) if en_promo else float(precio_unitario)
        return {
            "precio_regular": float(precio_unitario),
            "precio_promocion": float(precio_promocion) if en_promo else None,
            "precio_vigente_caja": precio_final,
            "en_promocion": en_promo,
        }

    def consultar_precio_sincronizado(self, id_producto: int) -> dict | None:
        """Consulta el precio actualizado de un producto directamente en la base de datos central."""
        fila = self.repo.obtener_precios_producto(id_producto)
        if not fila:
            return None
        info_precio = self.calcular_precio_vigente(fila.precio_unitario, fila.precio_promocion)
        return {
            "id_producto": fila.id_producto,
            "sku": fila.sku,
            "nombre": fila.nombre,
            **info_precio,
        }

    def verificar_integridad_precios_lista(self, items_lista: list[dict]) -> dict:
        """Revalida los precios unitarios de una lista de compra contra la base de datos central."""
        items_verificados = []
        subtotal_sincronizado = 0.0
        hubo_ajustes = False

        for item in items_lista:
            id_prod = item["id_producto"]
            cantidad = int(item.get("cantidad", 1))
            precio_en_sesion = float(item.get("precio_capturado", 0.0))

            datos_bd = self.consultar_precio_sincronizado(id_prod)
            if not datos_bd:
                continue

            precio_real_caja = datos_bd["precio_vigente_caja"]
            actualizado = round(precio_en_sesion, 2) != round(precio_real_caja, 2)
            if actualizado:
                hubo_ajustes = True

            subtotal_linea = round(precio_real_caja * cantidad, 2)
            subtotal_sincronizado = round(subtotal_sincronizado + subtotal_linea, 2)

            items_verificados.append({
                "id_producto": id_prod,
                "sku": datos_bd["sku"],
                "nombre": datos_bd["nombre"],
                "cantidad": cantidad,
                "precio_anterior": precio_en_sesion,
                "precio_regular_bd": datos_bd["precio_regular"],
                "en_promocion": datos_bd["en_promocion"],
                "precio_sincronizado_caja": precio_real_caja,
                "subtotal_linea": subtotal_linea,
                "fue_ajustado": actualizado,
            })

        return {
            "integridad_100_caja": True,
            "hubo_actualizacion_precios": hubo_ajustes,
            "total_sincronizado": subtotal_sincronizado,
            "items": items_verificados,
        }