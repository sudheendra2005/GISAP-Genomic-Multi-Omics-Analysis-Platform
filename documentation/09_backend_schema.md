# GISAP Backend Database Schema Specifications

## 1. Relational Control Metadata (PostgreSQL 16)
- **tenants**: `id` (PK, String), `name` (String, Unique), `created_at` (DateTime)
- **users**: `id` (PK, String), `tenant_id` (FK -> tenants.id), `email` (String), `hashed_password` (String), `role` (String), `created_at` (DateTime)
- **projects**: `id` (PK, String), `tenant_id` (FK -> tenants.id), `name` (String), `description` (Text), `created_at` (DateTime)
- **datasets**: `id` (PK, String), `tenant_id` (FK -> tenants.id), `project_id` (FK -> projects.id), `name` (String), `sequence_type` (String: dna/rna/protein), `format` (String: fasta/fastq), `s3_uri` (String), `created_at` (DateTime)
- **dataset_versions**: `id` (PK, String), `tenant_id` (FK -> tenants.id), `dataset_id` (FK -> datasets.id), `version_number` (Int), `sha256_hash` (String), `sequence_count` (Int), `total_bp` (BigInt), `s3_uri` (String), `is_valid` (Boolean), `validation_errors` (Text), `created_at` (DateTime)
- **jobs**: `id` (PK, String), `tenant_id` (FK -> tenants.id), `project_id` (FK -> projects.id), `dataset_version_id` (FK -> dataset_versions.id), `job_type` (String), `status` (String: pending/running/completed/failed), `params` (Text), `s3_output_uri` (String), `provenance_id` (String), `error_message` (Text), `created_at` (DateTime), `updated_at` (DateTime)
- **provenance_records**: `id` (PK, String), `tenant_id` (FK -> tenants.id), `job_id` (FK -> jobs.id), `entity_type` (String), `entity_id` (String), `engine_name` (String), `tool_version` (String), `reference_db_version` (String), `evidence_type` (String), `lineage_json` (Text), `created_at` (DateTime)
- **audit_logs**: `id` (PK, String), `tenant_id` (FK -> tenants.id), `user_id` (String), `action` (String), `resource_type` (String), `resource_id` (String), `details` (Text), `ip_address` (String), `timestamp` (DateTime)

## 2. Analytical Data Lake Schema (Apache Iceberg + Parquet)
- **GenomicRegion**: Coordinates, strand, chromosome, sequence ID, `tenant_id`, `provenance_id`.
- **Transcript**: mRNA/transcript ID, gene association, `tenant_id`, `provenance_id`.
- **Protein**: Uniprot/RefSeq protein ID, sequence length, `tenant_id`, `provenance_id`.
- **DomainOrMotif**: HMMER domain/motif coordinates, score, E-value, `tenant_id`, `provenance_id`.
- **FunctionalTerm**: Gene Ontology (GO) terms, pathways, descriptions.
- **CrossModalEdge**: Graph edges (`TRANSCRIBED_FROM`, `TRANSLATED_TO`, `HAS_SIMILARITY`, `CONTAINS_DOMAIN`) carrying `provenance_id`, `tool_version`, `reference_db_version`, `confidence_score`, and `evidence_type`.
