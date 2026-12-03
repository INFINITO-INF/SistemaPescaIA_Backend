# Sistema Inteligente de Ayuda para Tienda de Pesca

Aplicación monolítica modular en Python (Flask + Microsoft SQL Server) diseñada para kioscos de autoservicio en tienda de pesca. Integra búsqueda por texto y categorías, filtros técnicos multi-atributo, identificación visual de productos, asesoría inteligente de equipos y compatibilidad, carrito temporal con código QR y panel administrativo protegido por PIN.

## Arquitectura Modular

- `SistemaPescaIA_Backend/app.py`: Factoría Flask, registro de blueprints y control de modo mantenimiento.
- `SistemaPescaIA_Backend/config/`: Configuración por variables de entorno (`settings.py`), conector ODBC (`database.py`), plantillas de prompts (`prompts.py`) y cliente de IA (`ai_client.py`).
- `SistemaPescaIA_Backend/database/TiendaPescaIA_DB.sql`: Script DDL/DML completo para Microsoft SQL Server con índices, restricciones de integridad y carga base para operación y pruebas.
- `SistemaPescaIA_Backend/modules/`:
  - `catalogo_inventario`: Gestión de catálogo, stock en tiempo real, fichas técnicas, imágenes grupales/individuales, etiquetas y cupones modulares.
  - `busqueda_vision`: Búsqueda textual, autocompletado, navegación jerárquica de categorías, filtros técnicos y clasificación visual vinculada a inventario.
  - `asesor_ia`: Explicaciones técnicas simplificadas, productos similares con stock, recomendador por especie/entorno y validador de compatibilidad.
  - `pedidos_tickets`: Sesiones temporales de carrito, ajuste con tope de stock, emisión de tickets con código QR y purga por inactividad.
  - `administracion`: Autenticación por PIN (hash SHA-256), modo mantenimiento, temporizador de inactividad y reportes de demanda/conversión IA.
- `SistemaPescaIA_Backend/Templates/` y `Static/`: Interfaz pública del kiosco (`/`) y panel administrativo (`/admin`).

## Configuración Inicial

1. **Base de datos (Microsoft SQL Server)**:
   Ejecutar el script `SistemaPescaIA_Backend/database/TiendaPescaIA_DB.sql` en SSMS o `sqlcmd`.
   - Credencial inicial de administración para el entorno de pruebas: PIN `1234` (almacenado en base de datos como hash SHA-256).

2. **Variables de entorno opcionales**:
   - `PESCA_DB_SERVER` (por defecto: `localhost`)
   - `PESCA_DB_NAME` (por defecto: `TiendaPescaIA_DB`)
   - `PESCA_ODBC_DRIVER` (por defecto: `ODBC Driver 17 for SQL Server`)
   - `PESCA_AI_API_KEY`, `PESCA_AI_API_URL`, `PESCA_AI_MODEL` (si no se define clave, opera con el motor local determinista)
   - `PESCA_APP_HOST`, `PESCA_APP_PORT`, `PESCA_APP_DEBUG`

3. **Ejecución de la aplicación**:
   ```powershell
   cd SistemaPescaIA_Backend
   python app.py
   ```

## Ejecución de la Suite de Pruebas

La suite está organizada en cuatro niveles mediante marcadores de `pytest`:

```powershell
cd SistemaPescaIA_Backend

# 1. Pruebas Unitarias (lógica pura sin SQL Server)
pytest -m unit

# 2. Pruebas de Integración (servicios + SQL Server)
pytest -m integration

# 3. Pruebas de Sistema extremo a extremo (E2E)
pytest -m system

# 4. Pruebas de Aceptación (CA001 - CA045)
pytest -m acceptance

# Suite completa
pytest
```