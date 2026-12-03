-- =============================================================================
-- PROYECTO    : Sistema Inteligente de Ayuda para Tienda de Pesca
-- MOTOR BD    : Microsoft SQL Server (T-SQL)
-- ARQUITECTURA: Monolito Modular (catalogo_inventario, busqueda_vision,
--               asesor_ia, pedidos_tickets, administracion)
-- PROPOSITO   : Definicion formal de esquema relacional, restricciones de
--               integridad, indices de consulta y carga de datos base para
--               entorno de pruebas (Unitarias, Integracion, Sistema y Aceptacion).
-- =============================================================================

USE master;
GO

IF EXISTS (SELECT name FROM sys.databases WHERE name = N'TiendaPescaIA_DB')
BEGIN
    ALTER DATABASE TiendaPescaIA_DB SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE TiendaPescaIA_DB;
END
GO

CREATE DATABASE TiendaPescaIA_DB;
GO

USE TiendaPescaIA_DB;
GO

-- =============================================================================
-- MODULO 1: catalogo_inventario (EPIC03: US009, US010, US011, US012)
-- =============================================================================

-- 1. Categorias y Subcategorias Jerarquicas (US002, US005, US007)
CREATE TABLE Categorias (
    id_categoria        INT IDENTITY(1,1) PRIMARY KEY,
    nombre              NVARCHAR(100) NOT NULL,
    descripcion         NVARCHAR(255) NULL,
    id_categoria_padre  INT NULL,
    codigo_familia      VARCHAR(30) NULL,
    icono               NVARCHAR(16) NULL,
    guia_tecnica_base   NVARCHAR(500) NULL,
    activo              BIT NOT NULL DEFAULT 1,
    CONSTRAINT FK_Categorias_Padre
        FOREIGN KEY (id_categoria_padre) REFERENCES Categorias(id_categoria)
);

-- 2. Cupones Modulares de Descuento (US012 y gestion promocional)
CREATE TABLE Cupones_Descuento (
    id_cupon            INT IDENTITY(1,1) PRIMARY KEY,
    codigo_cupon        VARCHAR(30) NOT NULL UNIQUE,
    nombre_cupon        NVARCHAR(100) NOT NULL,
    descripcion_accion  NVARCHAR(255) NOT NULL,
    tipo_descuento      VARCHAR(25) NOT NULL
        CONSTRAINT CK_Cupones_Tipo
        CHECK (tipo_descuento IN ('MONTO_FIJO', 'PORCENTAJE', 'PROMO_2X1')),
    valor_descuento     DECIMAL(10,2) NOT NULL
        CONSTRAINT CK_Cupones_Valor CHECK (valor_descuento >= 0),
    activo              BIT NOT NULL DEFAULT 1,
    fecha_creacion      DATETIME NOT NULL DEFAULT GETDATE()
);

-- 3. Catalogo Principal de Productos (US001-US012)
CREATE TABLE Productos (
    id_producto          INT IDENTITY(1,1) PRIMARY KEY,
    sku                  VARCHAR(30) NOT NULL UNIQUE,
    nombre               NVARCHAR(150) NOT NULL,
    marca                NVARCHAR(80) NOT NULL,
    id_categoria         INT NOT NULL,
    precio_unitario      DECIMAL(10,2) NOT NULL
        CONSTRAINT CK_Productos_PrecioUnitario CHECK (precio_unitario >= 0),
    precio_promocion     DECIMAL(10,2) NULL
        CONSTRAINT CK_Productos_PrecioPromocion CHECK (precio_promocion >= 0),
    id_cupon_aplicado    INT NULL,
    stock_actual         INT NOT NULL DEFAULT 0
        CONSTRAINT CK_Productos_StockActual CHECK (stock_actual >= 0),
    descripcion_tecnica  NVARCHAR(MAX) NULL,
    resistencia_min_lb   DECIMAL(6,2) NULL
        CONSTRAINT CK_Productos_ResistenciaMin CHECK (resistencia_min_lb >= 0),
    resistencia_max_lb   DECIMAL(6,2) NULL
        CONSTRAINT CK_Productos_ResistenciaMax CHECK (resistencia_max_lb >= 0),
    peso_gr              DECIMAL(6,2) NULL
        CONSTRAINT CK_Productos_Peso CHECK (peso_gr >= 0),
    potencia             VARCHAR(40) NULL,
    accion               VARCHAR(40) NULL,
    entorno_recomendado  VARCHAR(50) NULL,
    clase_ia_vision      VARCHAR(80) NULL,
    fecha_actualizacion  DATETIME NOT NULL DEFAULT GETDATE(),
    activo               BIT NOT NULL DEFAULT 1,
    CONSTRAINT CK_Productos_RangoResistencia
        CHECK (
            resistencia_min_lb IS NULL
            OR resistencia_max_lb IS NULL
            OR resistencia_max_lb >= resistencia_min_lb
        ),
    CONSTRAINT FK_Productos_Categorias
        FOREIGN KEY (id_categoria) REFERENCES Categorias(id_categoria),
    CONSTRAINT FK_Productos_Cupones
        FOREIGN KEY (id_cupon_aplicado) REFERENCES Cupones_Descuento(id_cupon)
);

