from __future__ import annotations

import hashlib

from langchain_text_splitters import RecursiveCharacterTextSplitter

from atlas.domain import Chunk, DocumentInput, ParsedPage
from atlas.security import scan_text


def document_fingerprint(document: DocumentInput, raw_bytes: bytes) -> str:
    payload = b"|".join(
        [
            raw_bytes,
            document.title.encode(),
            document.version.encode(),
            document.department.encode(),
        ]
    )
    return hashlib.sha256(payload).hexdigest()[:24]


def build_chunks(
    document: DocumentInput,
    pages: list[ParsedPage],
    *,
    chunk_size: int = 900,
    chunk_overlap: int = 140,
    redact_sensitive: bool = True,
) -> tuple[str, list[Chunk], dict[str, int]]:
    raw_bytes = document.path.read_bytes()
    document_id = document_fingerprint(document, raw_bytes)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n## ", "\n### ", "\n\n", "\n", ". ", " "],
    )
    chunks: list[Chunk] = []
    findings = {"email": 0, "us_ssn": 0, "credit_card": 0, "prompt_injection": 0}

    for page in pages:
        scan = scan_text(page.text, redact=redact_sensitive)
        for label, count in scan.findings.items():
            findings[label] += count
        findings["prompt_injection"] += int(scan.prompt_injection_flag)
        for index, text in enumerate(splitter.split_text(scan.text)):
            chunk_id = f"{document_id}-p{page.page_number}-c{index}"
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    document_id=document_id,
                    text=text,
                    title=document.title,
                    page_number=page.page_number,
                    department=document.department,
                    classification=document.classification,
                    version=document.version,
                    effective_date=document.effective_date,
                    source_path=str(document.path),
                    prompt_injection_flag=scan.prompt_injection_flag,
                )
            )
    return document_id, chunks, findings
