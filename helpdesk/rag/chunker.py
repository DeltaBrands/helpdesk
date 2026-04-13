"""Recursive character text splitter (no external deps)."""
from __future__ import annotations


SEPARATORS: tuple[str, ...] = ("\n\n", "\n", ". ", " ")


def _split_recursive(text: str, chunk_size: int, seps: tuple[str, ...]) -> list[str]:
    if len(text) <= chunk_size:
        return [text] if text else []
    if not seps:
        # hard cut
        return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

    sep = seps[0]
    if sep and sep in text:
        parts = text.split(sep)
        out: list[str] = []
        buf = ""
        for i, part in enumerate(parts):
            piece = part + (sep if i < len(parts) - 1 else "")
            if len(buf) + len(piece) <= chunk_size:
                buf += piece
            else:
                if buf:
                    out.append(buf)
                if len(piece) > chunk_size:
                    out.extend(_split_recursive(piece, chunk_size, seps[1:]))
                    buf = ""
                else:
                    buf = piece
        if buf:
            out.append(buf)
        return out
    return _split_recursive(text, chunk_size, seps[1:])


def chunk_text(
    text: str, chunk_size: int = 800, overlap: int = 100
) -> list[dict]:
    """Split text into overlapping chunks.

    Returns list of dicts: {index, content, char_start, char_end}.
    """
    if not text or not text.strip():
        return []
    chunk_size = max(50, int(chunk_size))
    overlap = max(0, min(int(overlap), chunk_size - 1))

    raw = _split_recursive(text, chunk_size, SEPARATORS)
    # stitch overlap by prepending tail of previous chunk
    chunks: list[dict] = []
    cursor = 0
    prev_tail = ""
    for i, piece in enumerate(raw):
        content = (prev_tail + piece).strip()
        if not content:
            continue
        char_start = max(0, cursor - len(prev_tail))
        char_end = cursor + len(piece)
        chunks.append(
            {
                "index": len(chunks),
                "content": content,
                "char_start": char_start,
                "char_end": char_end,
            }
        )
        cursor += len(piece)
        prev_tail = piece[-overlap:] if overlap and len(piece) > overlap else ""
    return chunks
