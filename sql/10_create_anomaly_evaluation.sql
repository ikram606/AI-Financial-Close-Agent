CREATE TABLE IF NOT EXISTS evaluation.labels_processor (
    line_id TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    dup_group_id BIGINT,
    amb_group_id BIGINT
);