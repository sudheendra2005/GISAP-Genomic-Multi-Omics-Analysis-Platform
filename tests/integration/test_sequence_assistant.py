import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.api.deps import get_db
from backend.app.main import app
from backend.database.models import (
    AuditLog,
    Base,
    Dataset,
    DatasetVersion,
    Job,
    Project,
    ProvenanceRecord,
    Tenant,
)
from backend.services.sequence_assistant import answer_sequence_question


@pytest.fixture
def assistant_api():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = test_session()
    db.add_all([
        Tenant(id="tenant-assistant-a", name="Assistant tenant A"),
        Tenant(id="tenant-assistant-b", name="Assistant tenant B"),
        Project(id="project-assistant-a", tenant_id="tenant-assistant-a", name="Project A"),
        Project(id="project-assistant-b", tenant_id="tenant-assistant-b", name="Project B"),
        Dataset(
            id="dataset-assistant-a",
            tenant_id="tenant-assistant-a",
            project_id="project-assistant-a",
            name="sample.fa",
            sequence_type="dna",
            format="fasta",
            s3_uri="s3://raw-sequences/tenant-a/sample.fa",
        ),
        Dataset(
            id="dataset-assistant-b",
            tenant_id="tenant-assistant-b",
            project_id="project-assistant-b",
            name="other.fa",
            sequence_type="dna",
            format="fasta",
            s3_uri="s3://raw-sequences/tenant-b/other.fa",
        ),
        DatasetVersion(
            id="version-assistant-a",
            tenant_id="tenant-assistant-a",
            dataset_id="dataset-assistant-a",
            version_number=1,
            sha256_hash="a" * 64,
            sequence_count=2,
            total_bp=120,
            s3_uri="s3://raw-sequences/tenant-a/sample.fa",
            is_valid=True,
        ),
        DatasetVersion(
            id="version-assistant-b",
            tenant_id="tenant-assistant-b",
            dataset_id="dataset-assistant-b",
            version_number=1,
            sha256_hash="b" * 64,
            sequence_count=1,
            total_bp=80,
            s3_uri="s3://raw-sequences/tenant-b/other.fa",
            is_valid=True,
        ),
        Job(
            id="job-assistant-a",
            tenant_id="tenant-assistant-a",
            project_id="project-assistant-a",
            dataset_version_id="version-assistant-a",
            job_type="blast",
            status="completed",
            provenance_id="provenance-assistant-a",
        ),
    ])
    db.add(ProvenanceRecord(
        tenant_id="tenant-assistant-a",
        job_id="job-assistant-a",
        entity_type="analysis_artifact",
        entity_id="s3://results/job-assistant-a/hits.parquet",
        engine_name="NCBI BLAST+",
        tool_version="2.16.0",
        reference_db_version="project_sequences",
        evidence_type="validated_algorithmic",
        lineage_json=json.dumps({
            "w3c_prov": {
                "entity": {
                    "analysis:summary": {
                        "summary_available": True,
                        "total_hits": 1,
                        "reference_dataset_count": 1,
                        "top_hit": {
                            "sseqid": "ref-seq-1",
                            "pident": 96.5,
                            "length": 80,
                            "qstart": 2,
                            "qend": 81,
                            "evalue": 1e-20,
                        },
                    },
                },
            },
        }),
    ))
    db.commit()

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app), db
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        engine.dispose()


def test_global_question_is_scoped_and_links_reference_resources():
    response = answer_sequence_question(
        "Can you search all sequences worldwide?",
        {
            "version_id": "version-1",
            "version_number": 1,
            "name": "sample.fa",
            "sequence_type": "dna",
            "format": "fasta",
            "is_valid": True,
            "sequence_count": 2,
            "total_length": 120,
            "sha256_hash": "a" * 64,
        },
    )

    assert "cannot search every sequence worldwide" in response["answer"]
    assert "does not send your sequence" in response["answer"]
    assert {resource["label"] for resource in response["resources"]} == {
        "NCBI BLAST",
        "UniProt",
        "NCBI Datasets",
    }


def test_function_question_reports_alignment_without_assigning_function():
    response = answer_sequence_question(
        "What is the biological meaning of this hit?",
        {
            "version_id": "version-1",
            "version_number": 1,
            "name": "sample.fa",
            "sequence_type": "dna",
            "format": "fasta",
            "is_valid": True,
            "sequence_count": 2,
            "total_length": 120,
            "sha256_hash": "a" * 64,
        },
        {
            "job_id": "job-1",
            "status": "completed",
            "summary_available": True,
            "total_hits": 1,
            "reference_dataset_count": 1,
            "engine_name": "NCBI BLAST+",
            "top_hit": {
                "sseqid": "ref-seq-1",
                "pident": 96.5,
                "length": 80,
                "qstart": 2,
                "qend": 81,
                "evalue": 1e-20,
            },
        },
    )

    assert "96.5% identity" in response["answer"]
    assert "No biological function is assigned" in response["answer"]
    assert response["evidence_type"] == "validated_algorithmic"


def test_assistant_endpoint_returns_scoped_evidence_and_does_not_log_question(assistant_api):
    client, db = assistant_api
    response = client.post(
        "/api/v1/assistant/sequence",
        headers={"X-Tenant-ID": "tenant-assistant-a"},
        json={
            "dataset_version_id": "version-assistant-a",
            "job_id": "job-assistant-a",
            "question": "What is the biological meaning of this match?",
        },
    )

    assert response.status_code == 200
    assert "ref-seq-1" in response.json()["answer"]
    assert "No biological function is assigned" in response.json()["answer"]
    assert db.query(AuditLog).one().details == (
        "Local sequence assistant query; job=job-assistant-a"
    )
    assert "biological meaning" not in db.query(AuditLog).one().details


def test_assistant_endpoint_prevents_cross_tenant_dataset_access(assistant_api):
    client, _ = assistant_api
    response = client.post(
        "/api/v1/assistant/sequence",
        headers={"X-Tenant-ID": "tenant-assistant-a"},
        json={
            "dataset_version_id": "version-assistant-b",
            "question": "Summarize this dataset",
        },
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Dataset version not found for this tenant"