-- 4. Imagenes Grupales del Catalogo por Marca y Categoria (US011)
CREATE TABLE Imagenes_Grupo_Catalogo (
    id_imagen_grupo  INT IDENTITY(1,1) PRIMARY KEY,
    marca            NVARCHAR(80) NOT NULL,
    id_categoria     INT NOT NULL,
    url_imagen       NVARCHAR(300) NOT NULL,
    resolucion       VARCHAR(30) NOT NULL DEFAULT '1920x1080',
    CONSTRAINT UQ_Imagen_Marca_Categoria UNIQUE (marca, id_categoria),
    CONSTRAINT FK_ImgGrupo_Categoria
        FOREIGN KEY (id_categoria) REFERENCES Categorias(id_categoria) ON DELETE CASCADE
);

-- 5. Imagenes Individuales y Galeria Secundaria por Producto (US011: CA027)
CREATE TABLE Imagenes_Producto (
    id_imagen     INT IDENTITY(1,1) PRIMARY KEY,
    id_producto   INT NOT NULL,
    url_imagen    NVARCHAR(300) NOT NULL,
    es_principal  BIT NOT NULL DEFAULT 0,
    resolucion    VARCHAR(30) NULL DEFAULT '1920x1080',
    CONSTRAINT FK_Imagenes_Producto
        FOREIGN KEY (id_producto) REFERENCES Productos(id_producto) ON DELETE CASCADE
);

-- 6. Etiquetas Tecnicas y Palabras Clave de Clasificacion (US001, US009)
CREATE TABLE Etiquetas_Tecnicas (
    id_etiqueta      INT IDENTITY(1,1) PRIMARY KEY,
    nombre_etiqueta  NVARCHAR(80) NOT NULL UNIQUE,
    tipo_etiqueta    VARCHAR(50) NOT NULL,
    palabras_clave   NVARCHAR(300) NULL
);

-- 7. Relacion N:M entre Productos y Etiquetas Tecnicas
CREATE TABLE Producto_Etiquetas (
    id_producto  INT NOT NULL,
    id_etiqueta  INT NOT NULL,
    PRIMARY KEY (id_producto, id_etiqueta),
    CONSTRAINT FK_ProdEtiq_Producto
        FOREIGN KEY (id_producto) REFERENCES Productos(id_producto) ON DELETE CASCADE,
    CONSTRAINT FK_ProdEtiq_Etiqueta
        FOREIGN KEY (id_etiqueta) REFERENCES Etiquetas_Tecnicas(id_etiqueta) ON DELETE CASCADE
);

-- =============================================================================
-- MODULO 2: busqueda_vision - Taxonomia Visual en Base de Datos (US004)
-- =============================================================================

CREATE TABLE Clases_Vision_IA (
    id_clase_vision       INT IDENTITY(1,1) PRIMARY KEY,
    clase_ia_vision       VARCHAR(80) NOT NULL,
    patron_referencia     VARCHAR(80) NOT NULL UNIQUE,
    sku_prioritario       VARCHAR(30) NULL,
    confianza_referencia  DECIMAL(5,2) NOT NULL
        CONSTRAINT CK_ClasesVision_Confianza CHECK (confianza_referencia BETWEEN 0 AND 100),
    descripcion           NVARCHAR(200) NULL,
    activo                BIT NOT NULL DEFAULT 1
);

-- =============================================================================
-- MODULO 3: asesor_ia - Reglas y Escenarios de Recomendacion (US007)
-- =============================================================================

CREATE TABLE Escenarios_Pesca (
    id_escenario                 INT IDENTITY(1,1) PRIMARY KEY,
    especie_objetivo             NVARCHAR(80) NOT NULL,
    entorno                      VARCHAR(50) NOT NULL,
    modalidad_recomendada        VARCHAR(50) NULL,
    potencia_recomendada         VARCHAR(40) NOT NULL,
    resistencia_sugerida_min_lb  DECIMAL(6,2) NOT NULL,
    resistencia_sugerida_max_lb  DECIMAL(6,2) NOT NULL,
    explicacion_base_ia          NVARCHAR(500) NOT NULL,
    activo                       BIT NOT NULL DEFAULT 1,
    CONSTRAINT CK_Escenarios_Rango
        CHECK (resistencia_sugerida_max_lb >= resistencia_sugerida_min_lb)
);

-- =============================================================================
-- MODULO 4: pedidos_tickets - Carrito Temporal y Tickets QR (US013-US016)
-- =============================================================================

CREATE TABLE Sesiones_Carrito (
    id_sesion           UNIQUEIDENTIFIER PRIMARY KEY DEFAULT NEWID(),
    estado_sesion       VARCHAR(20) NOT NULL DEFAULT 'ACTIVA'
        CONSTRAINT CK_Sesiones_Estado CHECK (estado_sesion IN ('ACTIVA', 'FINALIZADA', 'EXPIRADA')),
    fecha_inicio        DATETIME NOT NULL DEFAULT GETDATE(),
    ultima_interaccion  DATETIME NOT NULL DEFAULT GETDATE()
);

CREATE TABLE Detalle_Carrito_Temporal (
    id_detalle_carrito  INT IDENTITY(1,1) PRIMARY KEY,
    id_sesion           UNIQUEIDENTIFIER NOT NULL,
    id_producto         INT NOT NULL,
    cantidad            INT NOT NULL
        CONSTRAINT CK_DetalleCarrito_Cantidad CHECK (cantidad > 0),
    precio_capturado    DECIMAL(10,2) NOT NULL
        CONSTRAINT CK_DetalleCarrito_Precio CHECK (precio_capturado >= 0),
    origen_seleccion    VARCHAR(30) NOT NULL DEFAULT 'BUSQUEDA'
        CONSTRAINT CK_DetalleCarrito_Origen
        CHECK (origen_seleccion IN ('BUSQUEDA', 'IA_VISION', 'IA_RECOMENDADOR')),
    CONSTRAINT FK_DetalleCarrito_Sesion
        FOREIGN KEY (id_sesion) REFERENCES Sesiones_Carrito(id_sesion) ON DELETE CASCADE,
    CONSTRAINT FK_DetalleCarrito_Producto
        FOREIGN KEY (id_producto) REFERENCES Productos(id_producto)
);

