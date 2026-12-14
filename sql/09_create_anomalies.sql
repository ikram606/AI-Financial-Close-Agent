
CREATE TABLE IF NOT EXISTS results.anomalies (

    anomaly_id BIGINT
        GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,

    anomaly_key TEXT NOT NULL UNIQUE,

    source_table TEXT NOT NULL,

    record_id TEXT NOT NULL,

    anomaly_type TEXT NOT NULL,

    detection_method TEXT NOT NULL
        CHECK (
            detection_method IN (
                'RULE_BASED',
                'MACHINE_LEARNING'
            )
        ),

    severity TEXT NOT NULL
        CHECK (
            severity IN (
                'LOW',
                'MEDIUM',
                'HIGH',
                'CRITICAL'
            )
        ),

    description TEXT NOT NULL,

    amount_minor BIGINT,

    currency VARCHAR(3),

    anomaly_score DOUBLE PRECISION
        CHECK (
            anomaly_score BETWEEN 0 AND 1
        ),

    evidence JSONB NOT NULL
        DEFAULT '{}'::JSONB,

    status TEXT NOT NULL
        DEFAULT 'OPEN'
        CHECK (
            status IN (
                'OPEN',
                'UNDER_REVIEW',
                'RESOLVED',
                'DISMISSED'
            )
        ),

    detected_at TIMESTAMPTZ NOT NULL
        DEFAULT NOW(),

    last_detected_at TIMESTAMPTZ NOT NULL
        DEFAULT NOW(),

    resolved_at TIMESTAMPTZ,

    resolution_note TEXT
);


CREATE INDEX IF NOT EXISTS idx_anomalies_type
    ON results.anomalies(anomaly_type);


CREATE INDEX IF NOT EXISTS idx_anomalies_severity
    ON results.anomalies(severity);


CREATE INDEX IF NOT EXISTS idx_anomalies_status
    ON results.anomalies(status);


CREATE INDEX IF NOT EXISTS idx_anomalies_record
    ON results.anomalies(source_table, record_id);
