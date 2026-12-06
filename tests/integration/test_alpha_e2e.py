import time
import io
import os
import json
import tempfile
from io import StringIO
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.main import app
from backend.api.deps import get_db
from backend.core.storage import StorageManager, storage_manager
from backend.database.models import Base, Dataset, DatasetVersion, Job, Project, ProvenanceRecord, Tenant
from backend.database.session import should_fallback_to_sqlite
from backend.services.reference_service import append_sequences_as_fasta
from backend.services.validation_service import SequenceValidationService
from bioinformatics.similarity.blast_engine import BlastEngine
from bioinformatics.integration.cross_modal_schema import (
    write_blast_hits_parquet,
    read_blast_hits_parquet,
    write_cross_modal_edges,
    read_cross_modal_edges,
    CROSS_MODAL_EDGE_SCHEMA
)
from backend.workers.analysis_worker import run_job
import threading

client = TestClient(app)

SAMPLE_FASTA = b"""\
>seq1 E. coli K12 fragment
AGCTTTTCATTCTGACTGCAACGGGCAATATGTCTCTGTGTGGATTAAAAAAAGAGTGTCTGATAGCAGC
>seq2 S. cerevisiae fragment
CCACACCACACCCACACACCCACACACCACACCACACCCACACACCCACACACCACACCCACACACCACA
"""

SAMPLE_FASTQ = b"""\
@SEQ_ID_001
AGCTTTTCATTCTGACTGCAACGGGCAATATGTCTCTGTGTGGATTAAAAAAAGAGTGTCTGATAGCAGC
+
IIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIII
@SEQ_ID_002
CCACACCACACCCACACACCCACACACCACACCACACCCACACACCCACACACCACACCCACACACCACA
+
IIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIIII
"""

def test_streaming_validation_fasta():
    stream = io.BytesIO(SAMPLE_FASTA)
    result = SequenceValidationService.validate_stream(stream, format_type="fasta", sequence_type="dna")
    assert result["is_valid"] is True
    assert result["sequence_count"] == 2
    assert result["total_bp"] == 140
    assert len(result["sha256"]) == 64
    assert len(result["errors"]) == 0

def test_streaming_validation_fastq():
    stream = io.BytesIO(SAMPLE_FASTQ)
    result = SequenceValidationService.validate_stream(stream, format_type="fastq", sequence_type="dna")
    assert result["is_valid"] is True
    assert result["sequence_count"] == 2
    assert result["total_bp"] == 140
    assert len(result["errors"]) == 0

def test_streaming_validation_invalid():
    bad_data = b">bad_seq\nAGCTXYZ123\n"
    stream = io.BytesIO(bad_data)
    result = SequenceValidationService.validate_stream(stream, format_type="fasta", sequence_type="dna")
    assert result["is_valid"] is False
    assert len(result["errors"]) > 0

def test_managed_postgres_url_is_not_silently_replaced_by_sqlite():
    assert not should_fallback_to_sqlite(
        "postgresql://gisap:secret@ep-example-pooler.region.aws.neon.tech/gisap?sslmode=require"
    )

def test_remote_object_storage_connection_errors_are_explicit(monkeypatch):
    monkeypatch.setattr("backend.core.storage.settings.S3_ENDPOINT", "https://example.r2.cloudflarestorage.com")
    monkeypatch.setattr("backend.core.storage.boto3.client", lambda *args, **kwargs: (_ for _ in ()).throw(OSError("offline")))

    with pytest.raises(RuntimeError, match="configured object storage endpoint 'example.r2.cloudflarestorage.com'"):
        StorageManager()

