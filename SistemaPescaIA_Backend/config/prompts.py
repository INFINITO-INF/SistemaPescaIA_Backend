import json

class AIPromptTemplates:
    """Catálogo centralizado de prompts genéricos preparados para cada historia de IA."""

    SYSTEM_ROLE_PESCA = (
        "Eres un asesor técnico experto de una tienda especializada en materiales de pesca deportiva "
        "(agua dulce y mar). Responde siempre en español claro, preciso, en formato de texto estructurado "
        "sin inventar stock ni precios fuera de los datos proporcionados."
    )

    @staticmethod
    def prompt_explicacion_producto(datos_producto: dict) -> str:
        """US005: Prompt genérico + características del producto para generar resumen técnico."""
        return (
            "Genera una explicación técnica simplificada en formato de texto claro para un cliente de tienda de pesca.\n"
            "Incluye: 1) Para qué sirve el artículo, 2) Ventajas principales según sus especificaciones, "
            "y 3) Modalidad o entorno recomendado.\n"
            "Si faltan datos técnicos específicos, redacta una guía práctica basada en su categoría.\n\n"
            f"CARACTERÍSTICAS DEL PRODUCTO:\n{json.dumps(datos_producto, ensure_ascii=False, indent=2)}"
        )

    @staticmethod
    def prompt_comparativa_alternativos(producto_base: dict, alternativos: list[dict]) -> str:
        """US006: Prompt genérico para comparar el producto original frente a sus alternativos con stock."""
        return (
            "Compara brevemente el producto consultado frente a las opciones alternativas disponibles en stock.\n"
            "Destaca diferencias clave de precio, marca, resistencia o peso para ayudar al cliente a decidir.\n\n"
            f"PRODUCTO ORIGINAL:\n{json.dumps(producto_base, ensure_ascii=False, indent=2)}\n\n"
            f"ALTERNATIVOS DISPONIBLES EN STOCK:\n{json.dumps(alternativos, ensure_ascii=False, indent=2)}"
        )

    @staticmethod
    def prompt_recomendacion_escenario(especie: str, entorno: str, equipo_sugerido: dict, faltantes: list[str]) -> str:
        """US007: Prompt genérico para armar recomendación de equipo según tipo de pez y entorno."""
        return (
            f"Un cliente busca armar un equipo para pescar '{especie}' en el entorno '{entorno}'.\n"
            "Redacta una recomendación clara en texto explicando por qué el equipo sugerido del inventario "
            "es adecuado para esta especie y entorno. Si existen componentes faltantes cubiertos con alternativas, indícalo.\n\n"
            f"EQUIPO SELECCIONADO DE INVENTARIO:\n{json.dumps(equipo_sugerido, ensure_ascii=False, indent=2)}\n"
            f"COMPONENTES CUBIERTOS CON ALTERNATIVA: {faltantes}"
        )

    @staticmethod
    def prompt_analisis_compatibilidad(articulos: list[dict], es_compatible: bool, conflictos: list[str]) -> str:
        """US008: Prompt genérico para redactar diagnóstico de compatibilidad entre caña, carrete y línea."""
        estado = "COMPATIBLE Y BALANCEADO" if es_compatible else "INCOMPATIBLE"
        return (
            f"El motor de reglas determinó que el equipo seleccionado es {estado}.\n"
            "Explica al cliente en un párrafo breve y entendible la razón técnica y, si hay conflictos, "
            "qué especificación exacta debe cambiar para balancear su equipo.\n\n"
            f"ARTÍCULOS SELECCIONADOS:\n{json.dumps(articulos, ensure_ascii=False, indent=2)}\n"
            f"CONFLICTOS DETECTADOS: {conflictos}"
        )
