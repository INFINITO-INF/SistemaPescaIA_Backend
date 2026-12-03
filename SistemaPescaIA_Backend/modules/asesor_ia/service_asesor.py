"""Lógica de negocio del módulo Asesor IA: explicaciones, alternativos, escenarios y compatibilidad."""

import time
from config.ai_client import GenericAIClient
from config.prompts import AIPromptTemplates
from modules.asesor_ia.repository import AsesorIARepository


class AsesorIAService:
    """Provee asistencia técnica inteligente respaldada por reglas de negocio e inventario en BD."""

    ROLES_POR_FAMILIA = {
        "CANA": "caña",
        "CARRETE": "carrete",
        "LINEA": "linea",
        "SENUELO": "senuelo",
    }

    def __init__(self, repo: AsesorIARepository = None, ai_client: GenericAIClient = None):
        """Inicializa el servicio con el repositorio de asesoría y el cliente de IA."""
        self.repo = repo or AsesorIARepository()
        self.ai_client = ai_client or GenericAIClient()

    # ------------------------------------------------------------------
    # Explicación técnica simplificada (US005)
    # ------------------------------------------------------------------

    def construir_explicacion_simplificada(self, datos: dict) -> dict:
        """Genera un resumen técnico legible a partir de los atributos del producto."""
        inicio = time.perf_counter()
        nombre = datos["nombre"]
        categoria = datos["categoria"]
        marca = datos.get("marca") or "Genérica"
        desc = datos.get("descripcion_tecnica")
        potencia = datos.get("potencia")
        accion = datos.get("accion")
        r_min = datos.get("resistencia_min_lb")
        r_max = datos.get("resistencia_max_lb")
        peso = datos.get("peso_gr")
        entorno = datos.get("entorno_recomendado")
        etiquetas = datos.get("etiquetas") or []
        guia_bd = datos.get("guia_tecnica_base")

        tiene_datos_detallados = any([desc, potencia, accion, r_min, r_max])
        ventajas = []

        if not tiene_datos_detallados:
            guia_cat = guia_bd or f"Artículo de la categoría {categoria} diseñado para pesca deportiva."
            fallback_resumen = f"{nombre} ({marca}) pertenece a la categoría {categoria}. {guia_cat}"
            ventajas.append(f"Uso práctico y versátil dentro de la categoría {categoria}.")
            if peso:
                ventajas.append(f"Peso de referencia ({peso:g} g) adecuado para manipulación cómoda.")
            modalidad_recomendada = entorno or "Pesca recreativa general"
            nivel_detalle = "GUIA_GENERAL_CATEGORIA"
        else:
            partes = [f"El artículo {nombre} de la marca {marca} pertenece a {categoria}."]
            if desc:
                partes.append(desc)
            if potencia or accion:
                partes.append(f"Posee potencia {potencia or 'estándar'} y acción {accion or 'equilibrada'}.")
            if r_min is not None and r_max is not None:
                partes.append(f"Rango óptimo de línea: {r_min:g} a {r_max:g} lb.")
            fallback_resumen = " ".join(partes)

            if potencia:
                ventajas.append(f"Potencia {potencia}: control adecuado en capturas dentro de su rango.")
            if accion:
                ventajas.append(f"Acción {accion}: sensibilidad precisa en picada y lance.")
            if peso:
                ventajas.append(f"Peso de {peso:g} g que favorece jornadas prolongadas.")
            especies = [e["nombre"] for e in etiquetas if e["tipo"] == "Especie"]
            modalidades = [e["nombre"] for e in etiquetas if e["tipo"] == "Modalidad"]
            modalidad_recomendada = ", ".join(modalidades) if modalidades else (entorno or "Uso polivalente")
            if especies:
                ventajas.append(f"Recomendado para especies: {', '.join(especies)}.")
            nivel_detalle = "EXPLICACION_TECNICA_COMPLETA"

        prompt = AIPromptTemplates.prompt_explicacion_producto(datos)
        resp_ia = self.ai_client.generar_respuesta_texto(prompt, fallback_resumen)
        tiempo_ms = round((time.perf_counter() - inicio) * 1000, 3)

        return {
            "id_producto": datos["id_producto"],
            "sku": datos["sku"],
            "nombre": nombre,
            "categoria": categoria,
            "nivel_detalle": nivel_detalle,
            "resumen_legible": resp_ia["texto_generado"],
            "ventajas_clave": ventajas,
            "modalidad_recomendada": modalidad_recomendada,
            "entorno_sugerido": entorno or "Agua dulce y mar",
            "modo_ia": resp_ia["modo_ia"],
            "tiempo_generacion_ms": tiempo_ms,
        }

    def generar_explicacion_producto(self, id_producto: int) -> dict | None:
        """Consulta el producto en base de datos y retorna su explicación técnica simplificada."""
        datos = self.repo.obtener_datos_tecnicos_producto(id_producto)
        if not datos:
            return None
        return self.construir_explicacion_simplificada(datos)

    # ------------------------------------------------------------------
    # Recomendación de productos similares con stock (US006)
    # ------------------------------------------------------------------

    @staticmethod
    def calcular_puntaje_similitud(base: dict, candidato: dict) -> float:
        """Calcula un puntaje de afinidad (0 a 100) según categoría, potencia, entorno y precio."""
        puntaje = 40.0
        if base.get("potencia") and base.get("potencia") == candidato.get("potencia"):
            puntaje += 25.0
        if base.get("entorno_recomendado") and base.get("entorno_recomendado") == candidato.get("entorno_recomendado"):
            puntaje += 15.0

        precio_base = float(base.get("precio_vigente") or 1.0)
        precio_cand = float(candidato.get("precio_vigente") or 1.0)
        diff_relativa = abs(precio_base - precio_cand) / max(precio_base, 1.0)
        puntaje += max(0.0, 20.0 * (1.0 - diff_relativa))
        return round(min(puntaje, 100.0), 1)

    def recomendar_productos_similares(self, id_producto: int) -> dict | None:
        """Lista hasta cuatro alternativas con existencias disponibles y su cuadro comparativo."""
        base = self.repo.obtener_datos_tecnicos_producto(id_producto)
        if not base:
            return None

        candidatos = self.repo.obtener_candidatos_similares_con_stock(
            id_producto, base["id_categoria"], base["id_categoria_padre"]
        )

        rankeados = []
        for cand in candidatos:
            similitud = self.calcular_puntaje_similitud(base, cand)
            diff_precio = round(cand["precio_vigente"] - base["precio_vigente"], 2)
            diff_peso = (
                round(cand["peso_gr"] - base["peso_gr"], 2)
                if cand["peso_gr"] is not None and base["peso_gr"] is not None
                else None
            )
            rankeados.append({
                **cand,
                "porcentaje_similitud": similitud,
                "comparativa_vs_original": {
                    "diferencia_precio": diff_precio,
                    "etiqueta_precio": (
                        f"S/ {abs(diff_precio):.2f} más económico"
                        if diff_precio < 0
                        else (f"S/ {diff_precio:.2f} adicional" if diff_precio > 0 else "Mismo precio")
                    ),
                    "misma_marca": cand["marca"] == base["marca"],
                    "diferencia_peso_gr": diff_peso,
                    "stock_disponible": cand["stock_actual"],
                },
            })

        rankeados.sort(key=lambda item: item["porcentaje_similitud"], reverse=True)
        top_4 = rankeados[:4]

        fallback_texto = (
            f"Se encontraron {len(top_4)} alternativa(s) con stock disponible similares a {base['nombre']}."
            if top_4
            else f"No hay otros productos disponibles en la categoría {base['categoria']} en este momento."
        )
        prompt = AIPromptTemplates.prompt_comparativa_alternativos(base, top_4)
        resp_ia = self.ai_client.generar_respuesta_texto(prompt, fallback_texto)

        if top_4:
            self.repo.registrar_interaccion_recomendacion_ia(
                f"similares:{base['sku']}", top_4[0]["id_producto"], True
            )

        return {
            "producto_original": {
                "id_producto": base["id_producto"],
                "sku": base["sku"],
                "nombre": base["nombre"],
                "marca": base["marca"],
                "precio_vigente": base["precio_vigente"],
                "stock_actual": base["stock_actual"],
            },
            "total_alternativos": len(top_4),
            "alternativos": top_4,
            "analisis_comparativo_ia": resp_ia["texto_generado"],
            "modo_ia": resp_ia["modo_ia"],
        }

    # ------------------------------------------------------------------
    # Recomendación de equipo por especie y entorno (US007)
    # ------------------------------------------------------------------

    def listar_escenarios_disponibles(self) -> dict:
        """Retorna las especies y entornos configurados en base de datos para el asistente."""
        escenarios = self.repo.listar_escenarios_pesca()
        especies = []
        entornos = []
        for esc in escenarios:
            if esc["especie_objetivo"] not in especies:
                especies.append(esc["especie_objetivo"])
            if esc["entorno"] not in entornos:
                entornos.append(esc["entorno"])
        return {
            "escenarios": escenarios,
            "especies": especies,
            "entornos": entornos,
        }

    def recomendar_equipo_por_escenario(self, especie: str, entorno: str) -> dict:
        """Sugiere un conjunto de caña, carrete, línea y señuelo según especie y entorno."""
        especie_limpia = (especie or "Pesca variada").strip()
        entorno_limpio = (entorno or "Ambos").strip()

        regla = self.repo.obtener_escenario_pesca(especie_limpia, entorno_limpio)
        potencia_obj = regla["potencia_recomendada"] if regla else "Media"
        r_min_obj = regla["resistencia_min_lb"] if regla else 10.0
        r_max_obj = regla["resistencia_max_lb"] if regla else 22.0

        inventario = self.repo.listar_todos_productos_para_recomendacion()
        equipo = {}
        componentes_con_alternativa = []

        for cod_familia, rol_nombre in self.ROLES_POR_FAMILIA.items():
            items_fam = [p for p in inventario if p.get("codigo_familia") == cod_familia]

            ideales_con_stock = [
                p for p in items_fam
                if p["stock_actual"] > 0 and (
                    p.get("potencia") == potencia_obj
                    or (
                        p.get("potencia") is None
                        and p.get("resistencia_min_lb") is not None
                        and p.get("resistencia_max_lb") is not None
                        and p["resistencia_min_lb"] <= r_max_obj
                        and p["resistencia_max_lb"] >= r_min_obj
                    )
                )
            ]

            if ideales_con_stock:
                elegido = ideales_con_stock[0]
                equipo[rol_nombre] = {
                    **elegido,
                    "tipo_asignacion": "IDEAL_EN_STOCK",
                    "nota": "Coincide con el perfil técnico ideal y cuenta con existencias.",
                }
            else:
                disponibles_fam = [p for p in items_fam if p["stock_actual"] > 0]
                if disponibles_fam:
                    elegido = disponibles_fam[0]
                    componentes_con_alternativa.append(rol_nombre)
                    equipo[rol_nombre] = {
                        **elegido,
                        "tipo_asignacion": "ALTERNATIVA_POR_STOCK_PARCIAL",
                        "nota": (
                            f"El perfil ideal ({potencia_obj}) no tiene existencias; "
                            "se sugiere la alternativa disponible más cercana en inventario."
                        ),
                    }
                else:
                    componentes_con_alternativa.append(rol_nombre)
                    equipo[rol_nombre] = None

        disponibilidad_completa = len(componentes_con_alternativa) == 0
        fallback_texto = (
            regla["explicacion_base_ia"]
            if regla
            else (
                f"Equipo balanceado de potencia {potencia_obj} ({r_min_obj:g}-{r_max_obj:g} lb) "
                f"recomendado para {especie_limpia} en {entorno_limpio}."
            )
        )
        if not disponibilidad_completa:
            fallback_texto += (
                f" Nota de inventario: para {', '.join(componentes_con_alternativa)} "
                "se incluyó la alternativa más cercana disponible en tienda."
            )

        prompt = AIPromptTemplates.prompt_recomendacion_escenario(
            especie_limpia, entorno_limpio, equipo, componentes_con_alternativa
        )
        resp_ia = self.ai_client.generar_respuesta_texto(prompt, fallback_texto)

        primer_prod = next((v["id_producto"] for v in equipo.values() if v), None)
        self.repo.registrar_interaccion_recomendacion_ia(
            f"escenario:{especie_limpia}|{entorno_limpio}", primer_prod, disponibilidad_completa
        )

        return {
            "especie_objetivo": especie_limpia,
            "entorno": entorno_limpio,
            "perfil_tecnico_sugerido": {
                "potencia": potencia_obj,
                "resistencia_rango_lb": f"{r_min_obj:g} - {r_max_obj:g} lb",
            },
            "disponibilidad_completa": disponibilidad_completa,
            "componentes_cubiertos_con_alternativa": componentes_con_alternativa,
            "equipo_recomendado": equipo,
            "recomendacion_ia": resp_ia["texto_generado"],
            "modo_ia": resp_ia["modo_ia"],
        }

    # ------------------------------------------------------------------
    # Verificador de compatibilidad técnica (US008)
    # ------------------------------------------------------------------

    @staticmethod
    def evaluar_reglas_compatibilidad(articulos: list[dict]) -> dict:
        """Evalúa intersección de rangos de resistencia en libras y coherencia de potencia."""
        if len(articulos) < 2:
            return {
                "compatible": False,
                "indicador_color": "amarillo",
                "estado_leyenda": "Seleccione al menos 2 artículos",
                "conflictos": ["Se requieren mínimo 2 artículos para evaluar compatibilidad."],
                "sugerencias_ajuste": ["Añade una caña, carrete o línea adicional para validar el balance."],
            }

        articulos_con_rango = [
            a for a in articulos
            if a.get("resistencia_min_lb") is not None and a.get("resistencia_max_lb") is not None
        ]

        conflictos = []
        sugerencias = []

        if len(articulos_con_rango) >= 2:
            max_de_minimos = max(a["resistencia_min_lb"] for a in articulos_con_rango)
            min_de_maximos = min(a["resistencia_max_lb"] for a in articulos_con_rango)

            if max_de_minimos > min_de_maximos:
                mas_ligero = min(articulos_con_rango, key=lambda a: a["resistencia_max_lb"])
                mas_pesado = max(articulos_con_rango, key=lambda a: a["resistencia_min_lb"])
                conflictos.append(
                    f"Conflicto de resistencia: '{mas_pesado['nombre']}' trabaja desde "
                    f"{mas_pesado['resistencia_min_lb']:g} lb, superando el límite máximo de "
                    f"'{mas_ligero['nombre']}' ({mas_ligero['resistencia_max_lb']:g} lb)."
                )
                sugerencias.append(
                    f"Reemplaza el componente pesado por una resistencia dentro del rango "
                    f"{mas_ligero['resistencia_min_lb']:g}-{mas_ligero['resistencia_max_lb']:g} lb, "
                    f"o selecciona una caña de potencia {mas_pesado.get('potencia') or 'superior'}."
                )

        potencias = {a.get("potencia") for a in articulos if a.get("potencia")}
        if "Ultraligera" in potencias and "Pesada" in potencias:
            msg = "Desbalance de potencia: no se recomienda combinar componentes 'Ultraligera' con 'Pesada'."
            if msg not in conflictos:
                conflictos.append(msg)
                sugerencias.append("Equilibra las potencias utilizando componentes del mismo rango técnico.")

        es_compatible = len(conflictos) == 0
        return {
            "compatible": es_compatible,
            "indicador_color": "verde" if es_compatible else "rojo",
            "estado_leyenda": (
                "Equipo Compatible y Balanceado"
                if es_compatible
                else "Alerta de Incompatibilidad Técnica"
            ),
            "conflictos": conflictos,
            "sugerencias_ajuste": sugerencias,
        }

    def verificar_compatibilidad_equipo(self, ids_productos: list[int]) -> dict:
        """Recupera los artículos seleccionados y emite el diagnóstico de compatibilidad técnica."""
        articulos = self.repo.obtener_multiples_productos_por_ids(ids_productos)
        eval_reglas = self.evaluar_reglas_compatibilidad(articulos)

        fallback_diag = (
            "Todos los artículos seleccionados comparten un rango de resistencia y potencia balanceado."
            if eval_reglas["compatible"]
            else f"{' '.join(eval_reglas['conflictos'])} Recomendación: {' '.join(eval_reglas['sugerencias_ajuste'])}"
        )
        prompt = AIPromptTemplates.prompt_analisis_compatibilidad(
            articulos, eval_reglas["compatible"], eval_reglas["conflictos"]
        )
        resp_ia = self.ai_client.generar_respuesta_texto(prompt, fallback_diag)

        return {
            **eval_reglas,
            "articulos_evaluados": articulos,
            "diagnostico_ia": resp_ia["texto_generado"],
            "modo_ia": resp_ia["modo_ia"],
        }