CREATE TABLE Tickets_Pedido (
    id_ticket      INT IDENTITY(1,1) PRIMARY KEY,
    codigo_ticket  VARCHAR(25) NOT NULL UNIQUE,
    id_sesion      UNIQUEIDENTIFIER NOT NULL,
    monto_total    DECIMAL(10,2) NOT NULL
        CONSTRAINT CK_Tickets_Monto CHECK (monto_total >= 0),
    payload_qr     NVARCHAR(MAX) NOT NULL,
    estado_ticket  VARCHAR(20) NOT NULL DEFAULT 'PENDIENTE_CAJA'
        CONSTRAINT CK_Tickets_Estado CHECK (estado_ticket IN ('PENDIENTE_CAJA', 'COBRADO', 'ANULADO')),
    fecha_emision  DATETIME NOT NULL DEFAULT GETDATE(),
    CONSTRAINT FK_Tickets_Sesion
        FOREIGN KEY (id_sesion) REFERENCES Sesiones_Carrito(id_sesion)
);

CREATE TABLE Detalle_Ticket_Pedido (
    id_detalle_ticket  INT IDENTITY(1,1) PRIMARY KEY,
    id_ticket          INT NOT NULL,
    id_producto        INT NOT NULL,
    sku_snapshot       VARCHAR(30) NOT NULL,
    cantidad           INT NOT NULL
        CONSTRAINT CK_DetalleTicket_Cantidad CHECK (cantidad > 0),
    precio_unitario    DECIMAL(10,2) NOT NULL
        CONSTRAINT CK_DetalleTicket_Precio CHECK (precio_unitario >= 0),
    subtotal_linea     DECIMAL(10,2) NOT NULL
        CONSTRAINT CK_DetalleTicket_Subtotal CHECK (subtotal_linea >= 0),
    origen_seleccion   VARCHAR(30) NOT NULL DEFAULT 'BUSQUEDA',
    CONSTRAINT FK_DetalleTicket_Ticket
        FOREIGN KEY (id_ticket) REFERENCES Tickets_Pedido(id_ticket) ON DELETE CASCADE,
    CONSTRAINT FK_DetalleTicket_Producto
        FOREIGN KEY (id_producto) REFERENCES Productos(id_producto)
);

-- =============================================================================
-- MODULO 5: administracion - Configuracion Operativa y Analitica (US016-US019)
-- =============================================================================

CREATE TABLE Configuracion_Kiosco (
    id_config                   INT PRIMARY KEY
        CONSTRAINT CK_ConfigKiosco_Unica CHECK (id_config = 1),
    nombre_tienda               NVARCHAR(120) NOT NULL DEFAULT N'Comercial Sernaque',
    direccion_tienda            NVARCHAR(250) NOT NULL DEFAULT N'Mz. P Lt 21 P.J. Tupac Amaru, Sechura, Piura',
    telefono_tienda             VARCHAR(40) NOT NULL DEFAULT '(073) 458-920',
    nombre_terminal             NVARCHAR(80) NOT NULL DEFAULT N'Kiosco Autoservicio #01',
    tiempo_inactividad_seg      INT NOT NULL DEFAULT 60
        CONSTRAINT CK_ConfigKiosco_Inactividad CHECK (tiempo_inactividad_seg >= 10),
    tiempo_alerta_regresiva_seg INT NOT NULL DEFAULT 10
        CONSTRAINT CK_ConfigKiosco_Alerta CHECK (tiempo_alerta_regresiva_seg >= 5),
    modo_mantenimiento          BIT NOT NULL DEFAULT 0,
    pin_administrador_hash      VARCHAR(128) NOT NULL,
    mensaje_mantenimiento       NVARCHAR(255) NOT NULL
        DEFAULT N'Sistema en actualización, consulte en mostrador'
);

CREATE TABLE Logs_Actividad_IA_Busqueda (
    id_log                   INT IDENTITY(1,1) PRIMARY KEY,
    tipo_evento              VARCHAR(30) NOT NULL
        CONSTRAINT CK_Logs_TipoEvento
        CHECK (tipo_evento IN ('TEXTO', 'CATEGORIA', 'FILTRO', 'IMAGEN_IA', 'RECOMENDACION_IA')),
    termino_o_clase_buscada  NVARCHAR(150) NOT NULL,
    id_categoria_consultada  INT NULL,
    id_producto_detectado    INT NULL,
    confianza_ia             DECIMAL(5,2) NULL,
    tuvo_resultados          BIT NOT NULL DEFAULT 1,
    tenia_stock              BIT NOT NULL DEFAULT 1,
    convertido_en_ticket     BIT NOT NULL DEFAULT 0,
    id_ticket_asociado       INT NULL,
    fecha_evento             DATETIME NOT NULL DEFAULT GETDATE(),
    CONSTRAINT FK_Logs_Categoria
        FOREIGN KEY (id_categoria_consultada) REFERENCES Categorias(id_categoria),
    CONSTRAINT FK_Logs_Producto
        FOREIGN KEY (id_producto_detectado) REFERENCES Productos(id_producto),
    CONSTRAINT FK_Logs_Ticket
        FOREIGN KEY (id_ticket_asociado) REFERENCES Tickets_Pedido(id_ticket)
);

