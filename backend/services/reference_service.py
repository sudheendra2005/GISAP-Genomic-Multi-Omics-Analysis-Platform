import re
from typing import BinaryIO, Iterator, TextIO


CHUNK_SIZE = 65536


def _iter_line_chunks(stream: BinaryIO) -> Iterator[tuple[bytes, bool]]:
    buffer = bytearray()
    while True:
        chunk = stream.read(CHUNK_SIZE)
        if not chunk:
            break
        buffer.extend(chunk)
        while True:
            newline = buffer.find(b"\n")
            if 0 <= newline < CHUNK_SIZE:
                yield bytes(buffer[:newline]), True
                del buffer[:newline + 1]
            elif len(buffer) >= CHUNK_SIZE:
                yield bytes(buffer[:CHUNK_SIZE]), False
                del buffer[:CHUNK_SIZE]
            else:
                break
    if buffer:
        yield bytes(buffer), True


def append_sequences_as_fasta(
    stream: BinaryIO,
    output: TextIO,
    dataset_id: str,
    format_type: str,
) -> int:
    """Append validated FASTA or FASTQ records using bounded read chunks."""
    record_count = 0
    line_mode = None
    sequence_prefix = re.sub(r"[^A-Za-z0-9_.-]+", "_", dataset_id).strip("_")[:128] or "dataset"

    if format_type.lower() == "fasta":
        for fragment, complete in _iter_line_chunks(stream):
            if line_mode is None:
                if complete and not fragment:
                    continue
                if fragment.startswith(b">"):
                    record_count += 1
                    output.write(f">{sequence_prefix}_sequence_{record_count}\n")
                    line_mode = "header"
                else:
                    if record_count == 0:
                        raise ValueError("Invalid FASTA record in a previously validated dataset")
                    line_mode = "sequence"

            if line_mode == "sequence":
                sequence_chunk = fragment.rstrip(b"\r") if complete else fragment
                if sequence_chunk:
                    output.write(sequence_chunk.decode("ascii"))
                if complete:
                    output.write("\n")
            if complete:
                line_mode = None
        return record_count

    if format_type.lower() == "fastq":
        state = "header"
        for fragment, complete in _iter_line_chunks(stream):
            if line_mode is None:
                if complete and not fragment:
                    continue
                if state == "header":
                    if not fragment.startswith(b"@"):
                        raise ValueError("Invalid FASTQ header in a previously validated dataset")
                    record_count += 1
                    output.write(f">{sequence_prefix}_sequence_{record_count}\n")
                    line_mode = "header"
                elif state == "separator":
                    if not fragment.startswith(b"+"):
                        raise ValueError("Invalid FASTQ separator in a previously validated dataset")
                    line_mode = "separator"
                else:
                    line_mode = "sequence" if state == "sequence" else "quality"

            if line_mode == "sequence":
                sequence_chunk = fragment.rstrip(b"\r") if complete else fragment
                if sequence_chunk:
                    output.write(sequence_chunk.decode("ascii"))
                if complete:
                    output.write("\n")

            if complete:
                if line_mode == "header":
                    state = "sequence"
                elif line_mode == "sequence":
                    state = "separator"
                elif line_mode == "separator":
                    state = "quality"
                else:
                    state = "header"
                line_mode = None
        if state != "header":
            raise ValueError("Incomplete FASTQ record in a previously validated dataset")
        return record_count

    raise ValueError(f"Unsupported sequence format: {format_type}")
