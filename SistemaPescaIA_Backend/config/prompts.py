"""Plantillas estructuradas de prompts para el módulo de Asesoría con IA."""

import json


class AIPromptTemplates:
    """Catálogo centralizado de instrucciones enviadas al proveedor de IA."""

    SYSTEM_ROLE_PESCA = (
        "Eres un asesor técnico especializado de una tienda de equipos de pesca deportiva "
        "(agua dulce y mar). Responde siempre en español claro y técnico, en texto estructurado, "
        "utilizando estrictamente los datos de inventario y precios proporcionados."
    )

    @staticmethod
    def prompt_explicacion_producto(datos_producto: dict) -> str:
        """Construye el prompt para generar una explicación técnica simplificada de un producto."""
        return (
            "Genera una explicación técnica simplificada en español claro para un cliente de tienda de pesca.\n"
            "Incluye: 1) Uso principal del artículo, 2) Ventajas clave según sus especificaciones "
            "y 3) Modalidad o entorno recomendado.\n"
            "Si faltan especificaciones detalladas, ofrece una guía práctica basada en su categoría.\n\n"
            f"ESPECIFICACIONES DEL PRODUCTO:\n{json.dumps(datos_producto, ensure_ascii=False, indent=2)}"
        )

    @staticmethod
    def prompt_comparativa_alternativos(producto_base: dict, alternativos: list[dict]) -> str:
        """Construye el prompt para comparar un artículo frente a sus alternativos disponibles."""
        return (
            "Compara brevemente el producto consultado frente a las opciones alternativas con stock disponible.\n"
            "Destaca diferencias clave en precio, marca, resistencia o peso para apoyar la decisión de compra.\n\n"
            f"PRODUCTO CONSULTADO:\n{json.dumps(producto_base, ensure_ascii=False, indent=2)}\n\n"
            f"ALTERNATIVOS CON STOCK DISPONIBLE:\n{json.dumps(alternativos, ensure_ascii=False, indent=2)}"
        )

    @staticmethod
    def prompt_recomendacion_escenario(
        especie: str, entorno: str, equipo_sugerido: dict, faltantes: list[str]
    ) -> str:
        """Construye el prompt para recomendar un equipo completo según especie y entorno."""
        return (
            f"Un cliente busca armar un equipo para pescar '{especie}' en el entorno '{entorno}'.\n"
            "Redacta una recomendación clara explicando por qué el equipo sugerido del inventario "
            "se ajusta a esta especie y entorno. Si algún componente fue cubierto con una alternativa "
            "por falta de existencias del perfil ideal, indícalo explícitamente.\n\n"
            f"EQUIPO SELECCIONADO DEL INVENTARIO:\n{json.dumps(equipo_sugerido, ensure_ascii=False, indent=2)}\n"
            f"COMPONENTES CUBIERTOS CON ALTERNATIVA: {faltantes}"
        )

    @staticmethod
    def prompt_analisis_compatibilidad(
        articulos: list[dict], es_compatible: bool, conflictos: list[str]
    ) -> str:
        """Construye el prompt para explicar el diagnóstico técnico de compatibilidad."""
        estado = "COMPATIBLE Y BALANCEADO" if es_compatible else "INCOMPATIBLE"
        return (
            f"El motor de reglas determinó que el conjunto seleccionado es {estado}.\n"
            "Explica al cliente en un párrafo breve la razón técnica y, si existen conflictos, "
            "qué parámetro exacto debe ajustar para equilibrar su equipo.\n\n"
            f"ARTÍCULOS EVALUADOS:\n{json.dumps(articulos, ensure_ascii=False, indent=2)}\n"
            f"CONFLICTOS DETECTADOS: {conflictos}"
        )
