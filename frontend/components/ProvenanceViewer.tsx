import React, { useEffect, useState } from 'react';
import { GitBranch, ShieldCheck, Database, Cpu } from 'lucide-react';
import { apiService } from '../services/api';

interface ProvenanceViewerProps {
  tenantId: string;
  jobId: string | null;
}

export const ProvenanceViewer: React.FC<ProvenanceViewerProps> = ({ tenantId, jobId }) => {
  const [provenance, setProvenance] = useState<any>(null);

  useEffect(() => {
    if (!jobId) return;
    apiService.getJobProvenance(jobId, tenantId)
      .then((data) => setProvenance(data))
      .catch(() => setProvenance(null));
  }, [jobId, tenantId]);

  if (!jobId || !provenance) return null;

  const entities = provenance.w3c_prov?.entity || {};
  const activities = provenance.w3c_prov?.activity || {};

  return (
    <section className="panel provenance-panel" aria-labelledby="provenance-title">
      <header className="panel-header">
        <h2 className="panel-title" id="provenance-title"><GitBranch size={21} aria-hidden="true" /> Provenance</h2>
        <p className="panel-description">A traceable record of input, analysis, and output.</p>
      </header>

      <ol className="lineage-flow">
        <li className="lineage-node lineage-node--input">
          <div className="lineage-node__type"><Database size={14} aria-hidden="true" /> Input dataset</div>
          <strong>{entities['dataset:raw']?.['prov:label'] || 'Raw Sequences'}</strong>
          <span>SHA: <code>{entities['dataset:version']?.sha256?.substring(0, 10)}...</code></span>
        </li>
        <li className="lineage-node lineage-node--activity">
          <div className="lineage-node__type"><Cpu size={14} aria-hidden="true" /> Scientific activity</div>
          <strong>{activities['activity:analysis_run']?.engine || 'BLAST+ Nextflow'}</strong>
          <span>REF: {entities['reference_db:target']?.version || 'project_sequences'}</span>
        </li>
        <li className="lineage-node lineage-node--output">
          <div className="lineage-node__type"><ShieldCheck size={14} aria-hidden="true" /> Analytical artifact</div>
          <strong>Apache Parquet / Iceberg</strong>
          <span>TYPE: {provenance.metadata?.evidence_type || 'validated_algorithmic'}</span>
        </li>
      </ol>

      <div className="lineage-id">
        <strong>Immutable lineage ID</strong>
        <code>{provenance.metadata?.provenance_id}</code>
      </div>
    </section>
  );
};
