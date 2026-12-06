import React, { useEffect, useState } from 'react';
import { Loader2, CheckCircle2, XCircle } from 'lucide-react';
import { apiService } from '../services/api';

interface LiveJobStatusProps {
  tenantId: string;
  jobId: string | null;
  onJobCompleted: (jobId: string) => void;
}

export const LiveJobStatus: React.FC<LiveJobStatusProps> = ({ tenantId, jobId, onJobCompleted }) => {
  const [jobInfo, setJobInfo] = useState<any>(null);
  const [statusError, setStatusError] = useState<string | null>(null);

  useEffect(() => {
    if (!jobId) return;

    let active = true;
    setJobInfo(null);
    setStatusError(null);
    const poll = async () => {
      try {
        const info = await apiService.getJobStatus(jobId, tenantId);
        if (active) {
          setJobInfo(info);
          setStatusError(null);
          if (info.status === 'completed') {
            onJobCompleted(jobId);
          } else if (info.status === 'failed') {
            // Stopped polling on failure
          } else {
            setTimeout(poll, 1500);
          }
        }
      } catch (error) {
        if (active) {
          setStatusError(error instanceof Error ? error.message : String(error));
          setTimeout(poll, 2500);
        }
      }
    };

    poll();
    return () => { active = false; };
  }, [jobId, tenantId]);

  if (!jobId || (!jobInfo && !statusError)) return null;

  const isComplete = jobInfo?.status === 'completed';
  const isFailed = jobInfo?.status === 'failed';
  const statusClass = isComplete ? 'complete' : isFailed ? 'failed' : 'active';

  return (
    <section className="panel job-status-panel" aria-labelledby="job-status-title">
      <div className="job-status-panel__main">
        <div>
          <h2 className="panel-title" id="job-status-title">
            Analysis status
            <span className={`status-label status-label--${statusClass}`} role="status" aria-live="polite">{jobInfo?.status ?? 'connecting'}</span>
          </h2>
          <span className="job-id">Job ID <code>{jobId}</code></span>
        </div>
        <div className={`job-status-icon job-status-icon--${statusClass}`} aria-label={`Job ${jobInfo?.status ?? 'connecting'}`}>
          {!jobInfo || jobInfo.status === 'running' || jobInfo.status === 'pending' ? (
            <Loader2 className="pixel-spinner" size={24} aria-hidden="true" />
          ) : isComplete ? (
            <CheckCircle2 size={24} aria-hidden="true" />
          ) : (
            <XCircle size={24} aria-hidden="true" />
          )}
        </div>
      </div>

      {jobInfo?.s3_output_uri && (
        <div className="artifact-line">
          <strong>S3 Parquet artifact</strong><code>{jobInfo.s3_output_uri}</code>
        </div>
      )}

      {statusError && (
        <div className="inline-alert" role="alert">
          Could not refresh job status; retrying: {statusError}
        </div>
      )}

      {jobInfo?.error_message && (
        <div className="inline-alert" role="alert">
          Error: {jobInfo.error_message}
        </div>
      )}
    </section>
  );
};
