"""Cliente HTTP desacoplado para generación de texto mediante API de IA."""

import requests
from config.settings import Settings
from config.prompts import AIPromptTemplates


class GenericAIClient:
    """
    Cliente agnóstico de proveedor para generación de texto técnico.

    Si la variable de entorno ``PESCA_AI_API_KEY`` está definida, ejecuta la
    consulta contra el endpoint REST configurado. En ausencia de clave o ante
    fallas de red, responde de forma determinista con el motor local para
    preservar la continuidad operativa del kiosco.
    """

    def __init__(self, api_url: str = None, api_key: str = None, model: str = None):
        """Inicializa el cliente con credenciales explícitas o de entorno."""
        self.api_url = api_url or Settings.AI_API_URL
        self.api_key = api_key if api_key is not None else Settings.AI_API_KEY
        self.model = model or Settings.AI_MODEL

    def generar_respuesta_texto(self, prompt_usuario: str, fallback_texto: str) -> dict:
        """Envía el prompt a la API configurada o retorna la síntesis local determinista."""
        if not self.api_key:
            return {
                "texto_generado": fallback_texto,
                "modo_ia": "MOTOR_LOCAL",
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
                self.api_url,
                headers=headers,
                json=payload,
                timeout=Settings.AI_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            data = response.json()
            texto_api = data["choices"][0]["message"]["content"].strip()
            return {
                "texto_generado": texto_api or fallback_texto,
                "modo_ia": "API_EXTERNA",
                "modelo": self.model,
                "prompt_preparado": prompt_usuario,
            }
        except Exception:
            return {
                "texto_generado": fallback_texto,
                "modo_ia": "MOTOR_LOCAL_RESPALDO",
                "modelo": self.model,
                "prompt_preparado": prompt_usuario,
            }