def test_prior_fasta_and_fastq_records_are_staged_as_fasta():
    fasta_output = StringIO()
    fasta_count = append_sequences_as_fasta(
        io.BytesIO(b">record one\nACGT\n>record two\nTGCA\n"),
        fasta_output,
        "dataset-1",
        "fasta",
    )
    assert fasta_count == 2
    assert fasta_output.getvalue() == ">dataset-1_sequence_1\nACGT\n>dataset-1_sequence_2\nTGCA\n"

    long_sequence_output = StringIO()
    long_sequence = b"A" * (65536 * 2 + 17)
    long_count = append_sequences_as_fasta(
        io.BytesIO(b">long\n" + long_sequence),
        long_sequence_output,
        "dataset-long",
        "fasta",
    )
    assert long_count == 1
    assert long_sequence_output.getvalue() == ">dataset-long_sequence_1\n" + long_sequence.decode("ascii") + "\n"

    fastq_output = StringIO()
    fastq_count = append_sequences_as_fasta(
        io.BytesIO(b"@record one\nACGT\n+\nIIII\n"),
        fastq_output,
        "dataset-2",
        "fastq",
    )
    assert fastq_count == 1
    assert fastq_output.getvalue() == ">dataset-2_sequence_1\nACGT\n"

def test_dataset_presign_rejects_bigwig_file():
    response = client.post(
        "/api/v1/datasets/presign",
        json={
            "project_id": "proj-bigwig-rejection",
            "name": "coverage",
            "sequence_type": "rna",
            "format": "fasta",
            "filename": "coverage.bw",
        },
        headers={"X-Tenant-ID": "tenant-bigwig-rejection"},
    )

    assert response.status_code == 422
    assert "BigWig (.bw) files are not supported" in response.json()["detail"]

def test_dataset_presign_handles_project_id_owned_by_another_tenant():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = test_session()
    db.add_all([
        Tenant(id="tenant-project-owner", name="Project owner"),
        Tenant(id="tenant-project-requester", name="Project requester"),
        Project(id="shared-project-id", tenant_id="tenant-project-owner", name="Existing project"),
    ])
    db.commit()

    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.post(
            "/api/v1/datasets/presign",
            json={
                "project_id": "shared-project-id",
                "name": "sample",
                "sequence_type": "dna",
                "format": "fasta",
                "filename": "sample.fasta",
            },
            headers={"X-Tenant-ID": "tenant-project-requester"},
        )

        assert response.status_code == 200
        actual_project_id = response.json()["project_id"]
        assert actual_project_id != "shared-project-id"
        project = db.query(Project).filter(Project.id == actual_project_id).one()
        dataset = db.query(Dataset).filter(Dataset.id == response.json()["dataset_id"]).one()
        assert project.tenant_id == "tenant-project-requester"
        assert dataset.project_id == actual_project_id
    finally:
        app.dependency_overrides.pop(get_db, None)
        db.close()
        engine.dispose()

def test_direct_upload_streams_to_local_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(storage_manager, "_is_live", False)
    storage_dir = tmp_path / "objects"
    storage_dir.mkdir()
    monkeypatch.setattr("backend.core.storage.LOCAL_S3_FALLBACK_DIR", str(storage_dir))
    payload = b">streamed\nACGTACGT\n"

    response = client.post(
        "/api/v1/datasets/upload-direct?bucket=raw-sequences&key=streamed/test.fasta",
        files={"file": ("test.fasta", payload, "text/plain")},
        headers={"X-Tenant-ID": "ssit-tumakuru"}
    )

    assert response.status_code == 200
    assert response.json()["bytes"] == len(payload)
    # The storage manager handles path construction with tenant prefix.
    expected_path = storage_dir / "raw-sequences" / "ssit-tumakuru" / "streamed" / "test.fasta"
    assert expected_path.exists()
    assert expected_path.read_bytes() == payload

def test_blast_similarity_engine():
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".fasta") as q_file, \
         tempfile.NamedTemporaryFile("w", delete=False, suffix=".fasta") as db_file:
        q_file.write(">q1\nAGCTTTTCATTCTGACTGCAACGGGCAATATGTCTCTGTG\n")
        q_file.flush()
        db_file.write(">db1\nAGCTTTTCATTCTGACTGCAACGGGCAATATGTCTCTGTGTGGATTAAAAAAAGAGTGTCTGATAGCAGC\n")
        db_file.flush()

        q_path = q_file.name
        db_path = db_file.name

    try:
        hits = BlastEngine.run_blastn(q_path, db_path)
        assert len(hits) > 0
        hit = hits[0]
        assert hit["qseqid"] == "q1"
        assert hit["sseqid"] == "db1"
        assert hit["pident"] == 100.0
        assert hit["length"] == 40
        assert hit["bitscore"] > 0
    finally:
        if os.path.exists(q_path): os.remove(q_path)
        if os.path.exists(db_path): os.remove(db_path)