-- =============================================================================
-- INDICES DE RENDIMIENTO PARA BUSQUEDA, FILTRADO Y ANALITICA
-- =============================================================================

CREATE NONCLUSTERED INDEX IX_Productos_Marca_Categoria
    ON Productos (marca, id_categoria) INCLUDE (nombre, precio_unitario, precio_promocion, stock_actual, activo);

CREATE NONCLUSTERED INDEX IX_Productos_ClaseVision
    ON Productos (clase_ia_vision, activo) INCLUDE (sku, stock_actual);

CREATE NONCLUSTERED INDEX IX_Logs_Fecha_Tipo
    ON Logs_Actividad_IA_Busqueda (fecha_evento, tipo_evento)
    INCLUDE (termino_o_clase_buscada, tuvo_resultados, tenia_stock, convertido_en_ticket);

CREATE NONCLUSTERED INDEX IX_DetalleCarrito_Sesion
    ON Detalle_Carrito_Temporal (id_sesion, id_producto);
GO

-- =============================================================================
-- CARGA DE DATOS BASE PARA OPERACION Y SUITE COMPLETA DE PRUEBAS
-- =============================================================================

-- 1. Categorias Principales (IDs 1..5) y Subcategorias (IDs 6..7)
INSERT INTO Categorias (nombre, descripcion, id_categoria_padre, codigo_familia, icono, guia_tecnica_base) VALUES
(N'Cañas de Pesca', N'Cañas para diferentes modalidades de pesca deportiva', NULL, 'CANA', N'🎣',
 N'Elemento principal de lanzamiento y control de pelea con el pez; su potencia y acción definen el peso de señuelo y resistencia de línea que soporta.'),
(N'Carretes', N'Carretes spinning, casting y curricán', NULL, 'CARRETE', N'⚙️',
 N'Mecanismo de bobinado y freno que regula la salida de línea durante la captura; debe balancearse con la potencia de la caña.'),
(N'Señuelos', N'Señuelos artificiales para río, laguna y mar', NULL, 'SENUELO', N'🐟',
 N'Imitación artificial diseñada para atraer depredadores mediante movimiento, vibración y color en la columna de agua.'),
(N'Líneas y Sedales', N'Líneas trenzadas, monofilamento y fluorocarbono', NULL, 'LINEA', N'🧵',
 N'Conexión directa entre el carrete y el señuelo; su resistencia en libras debe situarse dentro del rango soportado por la caña.'),
(N'Accesorios y Anzuelos', N'Anzuelos, plomos, destorcedores y herramientas', NULL, 'ACCESORIO', N'🪝',
 N'Componente esencial del aparejo que asegura la sujeción de la carnada o el señuelo y maximiza la clavada segura.'),
(N'Señuelos Agua Dulce', N'Cucharillas, spinners y crankbaits para río y laguna', 3, 'SENUELO', N'🏞️',
 N'Señuelo calibrado para corrientes de río y lagunas, ideal para especies de agua dulce como la trucha.'),
(N'Señuelos de Mar', N'Jigs metálicos, poppers y minnows de agua salada', 3, 'SENUELO', N'🌊',
 N'Señuelo resistente a la salinidad y diseñado para lances largos desde playa, escollera o rompiente.');

-- 2. Cupones Modulares de Descuento
INSERT INTO Cupones_Descuento (codigo_cupon, nombre_cupon, descripcion_accion, tipo_descuento, valor_descuento) VALUES
('SHI-PROMO15', N'Bono Shimano S/ 15.10', N'Descuento directo de S/ 15.10 en equipos Shimano seleccionados', 'MONTO_FIJO', 15.10),
('DAIWA-16',    N'Rebaja Daiwa S/ 16.00', N'Descuento de S/ 16.00 en carretes Daiwa seleccionados', 'MONTO_FIJO', 16.00),
('MAR-7SOLES',  N'Promo Señuelo Mar S/ 7.00', N'Descuento de S/ 7.00 en señuelos de pesca de playa', 'MONTO_FIJO', 7.00),
('CUPON-100',   N'Bono Especial S/ 100.00', N'Descuento fijo de S/ 100.00 aplicable solo a artículos con precio superior a S/ 100.00', 'MONTO_FIJO', 100.00),
('PROMO-2X1',   N'Promoción 2x1 Vigente', N'Bonifica la unidad promocional a S/ 0.00 bajo campaña 2x1', 'PROMO_2X1', 100.00),
('DESC-10PCT',  N'Descuento Temporada 10%', N'Aplica 10% de descuento porcentual sobre el precio regular del artículo', 'PORCENTAJE', 10.00);

-- 3. Catalogo de Productos (21 SKUs cubriendo todas las categorias, rangos, promociones y bordes de prueba)
INSERT INTO Productos (
    sku, nombre, marca, id_categoria, precio_unitario, precio_promocion, id_cupon_aplicado, stock_actual,
    descripcion_tecnica, resistencia_min_lb, resistencia_max_lb, peso_gr,
    potencia, accion, entorno_recomendado, clase_ia_vision
) VALUES
-- ID 1: Cana Shimano Spinning Media con promocion activa y galeria de 2 imagenes (CA013, CA019, CA024, CA027, CA030)
('CAN-SHI-001', N'Caña Shimano FX Spinning 2.10m', N'Shimano', 1, 145.00, 129.90, 1, 8,
 N'Caña de fibra de vidrio reforzada ideal para pesca variada en orilla y río. Excelente sensibilidad y resistencia.',
 10.00, 20.00, 185.00, 'Media', 'Rápida', 'Ambos', 'cana_spinning_media'),

