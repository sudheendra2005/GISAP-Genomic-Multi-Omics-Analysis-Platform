# GISAP Technical Requirements Document (TRD)

## 1. Technology Stack & Layer Specifications
1. **Frontend**: React 18+, TypeScript, Vite, Tailwind CSS, Lucide icons, Cytoscape/D3 (for provenance graphs).
2. **Backend**: Python 3.10+, FastAPI, Pydantic v2, SQLAlchemy 2.0 (async/sync sessions), Alembic (migrations).
3. **Database (Control Plane)**: PostgreSQL 16 (tenants, users, projects, datasets, dataset_versions, jobs, provenance_records, audit_logs).
4. **Object Storage**: S3-compatible storage (MinIO) with buckets: `raw-sequences`, `intermediates`, `results`, `reference-dbs`.
5. **Workflow & Execution Engine**: Nextflow, Docker, Apptainer.
6. **Analytical Data Lake**: Apache Iceberg + Parquet (partitioned cross-modal tables).
7. **Caching & Coordination**: Redis 7 (job status caching, queue state, distributed locks).
8. **Sequence Search Engines**: BLAST+ (nucleotide), DIAMOND (protein similarity), HMMER (domain profiling).
9. **Observability**: Prometheus + Grafana.

## 2. System Constraints & Limits
- **Memory Bound**: FastAPI API workers must never read full FASTA/FASTQ files into RAM. All large uploads stream directly to MinIO via S3 presigned URLs.
- **Tenant Isolation**: Every database operation and S3 object path prefix must incorporate `tenant_id`.
- **Provenance Integrity**: Immutable provenance records must be generated for every job execution, linking tool versions and reference DB hashes.
