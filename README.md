
# AI Financial Close Agent

## 1. Project Overview

AI Financial Close Agent is an engineering academic project
designed to automate financial reconciliation and anomaly
detection during the financial closing process.

The project combines a deterministic data engineering
pipeline with a planned Mistral-based AI agent to assist
accountants in investigating financial discrepancies.

## 2. Business Problem

Financial closing requires accountants to reconcile
transactions across multiple financial systems.

This process can involve:

- Missing transaction references
- Duplicate transactions
- Unmatched accounting entries
- Ambiguous financial relationships
- Missing payout information
- Amount and currency inconsistencies

The objective is to automate reconciliation while
maintaining reliability, traceability and human supervision.

## 3. Architecture

```text
RecBench Parquet Files
         |
         v
Python / PyArrow Ingestion
         |
         v
PostgreSQL Database
         |
         v
Data Quality Checks
         |
         v
Bank Reconciliation
         |
         v
Payout Reconstruction
         |
         v
Settlement Reconciliation
         |
         v
Ledger Reconciliation
         |
         v
Rule-Based Anomaly Detection
         |
         v
Evaluation and JSON Reports
         |
         v
Mistral AI Agent (Integration Pending)
         |
         v
Human Validation
```

## 4. Dataset

The project uses RecBench Small, an external synthetic
benchmark designed for financial reconciliation.

Source:
https://huggingface.co/datasets/end-close/recbench

### Business tables

| Table | Number of records |
|---|---:|
| ledger | 999,005 |
| settlement_lines | 1,014,955 |
| payouts | 73,955 |
| bank_statements | 75,138 |
| Total | 2,163,053 |

The dataset also provides ground-truth relationships
and labels used exclusively for evaluation.

The benchmark contains financial scenarios such as:

- Transaction fees
- Foreign exchange conversions
- Date shifts
- One-to-many relationships
- Missing references
- Duplicate transactions
- Ambiguous and unmatched transactions

## 5. Technology Stack

- Python 3.13
- PostgreSQL 16
- Docker and Docker Compose
- Psycopg 3
- Pandas
- PyArrow and Apache Parquet
- SQL
- Pytest
- Git
- Mistral and Ollama (planned AI integration)

## 6. Database Architecture

The PostgreSQL database is organized into three schemas.

| Schema | Responsibility |
|---|---|
| source | Original business data |
| results | Reconciliation results and anomalies |
| evaluation | Ground-truth relationships and labels |

The ingestion pipeline uses PyArrow batch processing
and PostgreSQL COPY for efficient bulk loading.

## 7. Reconciliation Engine

### 7.1 Bank Reconciliation

Matches processor payouts with bank statement entries.

Matching strategies:

- Exact payout reference
- Amount, currency, date and processor matching

The engine prevents multiple payouts from being
automatically matched to the same bank statement entry.

### 7.2 Payout Reconstruction

Reconstructs missing payout relationships using
a subset-sum algorithm based on transaction amounts.

Candidate selection uses:

- Processor
- Entity
- Currency
- Settlement date window

Ambiguous combinations and conflicting assignments
are excluded from automatic matching.

### 7.3 Settlement Reconciliation

Matches settlement lines with their corresponding payouts.

The engine checks:

- Payout references
- Processor consistency
- Entity consistency
- Currency consistency
- Aggregated amounts
- Expected transaction counts

Reconstructed payout relationships are also supported.

### 7.4 Ledger Reconciliation

Matches accounting transactions with processor
settlement lines.

Four matching strategies are implemented:

1. Processor reference matching
2. Merchant reference matching
3. One-to-many matching
4. Amount and date matching

Ambiguous transactions are not automatically matched.

## 8. Anomaly Detection

The anomaly detection engine implements nine
deterministic detection rules.

| Anomaly type | Detected alerts |
|---|---:|
| DUPLICATE_SETTLEMENT | 2,736 |
| MISSING_LEDGER_REFERENCE | 43,780 |
| LEDGER_AMBIGUOUS | 5,372 |
| LEDGER_UNMATCHED | 9,135 |
| SETTLEMENT_UNMATCHED | 2,810 |
| BANK_RECONCILIATION_ISSUE | 0 |
| RECONSTRUCTION_ISSUE | 13 |
| MISSING_PAYOUT_REFERENCE | 6,378 |
| SETTLEMENT_INCONSISTENCY | 0 |
| Total | 70,224 |

Alerts are classified into four severity levels:

- LOW
- MEDIUM
- HIGH
- CRITICAL

Each alert stores its type, source record, description,
financial amount, severity, supporting evidence and
review status.

The anomaly engine supports idempotent execution
through unique anomaly keys and PostgreSQL UPSERT.

Existing human review decisions are preserved
when the same alert is detected again.

Multiple alerts may concern the same transaction.
An alert does not necessarily represent a confirmed error.

## 9. Evaluation Results

Results obtained on RecBench Small:

| Module | Precision | Recall | F1-score |
|---|---:|---:|---:|
| Bank reconciliation | 100% | 98.64% | 99.31% |
| Payout reconstruction | 98.74% | 99.90% | 99.32% |
| Settlement reconciliation | 100% | 99.9927% | 99.9963% |
| Ledger pair matching | 100% | 98.60% | 99.29% |
| Ledger group matching | 100% | 99.06% | 99.53% |
| Duplicate group detection | 100% | 100% | 100% |

