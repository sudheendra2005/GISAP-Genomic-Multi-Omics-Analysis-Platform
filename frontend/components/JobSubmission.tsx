import React, { useState } from 'react';
import { Play, Settings2 } from 'lucide-react';
import { apiService } from '../services/api';

interface JobSubmissionProps {
  tenantId: string;
  datasetVersionId: string | null;
  projectId: string | null;
  onJobSubmitted: (jobId: string) => void;
}

export const JobSubmission: React.FC<JobSubmissionProps> = ({ tenantId, datasetVersionId, projectId, onJobSubmitted }) => {
  const [evalue, setEvalue] = useState('10.0');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  const handleSubmit = async () => {
    if (!datasetVersionId || !projectId) return;
    setSubmitting(true);
    setErrorMsg('');

    try {
      const res = await apiService.submitJob({
        project_id: projectId,
        dataset_version_id: datasetVersionId,
        job_type: 'blast',
        params: { evalue: parseFloat(evalue) },
        reference_db: 'project_sequences',
      }, tenantId);

      onJobSubmitted(res.job_id);
    } catch (err: any) {
      setErrorMsg(err.message || 'Job submission failed');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="panel job-panel" aria-labelledby="analysis-title">
      <header className="panel-header">
        <h2 className="panel-title" id="analysis-title"><Settings2 size={21} aria-hidden="true" /> Configure analysis</h2>
        <p className="panel-description">Match against prior validated sequences in this project.</p>
      </header>

      <div className="form-grid form-grid--stacked">
        <div className="field-group">
          <label className="field-label" htmlFor="evalue">E-value cutoff</label>
          <input
            id="evalue"
            type="number"
            step="0.1"
            value={evalue}
            onChange={(e) => setEvalue(e.target.value)}
            className="pixel-control"
          />
        </div>
      </div>

      <span className="helper-text">
        DNA and RNA are searched together with BLASTN; proteins use BLASTP. Cross-tenant sequences are never included.
      </span>

      <button
        className="pixel-button pixel-button--secondary"
        onClick={handleSubmit}
        disabled={!datasetVersionId || !projectId || submitting}
      >
        <Play size={16} />
        {submitting ? 'Submitting analysis...' : 'Run analysis'}
      </button>

      {!datasetVersionId && (
        <span className="helper-text">
          Validate a sequence first to enable analysis.
        </span>
      )}

      {errorMsg && (
        <div className="inline-alert" role="alert">
          {errorMsg}
        </div>
      )}
    </section>
  );
};
