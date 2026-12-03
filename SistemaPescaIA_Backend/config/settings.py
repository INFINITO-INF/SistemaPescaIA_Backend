import os

class Settings:
#   Parámetros globales de configuración del monolito modular."
    DB_SERVER = os.getenv("PESCA_DB_SERVER", "localhost")
    DB_NAME = os.getenv("PESCA_DB_NAME", "TiendaPescaIA_DB")
    ODBC_DRIVER = os.getenv("PESCA_ODBC_DRIVER", "ODBC Driver 17 for SQL Server")
    DEFAULT_IMAGE_URL = "/static/img/default_no_image.jpg"
    MIN_AUTOCOMPLETE_CHARS = 3

    # Visión Artificial
    VISION_CONFIDENCE_THRESHOLD = 75.0
    VISION_IMAGE_TARGET_SIZE = (224, 224)

    # API Genérica de Inteligencia Artificial 
    AI_API_URL = os.getenv("PESCA_AI_API_URL", "https://api.openai.com/v1/chat/completions")
    AI_API_KEY = os.getenv("PESCA_AI_API_KEY", "")
    AI_MODEL = os.getenv("PESCA_AI_MODEL", "gpt-4o-mini")
    AI_TIMEOUT_SECONDS = int(os.getenv("PESCA_AI_TIMEOUT", "12"))