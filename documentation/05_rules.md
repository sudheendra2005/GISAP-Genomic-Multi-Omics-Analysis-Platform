# GISAP Engineering Rules & Governance

## 1. Core Engineering Mandates
1. **No Heavy Compute in API**: FastAPI endpoints handle authentication, presigned URL generation, metadata retrieval, and job dispatch only. All biological compute runs in isolated Nextflow/Docker tasks.
2. **Strict Memory Bounds ($O(1)$)**: Biological sequence validation and ingestion must stream data in chunks. Entire FASTA/FASTQ files must never be loaded into RAM.
3. **Multi-Tenancy & Security**:
   - `tenant_id` is mandatory on all database tables and S3 paths.
   - Cross-tenant access attempts must immediately return HTTP 403/404.
   - Secrets and credentials must never be committed to source control or logged.
4. **Provenance & Evidence Integrity**:
   - Every analytical output must carry a W3C PROV-compatible lineage record (`provenance_id`, `engine_name`, `tool_version`, `reference_db_version`, `evidence_type`).
   - AI-generated hypotheses or web search notes (Firecrawl) must be explicitly flagged as `ai_suggested_hypothesis` and never conflated with `validated_algorithmic` results.
5. **Zero-Fabrication Rule**: Never fabricate benchmark figures, test results, file paths, or software versions.
