-- HealthCure - CardioPredict
-- Base de datos MySQL

CREATE DATABASE IF NOT EXISTS healthcure_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE healthcure_db;

-- ============================================================
-- 1. USUARIOS (sistema de autenticación)
-- ============================================================
CREATE TABLE usuarios (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    nombre          VARCHAR(150)  NOT NULL,
    email           VARCHAR(255)  NOT NULL UNIQUE,
    password_hash   VARCHAR(255)  NOT NULL,
    rol             ENUM('admin', 'usuario') NOT NULL DEFAULT 'usuario',
    activo          BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    INDEX ix_usuarios_email (email)
);

-- ============================================================
-- 2. DISTRITOS (catálogo gestionado por el admin)
-- ============================================================
CREATE TABLE distritos (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    nombre      VARCHAR(100) NOT NULL UNIQUE,
    activo      BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    INDEX ix_distritos_nombre (nombre)
);

-- ============================================================
-- 3. LOCALIDADES (catálogo gestionado por el admin, depende de distrito)
-- ============================================================
CREATE TABLE localidades (
    id          BIGINT AUTO_INCREMENT PRIMARY KEY,
    nombre      VARCHAR(100) NOT NULL,
    distrito_id BIGINT       NOT NULL,
    activo      BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_localidad_distrito
        FOREIGN KEY (distrito_id) REFERENCES distritos(id)
        ON DELETE RESTRICT,

    INDEX ix_localidades_distrito_id (distrito_id),
    INDEX ix_localidades_nombre (nombre)
);

-- ============================================================
-- 4. PACIENTES (datos administrativos detallados)
-- ============================================================
CREATE TABLE pacientes (
    id                      BIGINT AUTO_INCREMENT PRIMARY KEY,

    -- Identidad
    tipo_documento          ENUM('DNI', 'CE', 'Pasaporte') NOT NULL DEFAULT 'DNI',
    documento_identidad     VARCHAR(30)  NOT NULL UNIQUE,
    numero_historia_clinica VARCHAR(30)  NULL UNIQUE,

    -- Nombres (formato peruano)
    apellido_paterno        VARCHAR(100) NOT NULL,
    apellido_materno        VARCHAR(100) NULL,
    nombres                 VARCHAR(100) NOT NULL,
    fecha_nacimiento        DATE         NOT NULL,
    sexo                    ENUM('M', 'F') NOT NULL,

    -- Contacto / ubicación
    telefono                VARCHAR(20)  NULL,
    direccion               VARCHAR(200) NULL,
    distrito_id             BIGINT       NULL,
    localidad_id            BIGINT       NULL,

    -- Seguro
    tipo_seguro             ENUM('SIS', 'EsSalud', 'Privado', 'Otro') NOT NULL DEFAULT 'SIS',
    codigo_afiliacion_seguro VARCHAR(50) NULL,

    -- Control
    usuario_creador_id      BIGINT       NULL,
    activo                  BOOLEAN      NOT NULL DEFAULT TRUE,

    -- Mediciones
    talla_cm                DECIMAL(5,1) NULL,
    peso_kg                 DECIMAL(5,1) NULL,
    contexto_atencion       JSON NULL,

    created_at              DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_paciente_distrito
        FOREIGN KEY (distrito_id) REFERENCES distritos(id)
        ON DELETE SET NULL,
    CONSTRAINT fk_paciente_localidad
        FOREIGN KEY (localidad_id) REFERENCES localidades(id)
        ON DELETE SET NULL,

    INDEX ix_pacientes_documento (documento_identidad),
    INDEX ix_pacientes_historia_clinica (numero_historia_clinica),
    INDEX ix_pacientes_usuario_creador (usuario_creador_id)
);