-- ID 2: Cana Okuma Ultraligera 2-6 lb (CA018, CA020, CA029, CA033)
('CAN-OKU-002', N'Caña Okuma Celilo Ultralight 1.80m', N'Okuma', 1, 110.00, NULL, NULL, 5,
 N'Caña ultraligera diseñada específicamente para pesca de trucha en ríos y lagunas de alta montaña.',
 2.00, 6.00, 95.00, 'Ultraligera', 'Moderada', 'Agua dulce', 'cana_ultraligera'),

-- ID 3: Carrete Shimano Media 4000 (CA015, CA017, CA019, CA026, CA031, CA032)
('CAR-SHI-003', N'Carrete Shimano Sienna 4000 FG', N'Shimano', 2, 165.00, NULL, NULL, 12,
 N'Carrete frontal con freno delantero suave de 8.5 kg, bobina de aluminio propulso y 4 rodamientos.',
 10.00, 20.00, 320.00, 'Media', 'Rápida', 'Ambos', 'carrete_spinning_4000'),

-- ID 4: Carrete Daiwa Media 4000 con promocion activa
('CAR-DAI-004', N'Carrete Daiwa Laguna LT 4000', N'Daiwa', 2, 175.00, 159.00, 2, 6,
 N'Carrete ligero con tecnología LT y freno ATD de alta precisión ideal para agua dulce y salada ligera.',
 10.00, 22.00, 290.00, 'Media', 'Rápida', 'Ambos', 'carrete_spinning_4000'),

-- ID 5: Linea Trenzada PowerPro 15 lb (CA017, CA019, CA037-CA039, precio < 100 para borde de cupon)
('LIN-POW-005', N'Línea Trenzada PowerPro Spectra 15 lb 150m', N'PowerPro', 4, 95.00, NULL, NULL, 15,
 N'Multifilamento de 4 hebras ultra resistente a la abrasión, sin memoria mecánica.',
 15.00, 15.00, 45.00, 'Media', 'Rápida', 'Ambos', 'linea_trenzada_verde'),

-- ID 6: Linea Trenzada Sufix Pesada 50 lb (CA020 incompatibilidad con cana ultraligera)
('LIN-SUF-006', N'Línea Trenzada Sufix 832 50 lb 300m', N'Sufix', 4, 150.00, NULL, NULL, 4,
 N'Línea de alta resistencia para pesca pesada de grandes depredadores en mar y embarcación.',
 50.00, 50.00, 80.00, 'Pesada', 'Rápida', 'Mar - Embarcación', 'linea_trenzada_pesada'),

-- ID 7: Senuelo Rapala Agua Dulce Trucha (CA006, CA010, CA018)
('SEN-RAP-007', N'Señuelo Rapala Countdown CD07 Trucha', N'Rapala', 6, 48.00, NULL, NULL, 10,
 N'Señuelo de madera balsa con hundimiento controlado para explorar distintas capas de agua en ríos.',
 4.00, 12.00, 8.00, 'Ultraligera', 'Moderada', 'Agua dulce', 'senuelo_minnow_trucha'),

-- ID 8: Senuelo Yo-Zuri Mar AGOTADO (stock = 0 para CA011, CA015, CA025)
('SEN-YOM-008', N'Señuelo Yo-Zuri Crystal Minnow 130mm Corvina', N'Yo-Zuri', 7, 65.00, NULL, NULL, 0,
 N'Señuelo flotante con acabado holográfico prisma 3D para pesca de corvina y lenguado desde orilla.',
 12.00, 25.00, 21.00, 'Media', 'Rápida', 'Mar - Orilla', 'senuelo_minnow_mar'),

-- ID 9: Senuelo Shimano Mar Surfcasting con promocion activa (CA008, CA011 alternativa, CA017)
('SEN-SHI-009', N'Señuelo Shimano Borona Minnow 125mm', N'Shimano', 7, 62.00, 55.00, 3, 7,
 N'Señuelo de lance largo con sistema de transferencia de pesos para playas ventosas en modalidad Surfcasting.',
 10.00, 22.00, 19.50, 'Media', 'Rápida', 'Mar - Orilla', 'senuelo_minnow_mar'),

-- ID 10: Anzuelos Mustad con atributos tecnicos minimos NULL y sin imagen (CA014, CA021, CA023, CA028)
('ACC-MUST-010', N'Pack Anzuelos Mustad Baitholder #2', N'Mustad', 5, 18.00, NULL, NULL, 25,
 NULL, NULL, NULL, 5.00, NULL, NULL, 'Ambos', 'anzuelo_simple'),

-- ID 11: Segunda Cana Shimano (comparte imagen grupal Marca+Categoria y precio borde exacto S/ 100.00)
('CAN-SHI-011', N'Caña Shimano Sojourn Surf 2.40m', N'Shimano', 1, 100.00, NULL, NULL, 9,
 N'Caña de grafito compuesto para lance de orilla y escollera en jornadas de surfcasting.',
 12.00, 25.00, 210.00, 'Media', 'Rápida', 'Mar - Orilla', 'cana_spinning_media'),

