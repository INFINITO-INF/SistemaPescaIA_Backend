"""Configuración global de la aplicación del Kiosco Inteligente de Pesca."""

import os


class Settings:
    """Parámetros centralizados de entorno, base de datos, visión e IA."""

    APP_NAME = "Sistema Inteligente de Ayuda para Tienda de Pesca"
    APP_VERSION = os.getenv("PESCA_APP_VERSION", "1.0.0")
    APP_HOST = os.getenv("PESCA_APP_HOST", "127.0.0.1")
    APP_PORT = int(os.getenv("PESCA_APP_PORT", "5000"))
    APP_DEBUG = os.getenv("PESCA_APP_DEBUG", "false").lower() == "true"

    # Conexión a Microsoft SQL Server
    DB_SERVER = os.getenv("PESCA_DB_SERVER", "localhost")
    DB_NAME = os.getenv("PESCA_DB_NAME", "TiendaPescaIA_DB")
    ODBC_DRIVER = os.getenv("PESCA_ODBC_DRIVER", "ODBC Driver 17 for SQL Server")

    # Catálogo y búsqueda
    DEFAULT_IMAGE_URL = "/static/img/default_no_image.jpg"
    MIN_AUTOCOMPLETE_CHARS = int(os.getenv("PESCA_MIN_AUTOCOMPLETE_CHARS", "3"))

    # Visión artificial
    VISION_CONFIDENCE_THRESHOLD = float(os.getenv("PESCA_VISION_THRESHOLD", "75.0"))
    VISION_IMAGE_TARGET_SIZE = (224, 224)

    # Cliente de Inteligencia Artificial externa (compatible con API Chat Completions)
    AI_API_URL = os.getenv("PESCA_AI_API_URL", "https://api.openai.com/v1/chat/completions")
    AI_API_KEY = os.getenv("PESCA_AI_API_KEY", "")
    AI_MODEL = os.getenv("PESCA_AI_MODEL", "gpt-4o-mini")
    AI_TIMEOUT_SECONDS = int(os.getenv("PESCA_AI_TIMEOUT", "12"))

    # Respaldo de configuración de seguridad solo vía variable de entorno
    ADMIN_PIN_HASH_FALLBACK = os.getenv("PESCA_ADMIN_PIN_HASH", "")