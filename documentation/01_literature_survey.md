# GISAP Literature Survey & Review

## 1. Executive Summary
The Genomic & Multi-Omics Analysis Platform (GISAP) addresses a critical bottleneck in modern computational biology: the fragmentation of bioinformatics toolchains. Researchers studying multi-omics data (DNA, RNA, Protein) routinely juggle disparate tools for sequence storage, similarity searching (BLAST, DIAMOND, HMMER), annotation, and workflow execution. This fragmentation introduces friction, lack of reproducibility, and high maintenance overhead, particularly for non-specialized users or students.

## 2. Background & Related Work
### 2.1 Traditional Bioinformatics Portals
- **NCBI BLAST Web Interface / Standalone Tools**: Excellent for global similarity search against GenBank, but lacks integrated tenant-isolated multi-user management, custom data lake storage, and unified workflow orchestration for private datasets.
- **Galaxy Project**: A widely used workflow platform for biomedical research. While powerful, Galaxy abstracts pipeline execution behind complex tool XML wrappers and monolithic state databases that can become heavy to deploy and scale in custom enterprise or academic local hybrid environments.
- **Nextflow Tower / Seqera Labs**: Excellent for workflow execution portability across cloud (AWS/K8s) and HPC (Slurm), but requires separate integration for domain-specific user management, interactive React frontend portals, and cross-modal data lake queries.

### 2.2 Gaps Addressed by GISAP
1. **Unified Multi-Modal Storage & Querying**: Seamlessly connecting GenomicRegion (DNA), Transcript (RNA), Protein, and Domain/Motif (HMMER) data through an Apache Iceberg and Parquet analytical data lake with explicit W3C PROV-O lineage tracking.
2. **Compute-to-Data Architecture**: Keeping massive biological datasets in S3-compatible object storage (MinIO) and executing containerized Nextflow workflows close to data, preventing large FASTA/FASTQ files from saturating API server RAM.
3. **Hybrid Local-Cloud Modularity**: Designing for seamless execution on local developer/academic hardware (Docker/Apptainer) with a direct path to Kubernetes (K8s) and High-Performance Computing (Slurm) clusters.
4. **Strict AI & Validation Boundaries**: Mandating that AI-assisted annotations and literature searches (Firecrawl) are strictly tagged as `ai_suggested_hypothesis` and never overwrite or masquerade as verified algorithmic alignments (`validated_algorithmic`).
