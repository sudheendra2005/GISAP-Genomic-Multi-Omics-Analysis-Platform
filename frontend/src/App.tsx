import React, { useState } from 'react';
import { TenantSwitcher } from '../components/TenantSwitcher';
import { DatasetUpload } from '../components/DatasetUpload';
import { JobSubmission } from '../components/JobSubmission';
import { LiveJobStatus } from '../components/LiveJobStatus';
import { BlastHitExplorer } from '../components/BlastHitExplorer';
import { SequenceAssistant } from '../components/SequenceAssistant';
import { ProvenanceViewer } from '../components/ProvenanceViewer';
import { Dna, UploadCloud, Settings2, Activity, Table2, Bot, GitBranch, Check } from 'lucide-react';

type StepState = 'done' | 'current' | 'todo';

interface Step {
  id: string;
  label: string;
  hint: string;
  icon: React.ReactNode;
  state: StepState;
}

export const App: React.FC = () => {
  const [currentTenant, setCurrentTenant] = useState('ssit-tumakuru');
  const [activeVersionId, setActiveVersionId] = useState<string | null>(null);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [activeSequenceType, setActiveSequenceType] = useState<'dna' | 'rna' | 'protein'>('dna');
  const [activeJobId, setActiveJobId] = useState<string | null>(null);
  const [activeJobComplete, setActiveJobComplete] = useState(false);

  const handleValidationComplete = (
    _dsId: string,
    verId: string,
    _sha: string,
    projectId: string,
    sequenceType: 'dna' | 'rna' | 'protein',
  ) => {
    setActiveVersionId(verId);
    setActiveProjectId(projectId);
    setActiveSequenceType(sequenceType);
    setActiveJobId(null);
    setActiveJobComplete(false);
  };

  const handleJobSubmitted = (jobId: string) => {
    setActiveJobId(jobId);
    setActiveJobComplete(false);
  };

  const handleJobCompleted = () => {
    setActiveJobComplete(true);
  };

  const uploaded = activeVersionId !== null;
  const submitted = activeJobId !== null;

  const steps: Step[] = [
    { id: 'step-upload', label: 'Upload', hint: 'Add and validate a sequence', icon: <UploadCloud size={17} />, state: uploaded ? 'done' : 'current' },
    { id: 'step-analyze', label: 'Analyze', hint: 'Configure and run BLAST', icon: <Settings2 size={17} />, state: submitted ? 'done' : uploaded ? 'current' : 'todo' },
    { id: 'step-monitor', label: 'Monitor', hint: 'Follow the running job', icon: <Activity size={17} />, state: activeJobComplete ? 'done' : submitted ? 'current' : 'todo' },
    { id: 'step-results', label: 'Results', hint: 'Explore sequence hits', icon: <Table2 size={17} />, state: activeJobComplete ? 'current' : 'todo' },
  ];

  const tools = [
    { id: 'step-assistant', label: 'Sequence assistant', icon: <Bot size={17} /> },
    { id: 'step-provenance', label: 'Provenance', icon: <GitBranch size={17} /> },
  ];

  return (
    <div className="shell">
      <aside className="sidebar" aria-label="Workflow">
        <div className="brand-lockup">
          <div className="brand-mark" aria-hidden="true">
            <Dna size={22} />
          </div>
          <div>
            <h1 className="brand-title">GISAP</h1>
            <p className="brand-subtitle">Genomic &amp; multi-omics analysis</p>
          </div>
        </div>
        <div className="base-strip" aria-hidden="true">
          <i /><i /><i /><i />
        </div>

        <nav className="nav" aria-label="Analysis steps">
          <p className="nav-heading">Analysis</p>
          <ol className="nav-steps">
            {steps.map((s, i) => (
              <li key={s.id}>
                <a className={`nav-step nav-step--${s.state}`} href={`#${s.id}`} aria-current={s.state === 'current' ? 'step' : undefined}>
                  <span className="nav-step__marker" aria-hidden="true">
                    {s.state === 'done' ? <Check size={13} strokeWidth={3} /> : i + 1}
                  </span>
                  <span className="nav-step__text">
                    <strong>{s.label}</strong>
                    <small>{s.hint}</small>
                  </span>
                </a>
              </li>
            ))}
          </ol>

          <p className="nav-heading">Tools</p>
          <ul className="nav-tools">
            {tools.map((t) => (
              <li key={t.id}>
                <a className="nav-tool" href={`#${t.id}`}>
                  {t.icon}
                  <span>{t.label}</span>
                </a>
              </li>
            ))}
          </ul>
        </nav>

        <div className="sidebar-foot">
          <span>GISAP alpha 1.0.0</span>
          <span>Compute and storage run separately</span>
        </div>
      </aside>

      <div className="content">
        <header className="topbar">
          <div>
            <h2 className="topbar-title">Sequence analysis</h2>
            <p className="topbar-sub">
              {!uploaded
                ? 'Start by uploading a sequence file.'
                : !submitted
                  ? 'Sequence validated. Choose settings and run the analysis.'
                  : activeJobComplete
                    ? 'Analysis finished. Review hits and lineage below.'
                    : 'Analysis is running.'}
            </p>
          </div>
          <TenantSwitcher currentTenant={currentTenant} onTenantChange={setCurrentTenant} />
        </header>

        <main className="workspace">
          <div className="workspace-row">
            <div id="step-upload" className="anchor">
              <DatasetUpload tenantId={currentTenant} onValidationComplete={handleValidationComplete} />
            </div>
            <div id="step-analyze" className="anchor">
              <JobSubmission tenantId={currentTenant} datasetVersionId={activeVersionId} projectId={activeProjectId} onJobSubmitted={handleJobSubmitted} />
            </div>
          </div>
          <div id="step-monitor" className="anchor">
            <LiveJobStatus tenantId={currentTenant} jobId={activeJobId} onJobCompleted={handleJobCompleted} />
          </div>
          <div id="step-results" className="anchor">
            <BlastHitExplorer
              tenantId={currentTenant}
              jobId={activeJobId}
              jobComplete={activeJobComplete}
              sequenceType={activeSequenceType}
            />
          </div>
          <div id="step-assistant" className="anchor">
            <SequenceAssistant
              tenantId={currentTenant}
              datasetVersionId={activeVersionId}
              jobId={activeJobId}
            />
          </div>
          <div id="step-provenance" className="anchor">
            <ProvenanceViewer tenantId={currentTenant} jobId={activeJobId} />
          </div>
        </main>
      </div>
    </div>
  );
};

export default App;
