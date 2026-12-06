import React, { useState } from 'react';
import { UploadCloud, CheckCircle2, AlertCircle } from 'lucide-react';
import { apiService } from '../services/api';

interface DatasetUploadProps {
  tenantId: string;
  onValidationComplete: (
    datasetId: string,
    versionId: string,
    sha: string,
    projectId: string,
    sequenceType: 'dna' | 'rna' | 'protein',
  ) => void;
}

export const DatasetUpload: React.FC<DatasetUploadProps> = ({ tenantId, onValidationComplete }) => {
  const [file, setFile] = useState<File | null>(null);
  const [seqType, setSeqType] = useState<'dna' | 'rna' | 'protein'>('dna');
  const [format, setFormat] = useState<'fasta' | 'fastq'>('fasta');
  const [status, setStatus] = useState<string>('idle');
  const [result, setResult] = useState<any>(null);
  const [errorMsg, setErrorMsg] = useState<string>('');
  const isBigWigFile = file?.name.toLowerCase().endsWith('.bw') ?? false;

  const handleUploadAndValidate = async () => {
    if (!file) return;
    const extension = file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
    const supportedExtensions = format === 'fasta' ? ['.fa', '.fasta'] : ['.fq', '.fastq'];
    if (!supportedExtensions.includes(extension)) {
      setErrorMsg(
        `This uploader accepts ${format.toUpperCase()} files (${supportedExtensions.join(', ')}). ` +
        'BigWig (.bw) files are not supported.'
      );
      return;
    }

    setStatus('uploading');
    setErrorMsg('');

    try {
      // 1. Presign
      const presign = await apiService.presign({
        project_id: 'default-project',
        name: file.name,
        sequence_type: seqType,
        format: format,
        filename: file.name,
      }, tenantId);

      // 2. Direct upload to storage
      const s3Parts = presign.s3_uri.replace('s3://', '').split('/');
      const bucket = s3Parts[0];
      const key = s3Parts.slice(1).join('/');

      await apiService.uploadDirect(bucket, key, file);

      // 3. Streaming validation
      setStatus('validating');
      const val = await apiService.validate(presign.dataset_id, tenantId);

      setResult(val);
      setStatus(val.is_valid ? 'success' : 'invalid');
      if (val.is_valid) {
        onValidationComplete(val.dataset_id, val.version_id, val.sha256_hash, presign.project_id, seqType);
      }
    } catch (err: any) {
      setStatus('error');
      setErrorMsg(err.message || 'Validation failed');
    }
  };

  return (
    <section className="panel upload-panel" aria-labelledby="upload-title">
      <header className="panel-header">
        <h2 className="panel-title" id="upload-title"><UploadCloud size={21} aria-hidden="true" /> Upload a sequence</h2>
        <p className="panel-description">FASTA or FASTQ, validated as a stream.</p>
      </header>

      <div className="form-grid">
        <div className="field-group">
          <label className="field-label" htmlFor="sequence-type">Sequence type</label>
          <select
            id="sequence-type"
            className="pixel-control"
            value={seqType}
            onChange={(e) => setSeqType(e.target.value as any)}
          >
            <option value="dna">DNA (Deoxyribonucleic Acid)</option>
            <option value="rna">RNA (Ribonucleic Acid)</option>
            <option value="protein">Protein (Amino Acid Translation)</option>
          </select>
        </div>

        <div className="field-group">
          <label className="field-label" htmlFor="sequence-format">File format</label>
          <select
            id="sequence-format"
            className="pixel-control"
            value={format}
            onChange={(e) => setFormat(e.target.value as any)}
          >
            <option value="fasta">FASTA (.fa, .fasta)</option>
            <option value="fastq">FASTQ (.fq, .fastq)</option>
          </select>
        </div>

        <div className="field-group">
          <label className="field-label" htmlFor="sequence-file">Sequence file</label>
          <input
            id="sequence-file"
            type="file"
            accept=".fa,.fasta,.fq,.fastq"
            className="file-control"
            onChange={(e) => {
              const selectedFile = e.target.files ? e.target.files[0] : null;
              setFile(selectedFile);
              setResult(null);
              setStatus('idle');
              setErrorMsg(
                selectedFile && selectedFile.name.toLowerCase().endsWith('.bw')
                  ? 'BigWig (.bw) files are not supported here. Choose a FASTA (.fa, .fasta) or FASTQ (.fq, .fastq) sequence file.'
                  : ''
              );
            }}
          />
        </div>
      </div>

      <button
        className="pixel-button pixel-button--primary"
        onClick={handleUploadAndValidate}
        disabled={!file || isBigWigFile || status === 'uploading' || status === 'validating'}
      >
        {status === 'uploading' ? 'Uploading file...' : status === 'validating' ? 'Validating sequence...' : 'Upload and validate'}
      </button>

      {result && (
        <div
          className={`validation-card ${result.is_valid ? 'validation-card--valid' : 'validation-card--invalid'}`}
          role={result.is_valid ? 'status' : 'alert'}
        >
          <div className="validation-card__heading">
            {result.is_valid ? <CheckCircle2 size={19} aria-hidden="true" /> : <AlertCircle size={19} aria-hidden="true" />}
            <span>{result.is_valid ? 'Validation passed' : 'Validation failed'}</span>
          </div>
          <div className="validation-card__details">
            <div><strong>SHA-256 digest</strong><code>{result.sha256_hash}</code></div>
            <div><strong>Parsed records</strong><span>{result.sequence_count} sequences</span></div>
            <div><strong>Total sequence length</strong><span>{result.total_bp.toLocaleString()} {seqType === 'protein' ? 'aa' : 'bp'}</span></div>
            {result.errors?.length > 0 && (
              <div className="validation-errors">
                <strong>Errors</strong><span>{result.errors.join(', ')}</span>
              </div>
            )}
          </div>
        </div>
      )}

      {errorMsg && (
        <div className="inline-alert" role="alert">
          Error: {errorMsg}
        </div>
      )}
    </section>
  );
};