The evaluation uses benchmark ground-truth relationships
and calculates precision, recall and F1-score.

The duplicate detection metrics concern exact duplicate
group membership, not the entire anomaly detection engine.

## 10. Performance

Pipeline execution time using previously ingested data:

| Processing stage | Duration |
|---|---:|
| Data quality checks | 4.98 s |
| Bank reconciliation | 6.16 s |
| Payout reconstruction | 8.87 s |
| Settlement reconciliation | 17.14 s |
| Ledger reconciliation | 91.79 s |
| Anomaly detection | 14.03 s |
| Evaluation and reports | 24.06 s |
| Total | 167.08 s |

Performance optimizations include:

- PostgreSQL composite indexes
- Updated database statistics using ANALYZE
- Temporary tables
- Candidate filtering
- Bulk data ingestion
- Set-based SQL processing

Execution times depend on hardware and database state.

## 11. Automated Testing

The project contains 45 successfully executed tests.

Test coverage includes:

- Reconciliation logic
- Amount and currency consistency
- Date tolerance
- Missing references
- Ambiguous matches
- One-to-many relationships
- Subset-sum reconstruction
- Anomaly detection rules
- Alert idempotency
- Preservation of human decisions
- Evaluation metrics

Database integration tests use isolated temporary tables.

## 12. Project Structure

```text
AI-Financial-Close-Agent/
|
|-- data/
|   |-- raw/
|   |-- processed/
|   |-- sources/
|
|-- notebooks/
|   |-- 01_eda.py
|   |-- 02_data_profiling.py
|
|-- sql/
|   |-- 01_create_schema.sql
|   |-- ...
|   |-- 11_performance_indexes.sql
|
|-- src/
|   |-- database.py
|   |-- ingestion.py
|   |-- ingest_evaluation.py
|   |-- data_quality.py
|   |-- reconciliation.py
|   |-- payout_reconstruction.py
|   |-- settlement_reconciliation.py
|   |-- ledger_reconciliation.py
|   |-- anomaly_detection.py
|   |-- evaluation.py
|   |-- reconstruction_evaluation.py
|   |-- settlement_evaluation.py
|   |-- ledger_evaluation.py
|   |-- anomaly_evaluation.py
|   |-- agent/
|       |-- agent.py
|       |-- tools.py
|
|-- tests/
|-- outputs/
|-- main.py
|-- app.py
|-- docker-compose.yml
|-- requirements.txt
|-- .env.example
|-- .gitignore
|-- README.md
```

## 13. Installation

### Create a Python virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Configure environment variables

```powershell
Copy-Item .env.example .env
```

Configure the PostgreSQL credentials and connection
settings in the .env file.

### Start PostgreSQL

```powershell
docker compose up -d
docker compose ps
```

### Initialize the database

Execute the SQL scripts in numerical order.

```powershell
Get-ChildItem sql -Filter *.sql |
Sort-Object Name |
ForEach-Object {
    Get-Content $_.FullName -Raw |
    docker exec -i financial_close_db psql `
    -U finance_user -d financial_close `
    -v ON_ERROR_STOP=1

    if ($LASTEXITCODE -ne 0) {
        throw "SQL initialization failed"
    }
}
```

### Download the dataset

```powershell
hf download end-close/recbench --repo-type dataset --include "small/**/*.parquet" --local-dir data/sources/recbench
```

## 14. Running the Pipeline

Full execution, including data ingestion:

```powershell
python main.py
```

Execution using previously ingested data:

```powershell
python main.py --skip-ingestion
```

Run automated tests:

```powershell
python -m pytest tests/ -v
```

## 15. Generated Outputs

Evaluation reports are stored in the outputs directory:

- bank_evaluation.json
- reconstruction_evaluation.json
- settlement_evaluation.json
- ledger_evaluation.json
- anomaly_evaluation.json

Business results and anomaly evidence are stored
in PostgreSQL.

## 16. AI Agent Integration

The planned Mistral-based agent will consume
structured reconciliation results and anomaly evidence.

Its intended responsibilities include:

- Investigating financial anomalies
- Explaining reconciliation failures
- Providing evidence-based recommendations
- Proposing accounting adjustments
- Generating financial closing reports

Sensitive accounting actions must require human approval.

The deterministic pipeline remains responsible for
financial matching and numerical calculations.

AI agent integration and end-to-end validation
are pending.

## 17. Limitations

- Evaluation is based on a synthetic benchmark.
- Independent real-world validation is required.
- Subset-sum reconstruction has exponential complexity.
- Some ambiguous and incomplete relationships remain unresolved.
- Anomaly severity levels are based on predefined rules.
- Historical alert lifecycle management requires further work.
- The complete pipeline is not a single atomic transaction.
- Fresh database initialization requires end-to-end validation.

## 18. Project Status

Data engineering pipeline: Implemented.

Reconciliation engine: Implemented and evaluated.

Anomaly detection: Implemented and tested.

Pipeline orchestration: Validated on existing data.

AI agent integration: Pending.

## 19. Academic Context

Engineering Final-Year Academic Project (PFA).

ENSIAS - Digital Engineering for Finance.
