import re
from typing import Dict, List


def split_text_fixed(text: str, chunk_size: int, overlap: int) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []
    if chunk_size <= overlap:
        overlap = max(0, chunk_size // 5)
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = end - overlap
    return chunks


def split_text_paragraph(text: str, chunk_size: int, overlap: int) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", text) if p.strip()]
    if not paragraphs:
        paragraphs = [p.strip() for p in text.splitlines() if p.strip()]
    chunks: List[str] = []
    current = ""
    for para in paragraphs:
        if len(para) > chunk_size:
            if current:
                chunks.append(current.strip())
                current = ""
            chunks.extend(split_text_fixed(para, chunk_size, overlap))
            continue
        candidate = (current + "\n\n" + para).strip() if current else para
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current.strip())
            current = para
    if current:
        chunks.append(current.strip())
    return chunks


def split_text_recursive(text: str, chunk_size: int, overlap: int) -> List[str]:
    text = (text or "").strip()
    if not text:
        return []
    # 先按章节/条款/段落等自然边界切，再合并到目标长度。
    separators = [r"\n(?=第[一二三四五六七八九十百千万0-9]+[章节条])", r"\n\s*\n+", r"(?<=[。！？；])"]
    parts = [text]
    for sep in separators:
        new_parts: List[str] = []
        for part in parts:
            if len(part) <= chunk_size:
                new_parts.append(part)
            else:
                new_parts.extend([x.strip() for x in re.split(sep, part) if x.strip()])
        parts = new_parts

    chunks: List[str] = []
    current = ""
    for part in parts:
        if len(part) > chunk_size:
            if current:
                chunks.append(current.strip())
                current = ""
            chunks.extend(split_text_fixed(part, chunk_size, overlap))
            continue
        candidate = (current + "\n" + part).strip() if current else part
        if len(candidate) <= chunk_size:
            current = candidate
        else:
            if current:
                chunks.append(current.strip())
            current = part
    if current:
        chunks.append(current.strip())
    return chunks


def split_text(text: str, chunk_size: int, overlap: int, strategy: str = "recursive") -> List[str]:
    strategy = (strategy or "recursive").lower()
    if strategy == "fixed":
        return split_text_fixed(text, chunk_size, overlap)
    if strategy == "paragraph":
        return split_text_paragraph(text, chunk_size, overlap)
    if strategy == "recursive":
        return split_text_recursive(text, chunk_size, overlap)
    return split_text_recursive(text, chunk_size, overlap)


def chunk_pages(
    file_id: str,
    file_name: str,
    pages: List[Dict],
    chunk_size: int,
    overlap: int,
    strategy: str = "recursive",
) -> List[Dict]:
    chunks: List[Dict] = []
    seq = 0
    for page in pages:
        page_no = int(page.get("page", 0) or 0)
        page_text = page.get("text", "")
        if strategy == "page":
            text_chunks = split_text_fixed(page_text, chunk_size, overlap) if len(page_text) > chunk_size else [page_text.strip()]
            text_chunks = [t for t in text_chunks if t]
        else:
            text_chunks = split_text(page_text, chunk_size, overlap, strategy)
        for text in text_chunks:
            seq += 1
            chunk_id = f"{file_id}_{seq:06d}"
            chunks.append({
                "chunk_id": chunk_id,
                "file_id": file_id,
                "file_name": file_name,
                "page": page_no,
                "chunk_index": seq,
                "strategy": strategy,
                "chunk_size": chunk_size,
                "chunk_overlap": overlap,
                "text": text,
            })
    return chunks
