"""Conector transversal de acceso a Microsoft SQL Server mediante ODBC."""

import pyodbc
from config.settings import Settings


class DatabaseConnection:
    """Administra la cadena de conexión y apertura de sesiones contra SQL Server."""

    def __init__(self, server: str = None, database: str = None):
        """Inicializa la conexión con parámetros personalizados o de entorno."""
        self.server = server or Settings.DB_SERVER
        self.database = database or Settings.DB_NAME
        self.connection_string = (
            f"DRIVER={{{Settings.ODBC_DRIVER}}};"
            f"SERVER={self.server};"
            f"DATABASE={self.database};"
            f"Trusted_Connection=yes;"
            f"TrustServerCertificate=yes;"
        )

    def get_connection(self) -> pyodbc.Connection:
        """Abre y devuelve una nueva conexión ODBC hacia la base de datos."""
        return pyodbc.connect(self.connection_string)