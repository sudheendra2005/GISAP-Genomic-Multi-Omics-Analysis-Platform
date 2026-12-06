import json
import uuid
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from backend.api.deps import get_db, get_tenant_id, get_current_user, require_role
from backend.database.models import AuditLog, Job, Dataset, DatasetVersion, ProvenanceRecord
from backend.workers.analysis_worker import run_job
from pydantic import BaseModel
from bioinformatics.similarity.blast_engine import BlastEngine
from bioinformatics.integration.cross_modal_schema import read_blast_hits_parquet
from backend.services.provenance_service import ProvenanceService
import os

class JobCreateRequest(BaseModel):
    project_id: str
    dataset_version_id: str
    job_type: str
    reference_db: str
    params: Optional[dict] = None

class JobResponse(BaseModel):
    job_id: str
    tenant_id: str
    project_id: str
    dataset_version_id: str
    job_type: str
    status: str
    provenance_id: str
    s3_output_uri: Optional[str] = None
    created_at: str

router = APIRouter(prefix="/jobs", tags=["Jobs"])

@router.post("", response_model=JobResponse, status_code=status.HTTP_202_ACCEPTED)
def submit_analysis_job(
    req: JobCreateRequest,
    tenant_id: str = Depends(get_tenant_id),
    current_user: dict = Depends(require_role(["admin", "bioinformatician", "analyst"])),
    db: Session = Depends(get_db)
):
    if req.reference_db != "project_sequences":
        raise HTTPException(status_code=422, detail="Only the project_sequences reference set is currently supported")

    ds_ver = db.query(DatasetVersion).filter(
        DatasetVersion.id == req.dataset_version_id,
        DatasetVersion.tenant_id == tenant_id
    ).first()
    if not ds_ver or not ds_ver.is_valid:
        raise HTTPException(status_code=400, detail="Invalid or missing dataset version for this tenant")

    job_id = str(uuid.uuid4())
    prov_id = f"prov-{uuid.uuid4()}"

    new_job = Job(
        id=job_id,
        tenant_id=tenant_id,
        project_id=req.project_id,
        dataset_version_id=req.dataset_version_id,
        job_type=req.job_type,
        status="pending",
        params=json.dumps(req.params or {}),
        provenance_id=prov_id
    )
    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    # Execute
    run_job(job_id)

    return JobResponse(
        job_id=new_job.id,
        tenant_id=new_job.tenant_id,
        project_id=new_job.project_id,
        dataset_version_id=new_job.dataset_version_id,
        job_type=new_job.job_type,
        status=new_job.status,
        provenance_id=new_job.provenance_id,
        s3_output_uri=new_job.s3_output_uri,
        created_at=new_job.created_at.isoformat()
    )

@router.get("/{id}")
def get_job_status(
    id: str,
    tenant_id: str = Depends(get_tenant_id),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    job = db.query(Job).filter(Job.id == id, Job.tenant_id == tenant_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found or access denied")
    return {
        "job_id": job.id,
        "status": job.status,
        "error_message": job.error_message,
        "s3_output_uri": job.s3_output_uri,
        "created_at": job.created_at.isoformat(),
        "updated_at": job.updated_at.isoformat()
    }

@router.get("/{id}/results")
def get_job_results(
    id: str,
    tenant_id: str = Depends(get_tenant_id),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    job = db.query(Job).filter(Job.id == id, Job.tenant_id == tenant_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if job.status != "completed":
        return {
            "job_id": job.id,
            "status": job.status,
            "hits": [],
            "total_hits": 0,
            "message": f"Job is currently {job.status}"
        }

    # Retrieve Parquet results from S3 / local storage
    if not job.s3_output_uri:
        return {"job_id": job.id, "status": "completed", "hits": [], "total_hits": 0}

    temp_path = f"/tmp/results_{id}.parquet"
    if not os.path.exists(temp_path):
        return {"job_id": job.id, "status": "completed", "hits": [], "total_hits": 0}

    hits = read_blast_hits_parquet(temp_path)

    return {
        "job_id": job.id,
        "status": "completed",
        "provenance_id": job.provenance_id,
        "s3_output_uri": job.s3_output_uri,
        "total_hits": len(hits),
        "hits": hits
    }

@router.get("/{id}/provenance")
def get_job_provenance(
    id: str,
    tenant_id: str = Depends(get_tenant_id),
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    job = db.query(Job).filter(Job.id == id, Job.tenant_id == tenant_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    lineage = ProvenanceService.get_job_provenance(db, tenant_id, id)
    return lineage
