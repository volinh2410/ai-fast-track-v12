"""Cat van ban thanh chunk ~500-800 token, co overlap.

Uoc luong token don gian: ~4 ky tu = 1 token (khong can tiktoken).
Doc trong kit rat ngan -> thuong 1 chunk / file.
"""

from __future__ import annotations

CHARS_PER_TOKEN = 4


def estimate_tokens(text: str) -> int:
    """Uoc so token tu do dai chuoi."""
    return max(1, (len(text) + CHARS_PER_TOKEN - 1) // CHARS_PER_TOKEN)


def chunk_text(
    text: str,
    target_tokens: int = 650,
    overlap_tokens: int = 80,
) -> list[dict]:
    """Tra ve list chunk: content + vi tri ky tu + token_estimate.

    Neu doc ngan hon cua so -> 1 chunk toan bo.
    Neu dai: cat theo cua so, uu tien ngat o doan/dong/khoang trang;
    chunk sau lui lai overlap de khong cat doi cau quan trong.
    """
    text = text.replace("\r\n", "\n")
    if not text.strip():
        return []

    target_chars = max(target_tokens, 1) * CHARS_PER_TOKEN
    overlap_chars = max(overlap_tokens, 0) * CHARS_PER_TOKEN

    n = len(text)
    # Doc ngan: giu nguyen 1 chunk.
    if n <= target_chars:
        return [
            {
                "chunk_index": 0,
                "content": text,
                "char_start": 0,
                "char_end": n,
                "token_estimate": estimate_tokens(text),
            }
        ]

    chunks: list[dict] = []
    start = 0
    idx = 0
    while start < n:
        end = min(start + target_chars, n)
        # Tim diem ngat dep gan cuoi cua so (doan -> dong -> space).
        if end < n:
            window = text[start:end]
            br = max(window.rfind("\n\n"), window.rfind("\n"), window.rfind(" "))
            if br >= target_chars // 2:
                end = start + br + 1
        piece = text[start:end]
        if piece.strip():
            chunks.append(
                {
                    "chunk_index": idx,
                    "content": piece,
                    "char_start": start,
                    "char_end": end,
                    "token_estimate": estimate_tokens(piece),
                }
            )
            idx += 1
        if end >= n:
            break
        # Lui overlap de chunk ke tiep trung lap phan cuoi chunk truoc.
        start = max(end - overlap_chars, start + 1)
    return chunks
