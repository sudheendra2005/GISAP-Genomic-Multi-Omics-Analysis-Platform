from typing import Any, Dict, List, Optional


PUBLIC_REFERENCE_RESOURCES = [
    {"label": "NCBI BLAST", "url": "https://blast.ncbi.nlm.nih.gov/Blast.cgi"},
    {"label": "UniProt", "url": "https://www.uniprot.org/"},
    {"label": "NCBI Datasets", "url": "https://www.ncbi.nlm.nih.gov/datasets/"},
]

GLOBAL_SEARCH_TERMS = (
    "worldwide",
    "around the world",
    "global",
    "all sequences",
    "public database",
    "ncbi",
    "uniprot",
    "refseq",
)

FUNCTION_QUESTION_TERMS = (
    "function",
    "biological meaning",
    "what does",
    "what is it doing",
    "role",
    "meaningful",
)


def answer_sequence_question(
    question: str,
    dataset: Dict[str, Any],
    analysis: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Answer only from GISAP validation and recorded project-alignment evidence."""
    normalized_question = question.casefold()
    sequence_type = dataset["sequence_type"]
    unit = "aa" if sequence_type == "protein" else "nt"
    validation_state = "passed validation" if dataset["is_valid"] else "did not pass validation"

    answer_parts = [
        f'"{dataset["name"]}" is a {sequence_type.upper()} {dataset["format"].upper()} dataset that {validation_state}.',
        (
            f"It contains {dataset['sequence_count']:,} records and "
            f"{dataset['total_length']:,} {unit}; SHA-256 starts {dataset['sha256_hash'][:12]}."
        ),
    ]
    evidence = [
        f"Dataset version {dataset['version_number']} ({dataset['version_id']})",
        f"Validation: {dataset['sequence_count']} records, {dataset['total_length']} {unit}",
    ]
    evidence_type = "dataset_metadata"
    resources: List[Dict[str, str]] = []

    asks_for_global_search = any(term in normalized_question for term in GLOBAL_SEARCH_TERMS)
    if asks_for_global_search:
        answer_parts.append(
            "I cannot search every sequence worldwide. This assistant does not send your sequence to public services; "
            "GISAP's current search scope is compatible, previously validated sequences in this project. "
            "To expand coverage, add a versioned curated reference set to the project and run the matching workflow."
        )
        resources = PUBLIC_REFERENCE_RESOURCES

    if not analysis:
        answer_parts.append(
            "No analysis job is attached yet. Run sequence similarity analysis to compare this upload with the project's prior references."
        )
    elif analysis["status"] != "completed":
        answer_parts.append(
            f"The attached analysis job is {analysis['status']}; no completed alignment evidence is available yet."
        )
        evidence.append(f"Analysis job status: {analysis['status']}")
    elif not analysis.get("summary_available"):
        answer_parts.append(
            "The job completed, but it predates the saved assistant summary. Its detailed alignment evidence is not available here."
        )
    else:
        evidence_type = "validated_algorithmic"
        evidence.append(
            f"Analysis job {analysis['job_id']} used {analysis.get('engine_name') or 'the recorded project matcher'}."
        )
        evidence.append(
            f"Reported {analysis['total_hits']} alignment hits across {analysis['reference_dataset_count']} reference datasets."
        )
        if analysis.get("provenance_id"):
            evidence.append(f"Provenance ID: {analysis['provenance_id']}")

        top_hit = analysis.get("top_hit")
        if not top_hit:
            if analysis["reference_dataset_count"] == 0:
                answer_parts.append(
                    "No compatible project reference datasets were available, so no sequence comparison was performed."
                )
            else:
                answer_parts.append(
                    "The completed search reported no alignment hits against the compatible project references. "
                    "That does not establish that the sequence lacks biological function."
                )
        else:
            answer_parts.append(
                f"The strongest recorded alignment is to {top_hit['sseqid']}: "
                f"{top_hit['pident']:.1f}% identity over {top_hit['length']} aligned {unit}, "
                f"query span {top_hit['qstart']}..{top_hit['qend']}, "
                f"E-value {top_hit['evalue']:.2e}."
            )
            if "GISAP deterministic exact-seed matcher" in (analysis.get("engine_name") or ""):
                answer_parts.append("This local fallback estimates E-values; they are not NCBI BLAST statistics.")
            if any(term in normalized_question for term in FUNCTION_QUESTION_TERMS):
                answer_parts.append(
                    "Similarity is evidence for follow-up, not a confirmed functional annotation. "
                    "No biological function is assigned by this assistant."
                )
            evidence.append(
                f"Best hit {top_hit['sseqid']}: {top_hit['pident']:.1f}% identity, "
                f"{top_hit['length']} aligned {unit}, E-value {top_hit['evalue']:.2e}"
            )

    return {
        "answer": " ".join(answer_parts),
        "evidence_type": evidence_type,
        "evidence": evidence,
        "resources": resources,
        "data_scope": "tenant-scoped project data; no external sequence lookup performed",
    }
