const API_BASE = '/api/v1';

export interface PresignRequest {
  project_id: string;
  name: string;
  sequence_type: 'dna' | 'rna' | 'protein';
  format: 'fasta' | 'fastq';
  filename: string;
}

export interface PresignResponse {
  dataset_id: string;
  project_id: string;
  upload_url: string;
  method: 'PUT' | 'POST';
  s3_uri: string;
  storage_tier: string;
}

export interface JobSubmission {
  project_id: string;
  dataset_version_id: string;
  job_type: string;
  params?: Record<string, any>;
  reference_db?: string;
}

export interface SequenceAssistantRequest {
  dataset_version_id: string;
  job_id?: string;
  question: string;
}

export interface SequenceAssistantResponse {
  answer: string;
  evidence_type: string;
  evidence: string[];
  resources: { label: string; url: string }[];
  data_scope: string;
}

export const apiService = {
  async presign(req: PresignRequest, tenantId: string): Promise<PresignResponse> {
    const res = await fetch(`${API_BASE}/datasets/presign`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Tenant-ID': tenantId,
      },
      body: JSON.stringify(req),
    });
    if (!res.ok) {
      let message = `Failed to request presigned upload (HTTP ${res.status})`;
      try {
        const body = await res.json();
        if (typeof body.detail === 'string') message = body.detail;
      } catch {
        // Keep the HTTP status when the error response is not JSON.
      }
      throw new Error(message);
    }
    return res.json();
  },

  async uploadDirect(bucket: string, key: string, file: File) {
    const formData = new FormData();
    formData.append('file', file);
    const res = await fetch(`${API_BASE}/datasets/upload-direct?bucket=${bucket}&key=${key}`, {
      method: 'POST',
      body: formData,
    });
    if (!res.ok) throw new Error(`Upload failed: ${res.statusText}`);
    return res.json();
  },

  async validate(datasetId: string, tenantId: string) {
    const res = await fetch(`${API_BASE}/datasets/${datasetId}/validate`, {
      method: 'POST',
      headers: { 'X-Tenant-ID': tenantId },
    });
    if (!res.ok) throw new Error(`Validation failed: ${res.statusText}`);
    return res.json();
  },

  async submitJob(sub: JobSubmission, tenantId: string) {
    const res = await fetch(`${API_BASE}/jobs`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Tenant-ID': tenantId,
      },
      body: JSON.stringify(sub),
    });
    if (!res.ok) throw new Error(`Job submission failed: ${res.statusText}`);
    return res.json();
  },

  async getJobStatus(jobId: string, tenantId: string) {
    const res = await fetch(`${API_BASE}/jobs/${jobId}`, {
      headers: { 'X-Tenant-ID': tenantId },
    });
    if (!res.ok) {
      let message = `Failed to get status (HTTP ${res.status})`;
      try {
        const body = await res.json();
        if (typeof body.detail === 'string') message = body.detail;
      } catch {
        // Keep the HTTP status when the error response is not JSON.
      }
      throw new Error(message);
    }
    return res.json();
  },

  async getJobResults(jobId: string, tenantId: string) {
    const res = await fetch(`${API_BASE}/jobs/${jobId}/results`, {
      headers: { 'X-Tenant-ID': tenantId },
    });
    if (!res.ok) throw new Error(`Failed to get results: ${res.statusText}`);
    return res.json();
  },

  async getJobProvenance(jobId: string, tenantId: string) {
    const res = await fetch(`${API_BASE}/jobs/${jobId}/provenance`, {
      headers: { 'X-Tenant-ID': tenantId },
    });
    if (!res.ok) throw new Error(`Failed to get provenance: ${res.statusText}`);
    return res.json();
  },

  async askSequenceAssistant(
    req: SequenceAssistantRequest,
    tenantId: string,
  ): Promise<SequenceAssistantResponse> {
    const res = await fetch(`${API_BASE}/assistant/sequence`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Tenant-ID': tenantId,
      },
      body: JSON.stringify(req),
    });
    if (!res.ok) {
      let message = `Assistant request failed (HTTP ${res.status})`;
      try {
        const body = await res.json();
        if (typeof body.detail === 'string') message = body.detail;
      } catch {
        // Keep the HTTP status when the error response is not JSON.
      }
      throw new Error(message);
    }
    return res.json();
  },
};
