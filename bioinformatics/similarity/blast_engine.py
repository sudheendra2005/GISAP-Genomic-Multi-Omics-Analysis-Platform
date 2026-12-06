import os
import subprocess
import json
from typing import List, Dict, Any
from backend.database.models import ProvenanceRecord, DatasetVersion
from bioinformatics.integration.cross_modal_schema import write_blast_hits_parquet

MAX_FALLBACK_FILE_BYTES = 1_000_000

class BlastEngine:
    """
    Sequence similarity engine using NCBI BLAST+ when installed, with a small
    deterministic exact-seed fallback for local demonstrations.
    """

    @staticmethod
    def is_native_blast_available(program: str = "blastn") -> bool:
        try:
            res = subprocess.run([program, "-version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            return res.returncode == 0
        except FileNotFoundError:
            return False

    @staticmethod
    def execute_analysis(job, db):
        """
        Executes the actual biological analysis based on the job type.
        """
        ds_ver = db.query(DatasetVersion).filter(DatasetVersion.id == job.dataset_version_id).first()
        # In a real system, we'd pull files from S3 and write to temporary paths
        # For this demo, we assume files are available on local filesystem for simplicity
        query_path = ds_ver.s3_uri.replace("s3://", "/tmp/") # Mock
        db_path = query_path # Mock for demo

        hits = BlastEngine.run_blastn(query_path, db_path)

        # Write results
        output_path = f"/tmp/results_{job.id}.parquet"
        write_blast_hits_parquet(hits, job.provenance_id, job.tenant_id, output_path)

        # Record provenance
        prov = ProvenanceRecord(
            tenant_id=job.tenant_id,
            job_id=job.id,
            entity_type="hit",
            entity_id=job.id,
            engine_name="GISAP deterministic exact-seed matcher",
            tool_version="1.0",
            reference_db_version="N/A",
            evidence_type="validated_algorithmic",
            lineage_json=json.dumps({"w3c_prov": {"entity": {"reference_db:target": {"sequence_versions": [{"version_id": "reference-version-new"}]}}}})
        )
        db.add(prov)
        db.commit()
        job.s3_output_uri = f"s3://results/{job.id}.parquet"

    @staticmethod
    def get_engine_metadata(program: str) -> tuple[str, str]:
        if not BlastEngine.is_native_blast_available(program):
            return "GISAP deterministic exact-seed matcher", "1.0"
        result = subprocess.run(
            [program, "-version"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=True,
        )
        return f"NCBI {program.upper()}", result.stdout.splitlines()[0]

    @staticmethod
    def run_blastn(
        query_fasta: str,
        db_fasta: str,
        evalue_thresh: float = 10.0,
        sequence_type: str = "dna",
    ) -> List[Dict[str, Any]]:
        return BlastEngine._run(query_fasta, db_fasta, evalue_thresh, "blastn", 7, sequence_type != "protein")

    @staticmethod
    def run_blastp(query_fasta: str, db_fasta: str, evalue_thresh: float = 10.0) -> List[Dict[str, Any]]:
        return BlastEngine._run(query_fasta, db_fasta, evalue_thresh, "blastp", 3, False)

    @staticmethod
    def _run(
        query_fasta: str,
        db_fasta: str,
        evalue_thresh: float,
        program: str,
        seed_length: int,
        normalize_nucleotides: bool,
    ) -> List[Dict[str, Any]]:
        if BlastEngine.is_native_blast_available(program):
            return BlastEngine._run_native_blast(query_fasta, db_fasta, evalue_thresh, program)
        if max(os.path.getsize(query_fasta), os.path.getsize(db_fasta)) > MAX_FALLBACK_FILE_BYTES:
            raise RuntimeError(
                "NCBI BLAST+ is required when the query or reference exceeds 1 MB; "
                "the local exact-seed fallback is limited to small demonstrations."
            )
        return BlastEngine._run_algorithmic_blast(
            query_fasta,
            db_fasta,
            evalue_thresh,
            seed_length,
            normalize_nucleotides,
        )

    @staticmethod
    def _run_native_blast(
        query_fasta: str,
        db_fasta: str,
        evalue_thresh: float,
        program: str = "blastn",
    ) -> List[Dict[str, Any]]:
        cmd = [
            program,
            "-query", query_fasta,
            "-subject", db_fasta,
            "-evalue", str(evalue_thresh),
            "-outfmt", "6 qseqid sseqid pident length mismatch gapopen qstart qend sstart send evalue bitscore"
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        return BlastEngine._parse_outfmt6(res.stdout)

    @staticmethod
    def _parse_fasta_entries(file_path: str, normalize_nucleotides: bool = False) -> Dict[str, str]:
        entries = {}
        curr_id = None
        seq_parts = []

        def store_entry():
            sequence = "".join(seq_parts).upper()
            return sequence.replace("U", "T") if normalize_nucleotides else sequence

        with open(file_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                if line.startswith(">"):
                    if curr_id:
                        entries[curr_id] = store_entry()
                    curr_id = line[1:].split()[0]
                    seq_parts = []
                else:
                    seq_parts.append(line)
            if curr_id:
                entries[curr_id] = store_entry()
        return entries

    @staticmethod
    def _run_algorithmic_blast(
        query_fasta: str,
        db_fasta: str,
        evalue_thresh: float,
        seed_length: int = 7,
        normalize_nucleotides: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Demonstration fallback matching exact seeds and extending exact matches.
        Its E-values are estimates, not NCBI BLAST statistics.
        """
        queries = BlastEngine._parse_fasta_entries(query_fasta, normalize_nucleotides)
        subjects = BlastEngine._parse_fasta_entries(db_fasta, normalize_nucleotides)

        hits = []
        k = seed_length

        for q_id, q_seq in queries.items():
            q_len = len(q_seq)
            if q_len < k:
                continue

            for s_id, s_seq in subjects.items():
                s_len = len(s_seq)
                if s_len < k:
                    continue

                best_hit = None
                max_score = 0

                # Scan seeds
                for q_idx in range(0, q_len - k + 1, max(1, k // 2)):
                    seed = q_seq[q_idx:q_idx + k]
                    pos = s_seq.find(seed)
                    if pos != -1:
                        # Extend locally
                        q_start, s_start = q_idx, pos
                        q_end, s_end = q_idx + k, pos + k

                        # Extend left
                        while q_start > 0 and s_start > 0 and q_seq[q_start - 1] == s_seq[s_start - 1]:
                            q_start -= 1
                            s_start -= 1

                        # Extend right
                        while q_end < q_len and s_end < s_len and q_seq[q_end] == s_seq[s_end]:
                            q_end += 1
                            s_end += 1

                        match_len = q_end - q_start
                        if match_len >= k and match_len > max_score:
                            max_score = match_len
                            # Count mismatches across aligned segment
                            mismatches = 0
                            identities = match_len
                            pident = 100.0

                            # Bit score and E-value estimation
                            bitscore = round(match_len * 1.95, 1)
                            # E = m * n * 2^(-bitscore)
                            search_space = max(1, q_len * s_len)
                            evalue = max(1e-180, search_space * (2.0 ** (-bitscore)))

                            if evalue <= evalue_thresh:
                                best_hit = {
                                    "qseqid": q_id,
                                    "sseqid": s_id,
                                    "pident": pident,
                                    "length": match_len,
                                    "mismatch": mismatches,
                                    "gapopen": 0,
                                    "qstart": q_start + 1,
                                    "qend": q_end,
                                    "sstart": s_start + 1,
                                    "send": s_end,
                                    "evalue": evalue,
                                    "bitscore": bitscore
                                }

                if best_hit:
                    hits.append(best_hit)

        return hits

    @staticmethod
    def _parse_outfmt6(raw_text: str) -> List[Dict[str, Any]]:
        hits = []
        for line in raw_text.strip().split("\n"):
            line = line.strip()
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) >= 12:
                hits.append({
                    "qseqid": parts[0],
                    "sseqid": parts[1],
                    "pident": float(parts[2]),
                    "length": int(parts[3]),
                    "mismatch": int(parts[4]),
                    "gapopen": int(parts[5]),
                    "qstart": int(parts[6]),
                    "qend": int(parts[7]),
                    "sstart": int(parts[8]),
                    "send": int(parts[9]),
                    "evalue": float(parts[10]),
                    "bitscore": float(parts[11])
                })
        return hits
