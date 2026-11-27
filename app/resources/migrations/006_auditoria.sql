-- ============================================================
-- HealthCure - CardioPredict
-- MIGRACIÓN 006: Bitácora de auditoría
-- ============================================================
-- Aplica si tu base de datos ya existe. Si la creas desde cero con schema.sql
-- actualizado, NO la necesitas.
--
--   mysql -u tu_usuario -p healthcure_db < app/resources/migrations/006_auditoria.sql
--
-- La tabla es de solo agregar: la aplicación nunca actualiza ni borra filas.
-- Cada fila guarda el hash de la anterior (cadena SHA-256) para detectar
-- cualquier alteración hecha directamente en la base de datos.
-- ============================================================

CREATE TABLE IF NOT EXISTS auditoria (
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
