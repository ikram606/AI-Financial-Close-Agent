CREATE TABLE IF NOT EXISTS evaluation.truth_ledger_processor (

    txn_id TEXT NOT NULL,

    line_id TEXT NOT NULL,

    relation TEXT NOT NULL,

    PRIMARY KEY (txn_id, line_id)
);


CREATE TABLE IF NOT EXISTS evaluation.labels_ledger (

    txn_id TEXT PRIMARY KEY,

    match_type TEXT NOT NULL,

    is_matchable BOOLEAN NOT NULL,

    amb_group_id BIGINT,

    ref_scenario TEXT
);