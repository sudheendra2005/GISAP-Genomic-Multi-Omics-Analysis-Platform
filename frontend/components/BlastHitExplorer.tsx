import React, { useEffect, useState } from 'react';
import { Dna } from 'lucide-react';
import { apiService } from '../services/api';

interface BlastHitExplorerProps {
  tenantId: string;
  jobId: string | null;
  jobComplete: boolean;
  sequenceType: 'dna' | 'rna' | 'protein';
}

interface BlastHit {
  qseqid: string;
  sseqid: string;
  pident: number;
  length: number;
  qstart: number;
  qend: number;
  sstart: number;
  send: number;
  bitscore: number;
  evalue: number;
}

export const selectPotentialFragment = (hits: readonly BlastHit[]): BlastHit | null =>
  hits.reduce<BlastHit | null>((best, hit) => {
    if (!best) return hit;
    if (hit.evalue !== best.evalue) return hit.evalue < best.evalue ? hit : best;
    if (hit.bitscore !== best.bitscore) return hit.bitscore > best.bitscore ? hit : best;
    return hit.length > best.length ? hit : best;
  }, null);

export const BlastHitExplorer: React.FC<BlastHitExplorerProps> = ({
  tenantId,
  jobId,
  jobComplete,
  sequenceType,
}) => {
  const [hits, setHits] = useState<BlastHit[]>([]);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [engineName, setEngineName] = useState<string | null>(null);
  const [referenceDatasetCount, setReferenceDatasetCount] = useState(0);
  const potentialFragment = selectPotentialFragment(hits);
  const sequenceUnit = sequenceType === 'protein' ? 'aa' : 'nt';

  useEffect(() => {
    if (!jobId || !jobComplete) {
      setHits([]);
      setLoading(Boolean(jobId));
      setErrorMessage(null);
      setEngineName(null);
      setReferenceDatasetCount(0);
      return;
    }

    let active = true;
    setLoading(true);
    setErrorMessage(null);
    setEngineName(null);
    apiService.getJobResults(jobId, tenantId)
      .then((res) => {
        if (active) {
          setHits(res.hits || []);
          setEngineName(res.engine_name || null);
          setReferenceDatasetCount(res.reference_dataset_count || 0);
        }
      })
      .catch((error: unknown) => {
        if (active) setErrorMessage(error instanceof Error ? error.message : String(error));
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => { active = false; };
  }, [jobId, tenantId, jobComplete]);

  if (!jobId) return null;

  return (
    <section className="panel results-panel" aria-labelledby="results-title">
      <header className="panel-header">
        <h2 className="panel-title" id="results-title"><Dna size={21} aria-hidden="true" /> Sequence similarity results</h2>
      </header>

      {!loading && !errorMessage && (
        <aside className="fragment-signal" aria-label="Potential biological signal" role="status">
          <strong className="fragment-signal__title">Potential fragment signal</strong>
          {potentialFragment ? (
            <>
              <p>
                Candidate alignment: <code>{potentialFragment.sseqid}</code>, query {potentialFragment.qstart}..{potentialFragment.qend} {sequenceUnit},
                {' '}{potentialFragment.pident.toFixed(1)}% identity, E-value {potentialFragment.evalue.toExponential(2)}.
              </p>
              <span>Sequence similarity is evidence for review, not proof of biological function.</span>
              {engineName === 'GISAP deterministic exact-seed matcher' && (
                <span>Local fallback E-values are estimates; use NCBI BLAST+ for statistical significance.</span>
              )}
            </>
          ) : (
            <>
              <p>
                {referenceDatasetCount === 0
                  ? 'No prior validated sequences compatible with this search are available in this project.'
                  : 'No matching fragment was found in the prior validated sequences for this project.'}
              </p>
              <span>This does not rule out biological relevance; it only describes this reference set.</span>
            </>
          )}
        </aside>
      )}

      {loading ? (
        <div className="empty-state"><span className="pixel-loader" aria-hidden="true" /> {jobComplete ? 'Loading analytical hits from S3...' : 'Waiting for analysis to complete...'}</div>
      ) : errorMessage ? (
        <div className="inline-alert" role="alert">Could not load BLAST results: {errorMessage}</div>
      ) : hits.length === 0 ? (
        <div className="empty-state">No hits detected above E-value threshold.</div>
      ) : (
        <div className="table-scroll">
          <table className="results-table">
            <thead>
              <tr>
                <th scope="col">Query ID</th>
                <th scope="col">Subject accession</th>
                <th scope="col">Identity</th>
                <th scope="col">Alignment length</th>
                <th scope="col">Query span</th>
                <th scope="col">Subject span</th>
                <th scope="col">Bit score</th>
                <th scope="col">E-value</th>
              </tr>
            </thead>
            <tbody>
              {hits.map((h, i) => (
                <tr key={i}>
                  <td className="sequence-id">{h.qseqid}</td>
                  <td className="accession-id">{h.sseqid}</td>
                  <td>
                    <span className={`identity-score ${h.pident >= 90 ? 'identity-score--high' : 'identity-score--medium'}`}>
                      {h.pident.toFixed(1)}%
                    </span>
                  </td>
                  <td>{h.length} {sequenceUnit}</td>
                  <td>{h.qstart}..{h.qend}</td>
                  <td>{h.sstart}..{h.send}</td>
                  <td>{h.bitscore}</td>
                  <td>{h.evalue.toExponential(2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
};
