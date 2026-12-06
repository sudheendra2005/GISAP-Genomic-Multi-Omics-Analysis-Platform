# GISAP UI/UX Design System & Specifications

## 1. Design Philosophy
- Inspired by modern minimalist design principles (Emil Kowalski / 21st.dev style): clean typography, purposeful micro-interactions, accessible contrast, smooth transitions, and `prefers-reduced-motion` compliance.
- Cohesive color palette utilizing deep slate/midnight backgrounds, vibrant biological accent tones (emerald green for DNA, cyan for RNA, violet for proteins), and high-contrast text.

## 2. Core Frontend Views
1. **Login & Tenant Switcher**: Fast switching between organizational tenants with secure token storage.
2. **Dataset Upload & Validation**: Drag-and-drop FASTA/FASTQ uploader with real-time validation feedback and progress indicators.
3. **Job Submission & Status**: Parameter configuration for BLAST/DIAMOND jobs with live job status polling and SSE updates.
4. **BLAST Hit Explorer**: Tabular and graphical exploration of sequence similarity hits, alignment scores, E-values, and identities.
5. **Provenance Lineage Viewer**: Interactive graph or tree representation tracing data from original source files to analytical outputs and reference databases.
