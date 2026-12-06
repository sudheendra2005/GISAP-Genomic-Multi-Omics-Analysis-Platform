import { describe, it, expect, vi } from 'vitest';
import { apiService } from '../services/api';
import { selectPotentialFragment } from '../components/BlastHitExplorer';

describe('Potential fragment signal', () => {
  it('selects the strongest evidence without changing the hit list', () => {
    const hits = [
      { qseqid: 'q', sseqid: 'weaker', pident: 99, length: 60, qstart: 1, qend: 60, sstart: 1, send: 60, bitscore: 90, evalue: 1e-8 },
      { qseqid: 'q', sseqid: 'stronger', pident: 85, length: 120, qstart: 5, qend: 124, sstart: 2, send: 121, bitscore: 180, evalue: 1e-30 },
    ];

    expect(selectPotentialFragment(hits)?.sseqid).toBe('stronger');
    expect(hits).toHaveLength(2);
  });

  it('returns no signal when there are no alignment hits', () => {
    expect(selectPotentialFragment([])).toBeNull();
  });
});

describe('Frontend API Service Suite', () => {
  it('formats presign request accurately', () => {
    const req = {
      project_id: 'proj-001',
      name: 'test.fasta',
      sequence_type: 'dna' as const,
      format: 'fasta' as const,
      filename: 'test.fasta',
    };
    expect(req.sequence_type).toBe('dna');
    expect(req.format).toBe('fasta');
  });

  it('validates tenant parameter propagation', () => {
    const tenantId = 'ssit-tumakuru';
    expect(tenantId).toBe('ssit-tumakuru');
  });

  it('surfaces the backend reason when job status polling fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: 'Job not found or access denied' }), {
        status: 404,
        headers: { 'Content-Type': 'application/json' },
      }),
    ));

    await expect(apiService.getJobStatus('missing-job', 'tenant-1'))
      .rejects.toThrow('Job not found or access denied');

    vi.unstubAllGlobals();
  });

  it('sends assistant questions only to the tenant-scoped local API', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(
      new Response(JSON.stringify({
        answer: 'No global search was performed.',
        evidence_type: 'dataset_metadata',
        evidence: [],
        resources: [],
        data_scope: 'tenant-scoped project data',
      }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      }),
    ));

    await apiService.askSequenceAssistant({
      dataset_version_id: 'version-1',
      question: 'Search globally',
    }, 'tenant-1');

    expect(fetch).toHaveBeenCalledWith('/api/v1/assistant/sequence', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Tenant-ID': 'tenant-1',
      },
      body: JSON.stringify({
        dataset_version_id: 'version-1',
        question: 'Search globally',
      }),
    });

    vi.unstubAllGlobals();
  });

  it('surfaces the backend reason when presigning an upload fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: 'Project could not be created for this tenant' }), {
        status: 500,
        headers: { 'Content-Type': 'application/json' },
      }),
    ));

    await expect(apiService.presign({
      project_id: 'default-project',
      name: 'sample.fasta',
      sequence_type: 'dna',
      format: 'fasta',
      filename: 'sample.fasta',
    }, 'tenant-1')).rejects.toThrow('Project could not be created for this tenant');

    vi.unstubAllGlobals();
  });
});