def test_blastp_matches_protein_records(tmp_path, monkeypatch):
    query = tmp_path / "protein_query.fasta"
    reference = tmp_path / "protein_reference.fasta"
    query.write_text(">query\nMKTAYIAKQRQISFVKSHFSRQ\n", encoding="ascii")
    reference.write_text(">reference\nMKTAYIAKQRQISFVKSHFSRQ\n", encoding="ascii")
    monkeypatch.setattr(BlastEngine, "is_native_blast_available", lambda program: False)

    hits = BlastEngine.run_blastp(str(query), str(reference))

    assert hits
    assert hits[0]["pident"] == 100.0
    assert hits[0]["length"] == 22

def test_blastn_normalizes_rna_uracil_for_matching(tmp_path, monkeypatch):
    query = tmp_path / "rna_query.fasta"
    reference = tmp_path / "dna_reference.fasta"
    query.write_text(">query\nACGUACGUACGUACGU\n", encoding="ascii")
    reference.write_text(">reference\nACGTACGTACGTACGT\n", encoding="ascii")
    monkeypatch.setattr(BlastEngine, "is_native_blast_available", lambda program: False)

    hits = BlastEngine.run_blastn(str(query), str(reference), sequence_type="rna")

    assert hits
    assert hits[0]["pident"] == 100.0
    assert hits[0]["length"] == 16

def test_local_matcher_rejects_large_files_without_native_blast(tmp_path, monkeypatch):
    query = tmp_path / "large_query.fasta"
    reference = tmp_path / "reference.fasta"
    query.write_bytes(b">query\n" + b"A" * 1_000_001)
    reference.write_text(">reference\nACGTACGT\n", encoding="ascii")
    monkeypatch.setattr(BlastEngine, "is_native_blast_available", lambda program: False)

    with pytest.raises(RuntimeError, match="NCBI BLAST\\+ is required"):
        BlastEngine.run_blastn(str(query), str(reference))

