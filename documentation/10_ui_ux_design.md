# GISAP UI/UX Design Specifications & Wireframes

## 1. Layout Structure
- **Global Header**: GISAP branding, Tenant Switcher dropdown (`ssit-tumakuru`), User Profile badge, and System Health indicator.
- **Sidebar Navigation**:
  - Dashboard
  - Datasets & Upload
  - Job Dispatch & Status
  - BLAST Hit Explorer
  - Provenance Viewer
  - System Monitoring (Grafana embedded link)

## 2. Component Specifications
- **Dataset Uploader**: Drag-and-drop zone with instant file validation feedback, progress bar streaming directly to S3 presigned URLs, and checksum verification output.
- **Job Status Monitor**: Real-time status cards (Pending, Running, Completed, Failed) with color-coded badges and auto-refresh intervals.
- **BLAST Hit Explorer**: Interactive data table displaying query ID, subject ID, % identity, alignment length, mismatches, gap opens, e-value, bit score, and confidence scores.
- **Provenance Graph**: Interactive node-link visualization showing lineage from raw dataset version to workflow run, reference DB, and final analytical output.
