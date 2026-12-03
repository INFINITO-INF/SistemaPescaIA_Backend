"""Lógica de negocio para búsqueda textual, autocompletado, categorías y filtros técnicos."""

from config.settings import Settings
from modules.busqueda_vision.repository import BusquedaRepository


class BusquedaService:
    """Coordina las operaciones de exploración y filtrado del catálogo de productos."""

    def __init__(self, repo: BusquedaRepository = None):
        """Inicializa el servicio con el repositorio de búsqueda."""
        self.repo = repo or BusquedaRepository()

    @staticmethod
    def validar_minimo_autocompletado(texto: str) -> bool:
        """Verifica que el texto ingresado cumpla la longitud mínima para sugerencias."""
        return len((texto or "").strip()) >= Settings.MIN_AUTOCOMPLETE_CHARS

    @staticmethod
    def _normalizar_termino(termino: str) -> str:
        """Elimina prefijos de sugerencia y espacios sobrantes del término de búsqueda."""
        texto = (termino or "").strip()
        if texto.lower().startswith("etiqueta:"):
            texto = texto.split(":", 1)[1].strip()
        return texto

    def buscar_por_texto(self, termino: str) -> dict:
        """Busca productos por nombre, marca, SKU o etiqueta técnica y registra analítica."""
        termino_limpio = self._normalizar_termino(termino)
        if not termino_limpio:
            return self.limpiar_campo_busqueda()

        filas = self.repo.buscar_productos_por_termino(termino_limpio)
        if not filas:
            if hasattr(self.repo, "registrar_log_busqueda"):
                self.repo.registrar_log_busqueda("TEXTO", termino_limpio, False, False)
            return {
                "termino_buscado": termino_limpio,
                "tuvo_resultados": False,
                "mensaje": "No se encontraron productos",
                "resultados": [],
                "categorias_sugeridas": self.listar_categorias_principales(),
            }

        resultados = [
            {
                "id_producto": r.id_producto,
                "sku": r.sku,
                "nombre": r.nombre,
                "marca": r.marca,
                "id_categoria": r.id_categoria,
                "categoria_nombre": r.categoria_nombre,
                "precio_regular": float(r.precio_unitario),
                "precio_vigente": float(
                    r.precio_promocion if r.precio_promocion is not None else r.precio_unitario
                ),
                "en_promocion": r.precio_promocion is not None,
                "stock_actual": r.stock_actual,
                "url_imagen": r.url_imagen_grupo,
            }
            for r in filas
        ]

        hay_stock = any(p["stock_actual"] > 0 for p in resultados)
        if hasattr(self.repo, "registrar_log_busqueda"):
            self.repo.registrar_log_busqueda(
                "TEXTO",
                termino_limpio,
                True,
                hay_stock,
                id_producto_detectado=resultados[0]["id_producto"],
            )

        return {
            "termino_buscado": termino_limpio,
            "tuvo_resultados": True,
            "mensaje": "Búsqueda exitosa",
            "resultados": resultados,
        }

    def autocompletar(self, texto_parcial: str) -> dict:
        """Genera sugerencias automáticas cuando se supera el umbral mínimo de caracteres."""
        texto_limpio = (texto_parcial or "").strip()
        if not self.validar_minimo_autocompletado(texto_limpio):
            return {"Autocompletado_activo": False, "sugerencias": []}

        sugerencias = self.repo.obtener_sugerencias_autocompletado(texto_limpio)
        return {"Autocompletado_activo": True, "sugerencias": sugerencias}

    def limpiar_campo_busqueda(self) -> dict:
        """Restablece el estado de búsqueda y devuelve el menú principal de categorías."""
        return {
            "termino_buscado": "",
            "resultados": [],
            "vista_restablecida": True,
            "categorias_principales": self.listar_categorias_principales(),
        }

    def listar_categorias_principales(self) -> list[dict]:
        """Retorna las categorías principales disponibles en el catálogo."""
        filas = self.repo.obtener_categorias_principales()
        return [
            {
                "id_categoria": r.id_categoria,
                "nombre": r.nombre,
                "descripcion": r.descripcion,
                "codigo_familia": getattr(r, "codigo_familia", None),
                "icono": getattr(r, "icono", None),
            }
            for r in filas
        ]

    def seleccionar_categoria(self, id_categoria: int) -> dict:
        """Filtra productos por categoría o subcategoría y registra la consulta para reportes."""
        productos = self.repo.obtener_productos_por_categoria(id_categoria)
        subcategorias = self.repo.obtener_subcategorias(id_categoria)

        lista_productos = [
            {
                "id_producto": p.id_producto,
                "sku": p.sku,
                "nombre": p.nombre,
                "marca": p.marca,
                "id_categoria": p.id_categoria,
                "categoria_nombre": p.categoria_nombre,
                "precio_regular": float(p.precio_unitario),
                "precio_vigente": float(
                    p.precio_promocion if p.precio_promocion is not None else p.precio_unitario
                ),
                "en_promocion": p.precio_promocion is not None,
                "stock_actual": p.stock_actual,
                "url_imagen": p.url_imagen_grupo,
            }
            for p in productos
        ]
        lista_subcategorias = [
            {
                "id_categoria": s.id_categoria,
                "nombre": s.nombre,
                "descripcion": s.descripcion,
                "codigo_familia": getattr(s, "codigo_familia", None),
                "icono": getattr(s, "icono", None),
            }
            for s in subcategorias
        ]

        if hasattr(self.repo, "registrar_log_busqueda") and hasattr(self.repo, "obtener_nombre_categoria"):
            nombre_cat = self.repo.obtener_nombre_categoria(id_categoria)
            if nombre_cat:
                self.repo.registrar_log_busqueda(
                    "CATEGORIA",
                    nombre_cat,
                    len(lista_productos) > 0,
                    any(p["stock_actual"] > 0 for p in lista_productos),
                    id_categoria_consultada=id_categoria,
                )

        return {
            "id_categoria_seleccionada": id_categoria,
            "subcategorias_disponibles": lista_subcategorias,
            "productos": lista_productos,
        }

    def volver_menu_principal_categorias(self) -> dict:
        """Devuelve la vista inicial con todas las categorías raíz del catálogo."""
        return {
            "vista": "MENU_PRINCIPAL_CATEGORIAS",
            "id_categoria_seleccionada": None,
            "categorias_principales": self.listar_categorias_principales(),
        }

    def obtener_opciones_filtros(self) -> dict:
        """Obtiene los valores únicos disponibles en base de datos para los filtros técnicos."""
        return self.repo.obtener_opciones_filtros_tecnicos()

    def filtrar_por_atributos_tecnicos(self, filtros: dict) -> dict:
        """Aplica filtros técnicos combinados sobre el catálogo de productos activos."""
        termino = self._normalizar_termino(filtros.get("termino")) or None
        id_categoria = int(filtros["id_categoria"]) if filtros.get("id_categoria") else None
        marca = (filtros.get("marca") or "").strip() or None
        resistencia_min = (
            float(filtros["resistencia_min_lb"])
            if filtros.get("resistencia_min_lb") not in (None, "")
            else None
        )
        resistencia_max = (
            float(filtros["resistencia_max_lb"])
            if filtros.get("resistencia_max_lb") not in (None, "")
            else None
        )
        peso_max = (
            float(filtros["peso_max_gr"])
            if filtros.get("peso_max_gr") not in (None, "")
            else None
        )
        precio_min = (
            float(filtros["precio_min"])
            if filtros.get("precio_min") not in (None, "")
            else None
        )
        precio_max = (
            float(filtros["precio_max"])
            if filtros.get("precio_max") not in (None, "")
            else None
        )
        potencia = (filtros.get("potencia") or "").strip() or None
        entorno = (filtros.get("entorno") or "").strip() or None

        filas = self.repo.filtrar_productos_multi_atributo(
            termino=termino,
            id_categoria=id_categoria,
            marca=marca,
            resistencia_min_lb=resistencia_min,
            resistencia_max_lb=resistencia_max,
            peso_max_gr=peso_max,
            precio_min=precio_min,
            precio_max=precio_max,
            potencia=potencia,
            entorno=entorno,
        )

        if not filas:
            return {
                "tuvo_resultados": False,
                "mensaje": "No hay coincidencias exactas para esa combinación de filtros técnicos",
                "habilitar_restablecer_filtros": True,
                "filtros_aplicados": filtros,
                "resultados": [],
            }

        resultados = [
            {
                "id_producto": r.id_producto,
                "sku": r.sku,
                "nombre": r.nombre,
                "marca": r.marca,
                "id_categoria": r.id_categoria,
                "categoria_nombre": r.categoria_nombre,
                "precio_regular": float(r.precio_unitario),
                "precio_vigente": float(
                    r.precio_promocion if r.precio_promocion is not None else r.precio_unitario
                ),
                "en_promocion": r.precio_promocion is not None,
                "stock_actual": r.stock_actual,
                "resistencia_min_lb": float(r.resistencia_min_lb) if r.resistencia_min_lb is not None else None,
                "resistencia_max_lb": float(r.resistencia_max_lb) if r.resistencia_max_lb is not None else None,
                "peso_gr": float(r.peso_gr) if r.peso_gr is not None else None,
                "potencia": r.potencia,
                "entorno_recomendado": r.entorno_recomendado,
                "url_imagen": r.url_imagen_grupo,
            }
            for r in filas
        ]
        return {
            "tuvo_resultados": True,
            "mensaje": "Filtrado técnico aplicado exitosamente",
            "habilitar_restablecer_filtros": True,
            "filtros_aplicados": filtros,
            "resultados": resultados,
        }