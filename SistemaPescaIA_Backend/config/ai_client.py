import requests
from config.settings import Settings
from config.prompts import AIPromptTemplates

class GenericAIClient:
    """
    Cliente agnóstico de API de Inteligencia Artificial.
    - Si PESCA_AI_API_KEY está configurada: envía el prompt a la API REST configurada.
    - Si no hay API Key o ocurre timeout: usa el texto fallback determinista sin romper la app ni las pruebas.
    """

    def __init__(self, api_url: str = None, api_key: str = None, model: str = None):
        self.api_url = api_url or Settings.AI_API_URL
        self.api_key = api_key if api_key is not None else Settings.AI_API_KEY
        self.model = model or Settings.AI_MODEL

    def generar_respuesta_texto(self, prompt_usuario: str, fallback_texto: str) -> dict:
        """Ejecuta el prompt contra la API externa o retorna la respuesta local estructurada."""
        if not self.api_key:
            return {
                "texto_generado": fallback_texto,
                "modo_ia": "FALLBACK_LOCAL_PRE_API",
                "modelo": self.model,
                "prompt_preparado": prompt_usuario,
            }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": AIPromptTemplates.SYSTEM_ROLE_PESCA},
                {"role": "user", "content": prompt_usuario},
            ],
            "temperature": 0.4,
            "max_tokens": 350,
        }

        try:
            response = requests.post(
                self.api_url, headers=headers, json=payload, timeout=Settings.AI_TIMEOUT_SECONDS
            )
            response.raise_for_status()
            data = response.json()
            texto_api = data["choices"][0]["message"]["content"].strip()
            return {
                "texto_generado": texto_api or fallback_texto,
                "modo_ia": "API_EXTERNA_ACTIVA",
                "modelo": self.model,
                "prompt_preparado": prompt_usuario,
            }
        except Exception:
            return {
                "texto_generado": fallback_texto,
                "modo_ia": "FALLBACK_POR_ERROR_RED",
                "modelo": self.model,
                "prompt_preparado": prompt_usuario,
            }
