-- ============================================================
-- HealthCure - CardioPredict
-- MIGRACIÓN 005: Controles de seguimiento del paciente
-- ============================================================
-- Aplica si tu base de datos ya existe. Si la creas desde cero con schema.sql
-- actualizado, NO la necesitas.
--
--   mysql -u tu_usuario -p healthcure_db < app/resources/migrations/005_controles.sql
-- ============================================================

CREATE TABLE IF NOT EXISTS controles (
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