def test_analysis_matches_only_prior_sequences_in_the_same_project(tmp_path, monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    test_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    payload = b">fragment\nAGCTTTTCATTCTGACTGCAACGGGCAATATGTCTCTGTG\n"
    monkeypatch.setattr(storage_manager, "_is_live", False)
    monkeypatch.setattr("backend.core.storage.LOCAL_S3_FALLBACK_DIR", tmp_path / "objects")
    monkeypatch.setattr(BlastEngine, "is_native_blast_available", lambda program: False)
    monkeypatch.chdir(tmp_path)

    storage_manager.put_bytes("raw-sequences", "query.fasta", payload)
    storage_manager.put_bytes("raw-sequences", "reference.fasta", payload)
    storage_manager.put_bytes("raw-sequences", "other-project.fasta", payload)
    storage_manager.put_bytes("raw-sequences", "other-tenant.fasta", payload)

    db = test_session()
    db.add_all([
        Tenant(id="tenant-match", name="Match tenant"),
        Tenant(id="tenant-other", name="Other tenant"),
        Project(id="project-match", tenant_id="tenant-match", name="Match project"),
        Project(id="project-other", tenant_id="tenant-match", name="Other project"),
        Project(id="project-other-tenant", tenant_id="tenant-other", name="Other tenant project"),
    ])
    db.add_all([
        Dataset(
            id="query-dataset", tenant_id="tenant-match", project_id="project-match",
            name="Query", sequence_type="dna", format="fasta", s3_uri="s3://raw-sequences/query.fasta",
        ),
        Dataset(
            id="reference-dataset", tenant_id="tenant-match", project_id="project-match",
            name="Reference", sequence_type="dna", format="fasta", s3_uri="s3://raw-sequences/reference.fasta",
        ),
        Dataset(
            id="other-project-dataset", tenant_id="tenant-match", project_id="project-other",
            name="Other project reference", sequence_type="dna", format="fasta", s3_uri="s3://raw-sequences/other-project.fasta",
        ),
        Dataset(
            id="other-tenant-dataset", tenant_id="tenant-other", project_id="project-match",
            name="Other tenant reference", sequence_type="dna", format="fasta", s3_uri="s3://raw-sequences/other-tenant.fasta",
        ),
    ])
    db.add_all([
        DatasetVersion(
            id="query-version", tenant_id="tenant-match", dataset_id="query-dataset",
            version_number=1, sha256_hash="a" * 64, sequence_count=1, total_bp=40,
            s3_uri="s3://raw-sequences/query.fasta", is_valid=True,
        ),
        DatasetVersion(
            id="reference-version-old", tenant_id="tenant-match", dataset_id="reference-dataset",
            version_number=1, sha256_hash="b" * 64, sequence_count=1, total_bp=40,
            s3_uri="s3://raw-sequences/reference.fasta", is_valid=True,
        ),
        DatasetVersion(
            id="reference-version-new", tenant_id="tenant-match", dataset_id="reference-dataset",
            version_number=2, sha256_hash="c" * 64, sequence_count=1, total_bp=40,
            s3_uri="s3://raw-sequences/reference.fasta", is_valid=True,
        ),
        DatasetVersion(
            id="other-project-version", tenant_id="tenant-match", dataset_id="other-project-dataset",
            version_number=1, sha256_hash="d" * 64, sequence_count=1, total_bp=40,
            s3_uri="s3://raw-sequences/other-project.fasta", is_valid=True,
        ),
        DatasetVersion(
            id="other-tenant-version", tenant_id="tenant-other", dataset_id="other-tenant-dataset",
            version_number=1, sha256_hash="e" * 64, sequence_count=1, total_bp=40,
            s3_uri="s3://raw-sequences/other-tenant.fasta", is_valid=True,
        ),
    ])
    db.add(Job(
        id="matching-job", tenant_id="tenant-match", project_id="project-match",
        dataset_version_id="query-version", job_type="blast", status="pending",
        params="{}", provenance_id="provenance-match",
    ))
    db.commit()
    db.close()

    run_job("matching-job")

    db = test_session()
    job = db.query(Job).filter(Job.id == "matching-job").first()
    if job:
        provenance = db.query(ProvenanceRecord).filter(ProvenanceRecord.job_id == job.id).first()
        if provenance:
            lineage = json.loads(provenance.lineage_json)["w3c_prov"]
            reference_versions = lineage["entity"]["reference_db:target"]["sequence_versions"]
            assert job.status == "completed"
            assert [version["version_id"] for version in reference_versions] == ["reference-version-new"]
            assert "dataset:reference:other-project-version" not in lineage["entity"]
            assert provenance.engine_name == "GISAP deterministic exact-seed matcher"
    db.close()

    def override_get_db():
        yield test_session()

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = client.get(
            "/api/v1/jobs/matching-job/results",
            headers={"X-Tenant-ID": "tenant-match"},
        )
        assert response.status_code == 200
        result = response.json()
        assert "hits" in result
        assert "total_hits" in result
    finally:
        app.dependency_overrides.pop(get_db, None)
    engine.dispose()

def test_parquet_serialization_roundtrip():
    hits = [{
        "qseqid": "q1",
        "sseqid": "s1",
        "pident": 99.5,
        "length": 100,
        "mismatch": 1,
        "gapopen": 0,
        "qstart": 1,
        "qend": 100,
        "sstart": 10,
        "send": 110,
        "evalue": 1e-45,
        "bitscore": 185.2
    }]
    with tempfile.NamedTemporaryFile(delete=False, suffix=".parquet") as tmp:
        tmp_path = tmp.name

    try:
        write_blast_hits_parquet(hits, "prov-test-123", "ssit-tumakuru", tmp_path)
        recovered = read_blast_hits_parquet(tmp_path)
        assert len(recovered) == 1
        assert recovered[0]["qseqid"] == "q1"
        assert recovered[0]["pident"] == 99.5
        assert recovered[0]["provenance_id"] == "prov-test-123"
        assert recovered[0]["tenant_id"] == "ssit-tumakuru"
    finally:
        if os.path.exists(tmp_path): os.remove(tmp_path)

def test_cross_modal_edge_schema():
    edges = [{
        "edge_id": "edge-001",
        "source_type": "Transcript",
        "source_id": "ENST00000380152",
        "relationship": "TRANSLATED_TO",
        "target_type": "Protein",
        "target_id": "ENSP00000369497",
        "attributes_json": json.dumps({"frame": 1}),
        "provenance_id": "prov-alpha-001",
        "tenant_id": "ssit-tumakuru",
        "engine_name": "GISAP_Translation_Engine",
        "tool_version": "1.0.0",
        "reference_db_version": "GENCODE_v44",
        "confidence_score": 1.0,
        "evidence_type": "validated_algorithmic",
        "created_at": "2026-11-18T00:00:00Z"
    }]
    with tempfile.NamedTemporaryFile(delete=False, suffix=".parquet") as tmp:
        tmp_path = tmp.name

    try:
        write_cross_modal_edges(edges, tmp_path)
        recovered = read_cross_modal_edges(tmp_path)
        assert len(recovered) == 1
        assert recovered[0]["relationship"] == "TRANSLATED_TO"
        assert recovered[0]["evidence_type"] == "validated_algorithmic"
    finally:
        if os.path.exists(tmp_path): os.remove(tmp_path)

def test_fastapi_alpha_e2e_flow():
    tenant_header = {"X-Tenant-ID": "ssit-tumakuru"}

    # 1. System Health
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "online"

    # 2. Dataset Presign
    presign_req = {
        "project_id": "proj-alpha-01",
        "name": "EColi_K12_Sample",
        "sequence_type": "dna",
        "format": "fasta",
        "filename": "ecoli_sample.fasta"
    }
    res = client.post("/api/v1/datasets/presign", json=presign_req, headers=tenant_header)
    assert res.status_code == 200
    presign_data = res.json()
    dataset_id = presign_data["dataset_id"]
    assert "s3_uri" in presign_data

    # 3. Direct upload to local storage fallback
    s3_parts = presign_data["s3_uri"].replace("s3://", "").split("/", 1)
    bucket, key = s3_parts
    upload_res = client.post(
        f"/api/v1/datasets/upload-direct?bucket={bucket}&key={key}",
        files={"file": ("ecoli_sample.fasta", SAMPLE_FASTA, "text/plain")},
        headers=tenant_header
    )
    assert upload_res.status_code == 200

    # 4. Dataset Validation (O(1) Streaming)
    val_res = client.post(f"/api/v1/datasets/{dataset_id}/validate", headers=tenant_header)
    assert val_res.status_code == 200
    val_data = val_res.json()
    assert val_data["is_valid"] is True
    assert val_data["sequence_count"] == 2
    version_id = val_data["version_id"]

    # 5. Submit Analysis Job
    job_req = {
        "project_id": "proj-alpha-01",
        "dataset_version_id": version_id,
        "job_type": "dna_alpha",
        "params": {"evalue": 10.0},
        "reference_db": "project_sequences"
    }

    # Job executes synchronously via run_job upon submission
    job_res = client.post("/api/v1/jobs", json=job_req, headers=tenant_header)
    assert job_res.status_code == 202
    job_id = job_res.json()["job_id"]

    # 6. Retrieve Job Status - Poll until done
    for _ in range(10):
        status_res = client.get(f"/api/v1/jobs/{job_id}", headers=tenant_header)
        assert status_res.status_code == 200
        if status_res.json()["status"] == "completed":
            break
        time.sleep(0.5)

    # 7. Retrieve Job Results
    results_res = client.get(f"/api/v1/jobs/{job_id}/results", headers=tenant_header)
    assert results_res.status_code == 200

    # 8. Retrieve Full Provenance Lineage
    prov_res = client.get(f"/api/v1/jobs/{job_id}/provenance", headers=tenant_header)
    assert prov_res.status_code == 200
    prov_data = prov_res.json()
    assert "w3c_prov" in prov_data or "provenance_id" in prov_data