-- ID 12: Carrete Okuma Media (amplia catalogo de carretes para validar tope maximo de 4 alternativos en CA015)
('CAR-OKU-012', N'Carrete Okuma Ceymar C-40', N'Okuma', 2, 148.00, NULL, NULL, 9,
 N'Carrete spinning con cuerpo resistente a la corrosión, 8 rodamientos y rotor de flujo ciclónico.',
 10.00, 20.00, 283.00, 'Media', 'Rápida', 'Ambos', 'carrete_spinning_4000'),

-- ID 13: Carrete Penn Media de Mar
('CAR-PEN-013', N'Carrete Penn Pursuit IV 4000', N'Penn', 2, 215.00, NULL, NULL, 7,
 N'Carrete de agua salada con freno de fibra de carbono HT-100 y bobina preparada para multifilamento.',
 10.00, 22.00, 350.00, 'Media', 'Rápida', 'Mar - Orilla', 'carrete_spinning_4000'),

-- ID 14: Carrete Abu Garcia Media
('CAR-ABU-014', N'Carrete Abu Garcia Max X 4000', N'Abu Garcia', 2, 155.00, NULL, NULL, 11,
 N'Carrete frontal liviano de grafito con sistema Everlast para jornadas prolongadas en río y playa.',
 10.00, 18.00, 275.00, 'Media', 'Moderada', 'Ambos', 'carrete_spinning_4000'),

-- ID 15: Carrete Shimano Nexave Media (5to alternativo disponible para ID 3 -> prueba real del limite TOP 4)
('CAR-SHI-015', N'Carrete Shimano Nexave 4000 FE', N'Shimano', 2, 189.00, NULL, NULL, 4,
 N'Carrete de bobina AR-C diseñada para reducir fricción y lograr mayor distancia de lanzamiento.',
 10.00, 20.00, 325.00, 'Media', 'Rápida', 'Ambos', 'carrete_spinning_4000'),

-- ID 16: Carrete Okuma Ultraligero AGOTADO (stock = 0 para escenario Trucha con disponibilidad parcial CA018)
('CAR-OKU-016', N'Carrete Okuma Inspira Ultralight 1000', N'Okuma', 2, 135.00, NULL, NULL, 0,
 N'Carrete ultraligero compacto para líneas finas de 2 a 6 lb en ríos de montaña.',
 2.00, 6.00, 195.00, 'Ultraligera', 'Moderada', 'Agua dulce', 'carrete_ultraligero'),

-- ID 17: Cana Penn Pesada para Embarcacion (escenarios pesados y filtros de potencia Pesada)
('CAN-PEN-017', N'Caña Penn Squadron III Boat 2.10m', N'Penn', 1, 260.00, NULL, NULL, 5,
 N'Caña robusta de carbono compuesto para pesca embarcada de especies pelágicas de gran porte.',
 30.00, 60.00, 340.00, 'Pesada', 'Rápida', 'Mar - Embarcación', 'cana_pesada_embarcacion'),

-- ID 18: Senuelo Daiwa de Mar (alternativo adicional con stock para senuelos de mar)
('SEN-DAI-018', N'Señuelo Daiwa Salt Pro Minnow 150mm', N'Daiwa', 7, 72.00, NULL, NULL, 8,
 N'Minnow de largo alcance con transferencia interna de pesos para corvina, róbalo y lenguado en rompiente.',
 12.00, 25.00, 31.00, 'Media', 'Rápida', 'Mar - Orilla', 'senuelo_minnow_mar'),

-- ID 19: Senuelo Mepps Agua Dulce (amplia subcategoria Agua Dulce)
('SEN-MEP-019', N'Cucharilla Mepps Aglia #2 Trucha', N'Mepps', 6, 28.00, NULL, NULL, 14,
 N'Cucharilla giratoria clásica de vibración constante para truchas en corrientes de agua dulce.',
 2.00, 8.00, 4.50, 'Ultraligera', 'Moderada', 'Agua dulce', 'senuelo_minnow_trucha'),

-- ID 20: Linea Fluorocarbono Shimano 20 lb
('LIN-SHI-020', N'Línea Fluorocarbono Shimano Ocea 20 lb 100m', N'Shimano', 4, 88.00, NULL, NULL, 10,
 N'Fluorocarbono de baja visibilidad submarina y alta resistencia al roce contra rocas y arena.',
 20.00, 20.00, 38.00, 'Media', 'Rápida', 'Mar - Orilla', 'linea_fluorocarbono'),

-- ID 21: Herramienta Rapala con ficha completa (contraste en Accesorios frente a ID 10)
('ACC-RAP-021', N'Alicate de Pesca Rapala Acero Inoxidable 16cm', N'Rapala', 5, 54.00, NULL, NULL, 6,
 N'Alicate ergonómico inoxidable para desanzuelar capturas, cortar líneas y ajustar anillas con seguridad.',
 NULL, NULL, 145.00, NULL, NULL, 'Ambos', 'herramienta_pesca');