-- ============================================================
-- 5. EVALUACIONES (cada predicción cardíaca)
-- ============================================================
CREATE TABLE evaluaciones (
    id                      BIGINT AUTO_INCREMENT PRIMARY KEY,
    paciente_id             BIGINT      NOT NULL,
    usuario_id              BIGINT      NOT NULL,

    -- Variables predictoras
    edad                    SMALLINT    NOT NULL,
    presion_alta            BOOLEAN     NOT NULL DEFAULT FALSE,
    colesterol_alto         BOOLEAN     NOT NULL DEFAULT FALSE,
    tabaquismo              BOOLEAN     NOT NULL DEFAULT FALSE,
    actividad_fisica        BOOLEAN     NOT NULL DEFAULT FALSE,
    antecedente_acv         BOOLEAN     NOT NULL DEFAULT FALSE,
    diabetes                BOOLEAN     NOT NULL DEFAULT FALSE,
    salud_general           SMALLINT    NOT NULL DEFAULT 3,
    dificultad_para_caminar BOOLEAN     NOT NULL DEFAULT FALSE,

    -- Resultado del modelo
    probabilidad            DECIMAL(7,6) NOT NULL,
    clasificacion           ENUM('bajo', 'moderado', 'alto') NOT NULL,
    modelo_version          VARCHAR(50)  NULL,
    observaciones_clinicas  JSON NULL,
    alerta_clinica          JSON NULL,

    -- Triaje clínico (interpretación para médicos/enfermeros)
    nivel_alerta            VARCHAR(100) NULL,
    codigo_color            VARCHAR(20)  NULL,
    accion_sugerida         TEXT         NULL,
    factores_riesgo_detectados JSON     NULL,
    factores_protectores    JSON         NULL,
    recomendaciones_medicas JSON         NULL,

    created_at              DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_evaluacion_paciente
        FOREIGN KEY (paciente_id) REFERENCES pacientes(id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_evaluacion_usuario
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT,

    INDEX ix_evaluaciones_paciente_id (paciente_id),
    INDEX ix_evaluaciones_created_at (created_at)
);
-- ============================================================
-- 6. ATENCIONES (acto médico del consultorio)
-- ============================================================
CREATE TABLE atenciones (
    id              BIGINT AUTO_INCREMENT PRIMARY KEY,
    paciente_id     BIGINT       NOT NULL,
    evaluacion_id   BIGINT       NULL,
    usuario_id      BIGINT       NOT NULL,

    diagnostico     TEXT         NOT NULL,
    tratamiento     TEXT         NOT NULL,
    indicaciones    TEXT         NULL,
    cie10           VARCHAR(10)  NULL,

    tipo_atencion       VARCHAR(20) NULL,
    lugar_atencion      VARCHAR(20) NULL,
    grupo_etario        VARCHAR(20) NULL,
    condicion_materna   VARCHAR(20) NULL,
    edad_al_atender     SMALLINT NULL,
    observaciones_clinicas JSON NULL,
    alerta_clinica JSON NULL,

    created_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_atencion_paciente
        FOREIGN KEY (paciente_id) REFERENCES pacientes(id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_atencion_evaluacion
        FOREIGN KEY (evaluacion_id) REFERENCES evaluaciones(id)
        ON DELETE SET NULL,
    CONSTRAINT fk_atencion_usuario
        FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
        ON DELETE RESTRICT,

    INDEX ix_atenciones_paciente_id (paciente_id),
    INDEX ix_atenciones_created_at (created_at)
);

-- ============================================================
-- 7. CONTROLES (seguimiento del paciente)
-- ============================================================
CREATE TABLE controles (
    id               BIGINT AUTO_INCREMENT PRIMARY KEY,
    paciente_id      BIGINT       NOT NULL,
    evaluacion_id    BIGINT       NULL,
    atencion_id      BIGINT       NULL,
    usuario_id       BIGINT       NOT NULL,
    responsable_id   BIGINT       NULL,

    fecha_programada DATE         NOT NULL,
    motivo           VARCHAR(200) NOT NULL,
    banda_origen     VARCHAR(10)  NULL,

    estado           VARCHAR(15)  NOT NULL DEFAULT 'pendiente',
    fecha_realizada  DATETIME     NULL,
    nota_cierre      TEXT         NULL,

    created_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_control_paciente    FOREIGN KEY (paciente_id)    REFERENCES pacientes(id)    ON DELETE RESTRICT,
    CONSTRAINT fk_control_evaluacion  FOREIGN KEY (evaluacion_id)  REFERENCES evaluaciones(id) ON DELETE SET NULL,
    CONSTRAINT fk_control_atencion    FOREIGN KEY (atencion_id)    REFERENCES atenciones(id)   ON DELETE SET NULL,
    CONSTRAINT fk_control_usuario     FOREIGN KEY (usuario_id)     REFERENCES usuarios(id)     ON DELETE RESTRICT,
    CONSTRAINT fk_control_responsable FOREIGN KEY (responsable_id) REFERENCES usuarios(id)     ON DELETE SET NULL,

    INDEX ix_controles_paciente_id (paciente_id),
    INDEX ix_controles_estado_fecha (estado, fecha_programada)
);

-- ============================================================
-- 8. AUDITORÍA (bitácora de solo agregar, con cadena de hash)
-- ============================================================
CREATE TABLE auditoria (
    id             BIGINT AUTO_INCREMENT PRIMARY KEY,
    fecha          DATETIME     NOT NULL,

    usuario_id     BIGINT       NULL,
    usuario        VARCHAR(150) NULL,
    rol            VARCHAR(20)  NULL,

    accion         VARCHAR(20)  NOT NULL,
    modulo         VARCHAR(30)  NOT NULL,
    entidad        VARCHAR(30)  NULL,
    entidad_id     BIGINT       NULL,
    descripcion    VARCHAR(255) NOT NULL,

    metodo         VARCHAR(10)  NOT NULL,
    ruta           VARCHAR(255) NOT NULL,
    codigo_estado  INT          NOT NULL,
    exito          BOOLEAN      NOT NULL DEFAULT TRUE,

    ip             VARCHAR(45)  NULL,
    user_agent     VARCHAR(255) NULL,
    detalle        TEXT         NULL,

    hash_previo    VARCHAR(64)  NULL,
    hash           VARCHAR(64)  NOT NULL,

    INDEX ix_auditoria_fecha (fecha),
    INDEX ix_auditoria_usuario_id (usuario_id),
    INDEX ix_auditoria_modulo_accion (modulo, accion),
    INDEX ix_auditoria_entidad (entidad, entidad_id)
);
