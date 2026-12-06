import json
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.api.deps import get_current_user, get_db, get_tenant_id, require_role
from backend.database.models import AuditLog, Dataset, DatasetVersion, Job, ProvenanceRecord
from backend.services.sequence_assistant import answer_sequence_question

router = APIRouter(prefix="/assistant", tags=["Sequence Assistant"])


class SequenceQuestion(BaseModel):
    dataset_version_id: str
    job_id: Optional[str] = None
    question: str = Field(..., min_length=2, max_length=500)


class AssistantResource(BaseModel):
    label: str
    url: str


class SequenceAnswer(BaseModel):
    answer: str
    evidence_type: str
    evidence: List[str]
    resources: List[AssistantResource]
    data_scope: str


@router.post("/sequence", response_model=SequenceAnswer)
def ask_sequence_question(
    req: SequenceQuestion,
    tenant_id: str = Depends(get_tenant_id),
    current_user: dict = Depends(require_role(["admin", "bioinformatician", "analyst"])),
    db: Session = Depends(get_db),
):
    version = db.query(DatasetVersion).filter(
        DatasetVersion.id == req.dataset_version_id,
        DatasetVersion.tenant_id == tenant_id,
    ).first()
    if not version:
        raise HTTPException(status_code=404, detail="Dataset version not found for this tenant")

    dataset = db.query(Dataset).filter(
        Dataset.id == version.dataset_id,
        Dataset.tenant_id == tenant_id,
    ).first()
    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found for this tenant")

    analysis = None
    if req.job_id:
        job = db.query(Job).filter(
            Job.id == req.job_id,
            Job.tenant_id == tenant_id,
            Job.project_id == dataset.project_id,
            Job.dataset_version_id == version.id,
        ).first()
        if not job:
            raise HTTPException(status_code=404, detail="Analysis job not found for this dataset and tenant")

        analysis = {"job_id": job.id, "status": job.status, "provenance_id": job.provenance_id}
        provenance = db.query(ProvenanceRecord).filter(
            ProvenanceRecord.tenant_id == tenant_id,
            ProvenanceRecord.job_id == job.id,
        ).order_by(ProvenanceRecord.created_at.desc()).first()
        if provenance:
            lineage = json.loads(provenance.lineage_json)
            summary = lineage.get("w3c_prov", {}).get("entity", {}).get("analysis:summary", {})
            analysis.update(summary)
            analysis["summary_available"] = bool(summary.get("summary_available"))
            analysis["engine_name"] = provenance.engine_name

    response = answer_sequence_question(
        req.question,
        {
            "version_id": version.id,
            "version_number": version.version_number,
            "name": dataset.name,
            "sequence_type": dataset.sequence_type,
            "format": dataset.format,
            "is_valid": version.is_valid,
            "sequence_count": version.sequence_count,
            "total_length": version.total_bp,
            "sha256_hash": version.sha256_hash,
        },
        analysis,
    )

    db.add(AuditLog(
        tenant_id=tenant_id,
        user_id=current_user.get("sub"),
        action="ASSISTANT_QUERY",
        resource_type="dataset_version",
        resource_id=version.id,
        details=f"Local sequence assistant query; job={req.job_id or 'none'}",
    ))
    db.commit()
    return response