-- 4. Imagenes por Grupo (Marca + Categoria) - Se omite Mustad + Accesorios (ID 10) para CA028
INSERT INTO Imagenes_Grupo_Catalogo (marca, id_categoria, url_imagen, resolucion) VALUES
(N'Shimano',    1, '/static/img/grupos/shimano_canas.jpg',         '1920x1080'),
(N'Okuma',      1, '/static/img/grupos/okuma_canas.jpg',           '1920x1080'),
(N'Penn',       1, '/static/img/grupos/penn_canas.jpg',            '1920x1080'),
(N'Shimano',    2, '/static/img/grupos/shimano_carretes.jpg',      '1920x1080'),
(N'Daiwa',      2, '/static/img/grupos/daiwa_carretes.jpg',        '1920x1080'),
(N'Okuma',      2, '/static/img/grupos/okuma_carretes.jpg',        '1920x1080'),
(N'Penn',       2, '/static/img/grupos/penn_carretes.jpg',         '1920x1080'),
(N'Abu Garcia', 2, '/static/img/grupos/abugarcia_carretes.jpg',    '1920x1080'),
(N'PowerPro',   4, '/static/img/grupos/powerpro_lineas.jpg',       '1920x1080'),
(N'Sufix',      4, '/static/img/grupos/sufix_lineas.jpg',          '1920x1080'),
(N'Shimano',    4, '/static/img/grupos/shimano_lineas.jpg',        '1920x1080'),
(N'Rapala',     6, '/static/img/grupos/rapala_senuelos_dulce.jpg', '1920x1080'),
(N'Mepps',      6, '/static/img/grupos/mepps_senuelos_dulce.jpg',  '1920x1080'),
(N'Yo-Zuri',    7, '/static/img/grupos/yozuri_senuelos_mar.jpg',   '1920x1080'),
(N'Shimano',    7, '/static/img/grupos/shimano_senuelos_mar.jpg',  '1920x1080'),
(N'Daiwa',      7, '/static/img/grupos/daiwa_senuelos_mar.jpg',    '1920x1080'),
(N'Rapala',     5, '/static/img/grupos/rapala_accesorios.jpg',     '1920x1080');

-- Imagen secundaria para Producto 1 (galeria de 2 fotos en CA027)
INSERT INTO Imagenes_Producto (id_producto, url_imagen, es_principal, resolucion) VALUES
(1, '/static/img/grupos/shimano_canas_detalle.jpg', 0, '1920x1080');

-- 5. Etiquetas Tecnicas con Palabras Clave normalizadas en BD (US009 / CA022)
INSERT INTO Etiquetas_Tecnicas (nombre_etiqueta, tipo_etiqueta, palabras_clave) VALUES
(N'Trucha',           'Especie',   N'trucha,trout'),
(N'Corvina',          'Especie',   N'corvina'),
(N'Lenguado',         'Especie',   N'lenguado'),
(N'Spinning',         'Modalidad', N'spinning,lance ligero'),
(N'Surfcasting',      'Modalidad', N'surfcasting,lance largo,escollera'),
(N'Agua Dulce / Río', 'Entorno',   N'río,rio,laguna,agua dulce,montaña'),
(N'Mar / Orilla',     'Entorno',   N'playa,orilla,mar,rompiente,agua salada'),
(N'Róbalo',           'Especie',   N'róbalo,robalo,estero'),
(N'Embarcación',      'Entorno',   N'embarcación,embarcacion,bote,pelágicos,alta mar');

INSERT INTO Producto_Etiquetas (id_producto, id_etiqueta) VALUES
(1, 2), (1, 4), (1, 7),
(2, 1), (2, 4), (2, 6),
(3, 2), (3, 4), (3, 7),
(4, 2), (4, 4), (4, 7),
(5, 2), (5, 4), (5, 7),
(6, 9),
(7, 1), (7, 4), (7, 6),
(8, 2), (8, 3), (8, 5), (8, 7),
(9, 2), (9, 3), (9, 5), (9, 7),
(11, 2), (11, 5), (11, 7),
(12, 2), (12, 4), (12, 7),
(13, 2), (13, 5), (13, 7),
(14, 2), (14, 4), (14, 6),
(15, 2), (15, 4), (15, 7),
(16, 1), (16, 4), (16, 6),
(17, 9),
(18, 2), (18, 3), (18, 8), (18, 5), (18, 7),
(19, 1), (19, 4), (19, 6),
(20, 2), (20, 3), (20, 7);

-- 6. Clases de Vision Artificial registradas en BD (reemplaza mapeos fijos en codigo)
INSERT INTO Clases_Vision_IA (clase_ia_vision, patron_referencia, sku_prioritario, confianza_referencia, descripcion) VALUES
('cana_spinning_media',     'cana',          NULL,          92.40, N'Caña de spinning de potencia media'),
('cana_spinning_media',     'shimano_canas', NULL,          94.10, N'Caña Shimano de familia spinning'),
('cana_ultraligera',        'ultraligera',   NULL,          91.00, N'Caña ultraligera para agua dulce'),
('cana_ultraligera',        'okuma',         NULL,          89.50, N'Caña Okuma de acción moderada'),
('cana_pesada_embarcacion', 'embarcacion',   'CAN-PEN-017', 90.20, N'Caña pesada para pesca embarcada'),
('carrete_spinning_4000',   'carrete',       NULL,          93.20, N'Carrete frontal serie 4000'),
('carrete_spinning_4000',   'sienna',        'CAR-SHI-003', 95.00, N'Carrete Shimano Sienna 4000 FG'),
('carrete_spinning_4000',   'daiwa',         'CAR-DAI-004', 90.80, N'Carrete Daiwa Laguna LT 4000'),
('linea_trenzada_verde',    'linea',         NULL,          88.60, N'Línea multifilamento trenzada'),
('linea_trenzada_verde',    'powerpro',      'LIN-POW-005', 91.20, N'Línea PowerPro Spectra 15 lb'),
('linea_trenzada_pesada',   'sufix',         'LIN-SUF-006', 90.40, N'Línea trenzada pesada 50 lb'),
('senuelo_minnow_trucha',   'trucha',        NULL,          92.00, N'Señuelo para pesca de trucha en río'),
('senuelo_minnow_trucha',   'rapala',        'SEN-RAP-007', 94.50, N'Señuelo Rapala Countdown CD07'),
('senuelo_minnow_mar',      'yozuri',        'SEN-YOM-008', 91.80, N'Señuelo Yo-Zuri Crystal Minnow 130mm'),
('senuelo_minnow_mar',      'senuelo',       NULL,          87.50, N'Señuelo minnow para pesca de mar'),
('anzuelo_simple',          'anzuelo',       'ACC-MUST-010',86.20, N'Pack de anzuelos simples');

