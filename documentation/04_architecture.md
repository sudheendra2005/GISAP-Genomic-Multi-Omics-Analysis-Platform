# GISAP Architecture & System Design Document

## 1. 14-Layer Architecture Diagram
```
+-------------------------------------------------------------------------+
| Layer 1: Frontend (React + TypeScript, Tailwind, 21st.dev Style)        |
+-------------------------------------------------------------------------+
                                     | REST API / JSON / SSE
+-------------------------------------------------------------------------+
| Layer 2: Backend (Python + FastAPI, RBAC, Tenant Isolation)             |
+-------------------------------------------------------------------------+
       | Presigned URLs             | Job Dispatch          | Metadata Query
       v                            v                       v
+-----------------------+  +------------------+  +------------------------+
| Layer 7: S3 Storage   |  | Layer 3: Nextflow|  | Layer 8: PostgreSQL 16 |
| (MinIO / S3 Buckets)  |  | Workflow Engine  |  | (Control Metadata)     |
+-----------------------+  +------------------+  +------------------------+
       | Streaming                |                   ^
       v                          v                   |
+--------------------------------------------------+  |
| Layers 10-12: BLAST+, DIAMOND, HMMER Engines     |--+
+--------------------------------------------------+  | Provenance
                                                      | & Audit Logs
                                                      v
+-------------------------------------------------------------------------+
| Layer 9: Analytical Data Lake (Apache Iceberg + Parquet)                |
+-------------------------------------------------------------------------+
```

## 2. Component Interactions
1. **User Upload Flow**: Frontend requests presigned S3 URL from FastAPI → Client streams file directly to MinIO → Client calls validation endpoint → Async worker streams check, computes SHA-256, and records `DatasetVersion` in PostgreSQL.
2. **Job Execution Flow**: User submits analysis job via FastAPI → Job record created (`status=pending`) → Nextflow runner pulls container, executes BLAST/DIAMOND against reference DBs in S3, writes Parquet hits and JSON provenance → Results indexed into Iceberg/Parquet.
3. **Observability & Caching**: Redis coordinates job locks and state caching; Prometheus and Grafana scrape service and worker metrics.