-- 7. Escenarios de Pesca (alimenta el Asesor IA y selectores dinamicos del frontend)
INSERT INTO Escenarios_Pesca (
    especie_objetivo, entorno, modalidad_recomendada,
    potencia_recomendada, resistencia_sugerida_min_lb, resistencia_sugerida_max_lb, explicacion_base_ia
) VALUES
(N'Corvina',  'Mar - Orilla',      'Surfcasting', 'Media',       10.00, 22.00,
 N'Para corvina desde playa se recomienda un equipo de potencia media (10-22 lb) con señuelos minnow de buen lance.'),
(N'Trucha',   'Agua dulce',        'Spinning',    'Ultraligera',  2.00,  8.00,
 N'Para trucha en río o laguna se requiere equipo ultraligero (2-8 lb) que permita lanzar señuelos livianos con precisión.'),
(N'Lenguado', 'Mar - Orilla',      'Surfcasting', 'Media',       10.00, 20.00,
 N'Para lenguado en orilla arenosa se aconseja equipo de potencia media (10-20 lb) con acción rápida para detectar picadas sutiles.'),
(N'Róbalo',   'Mar - Orilla',      'Spinning',    'Media',       10.00, 20.00,
 N'Para róbalo en zonas costeras y esteros funciona óptimamente un conjunto spinning de potencia media (10-20 lb).'),
(N'Dorado',   'Mar - Embarcación', 'Curricán',    'Pesada',      30.00, 60.00,
 N'Para especies pelágicas desde embarcación se recomienda equipo de potencia pesada (30-60 lb) con línea trenzada de alta resistencia.');

-- 8. Configuracion Operativa del Kiosco
--    PIN inicial de pruebas (hash SHA-256 de '1234'):
--    03ac674216f3e15c761ee1a5e255f067953623c8b388b4459e13f978d7c846f4
INSERT INTO Configuracion_Kiosco (
    id_config, nombre_tienda, direccion_tienda, telefono_tienda, nombre_terminal,
    tiempo_inactividad_seg, tiempo_alerta_regresiva_seg, modo_mantenimiento,
    pin_administrador_hash, mensaje_mantenimiento
) VALUES (
    1,
    N'COMERCIAL SERNAQUE',
    N'Mz. P Lt 21 P.J. Túpac Amaru, Sechura, Piura',
    '(073) 458-920',
    N'Kiosco Autoservicio #01',
    60,
    10,
    0,
    '03ac674216f3e15c761ee1a5e255f067953623c8b388b4459e13f978d7c846f4',
    N'Sistema en actualización, consulte en mostrador'
);

-- 9. Sesion y Ticket Historico Base + Logs de Analitica (US018 y US019)
DECLARE @SesionBase UNIQUEIDENTIFIER = NEWID();
INSERT INTO Sesiones_Carrito (id_sesion, estado_sesion) VALUES (@SesionBase, 'FINALIZADA');

INSERT INTO Tickets_Pedido (codigo_ticket, id_sesion, monto_total, payload_qr, estado_ticket)
VALUES (
    'TCK-2026-BASE01',
    @SesionBase,
    294.90,
    N'{"codigo_ticket":"TCK-2026-BASE01","total":294.90,"items":[{"sku":"CAN-SHI-001","cantidad":1,"subtotal":129.90},{"sku":"CAR-SHI-003","cantidad":1,"subtotal":165.00}]}',
    'COBRADO'
);

DECLARE @TicketBase INT = SCOPE_IDENTITY();

INSERT INTO Detalle_Ticket_Pedido (id_ticket, id_producto, sku_snapshot, cantidad, precio_unitario, subtotal_linea, origen_seleccion) VALUES
(@TicketBase, 1, 'CAN-SHI-001', 1, 129.90, 129.90, 'BUSQUEDA'),
(@TicketBase, 3, 'CAR-SHI-003', 1, 165.00, 165.00, 'IA_VISION');

INSERT INTO Logs_Actividad_IA_Busqueda (
    tipo_evento, termino_o_clase_buscada, id_categoria_consultada, id_producto_detectado,
    confianza_ia, tuvo_resultados, tenia_stock, convertido_en_ticket, id_ticket_asociado
) VALUES
('TEXTO',            N'Shimano',               NULL, 1,    NULL,  1, 1, 1, @TicketBase),
('CATEGORIA',        N'Cañas de Pesca',        1,    NULL, NULL,  1, 1, 0, NULL),
('IMAGEN_IA',        N'senuelo_minnow_mar',    7,    8,    91.80, 1, 0, 0, NULL),
('IMAGEN_IA',        N'carrete_spinning_4000', 2,    3,    93.20, 1, 1, 1, @TicketBase),
('RECOMENDACION_IA', N'escenario:Corvina|Mar - Orilla', NULL, 1, NULL, 1, 1, 0, NULL),
('TEXTO',            N'Arpón submarino',       NULL, NULL, NULL,  0, 0, 0, NULL);
GO

