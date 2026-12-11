"""Chuyen text -> vector embedding.

Uu tien OpenAI neu OPENAI_EMBEDDING_MODEL goi duoc;
khong thi dung fastembed local (MiniLM, 384 chieu, khong mat phi API).
"""

from __future__ import annotations

from functools import lru_cache

from config import (
    EMBEDDING_DIM,
    LOCAL_EMBEDDING_MODEL,
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    OPENAI_EMBEDDING_MODEL,
)


class Embedder:
    def __init__(self, model_name: str, backend: str):
        self.model_name = model_name
        self.backend = backend  # "openai" | "local"
        self.dim = EMBEDDING_DIM
        self._local = None
        self._openai = None

    def embed(self, texts: list[str]) -> list[list[float]]:
        """Embed nhieu chuoi -> list vector."""
        if not texts:
            return []
        if self.backend == "openai":
            return self._embed_openai(texts)
        return self._embed_local(texts)

    def embed_one(self, text: str) -> list[float]:
        """Embed 1 chuoi (dung cho cau hoi search)."""
        return self.embed([text])[0]

    def _embed_openai(self, texts: list[str]) -> list[list[float]]:
        from openai import OpenAI

        if self._openai is None:
            self._openai = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL)
        out: list[list[float]] = []
        batch = 64
        for i in range(0, len(texts), batch):
            part = texts[i : i + batch]
            resp = self._openai.embeddings.create(model=self.model_name, input=part)
            ordered = sorted(resp.data, key=lambda d: d.index)
            out.extend([list(d.embedding) for d in ordered])
        # Dim phai khop cot vector(384) trong schema.sql
        if out and len(out[0]) != self.dim:
            raise ValueError(
                f"Embedding dim {len(out[0])} != schema dim {self.dim}. "
                "Adjust EMBEDDING_DIM / schema.sql vector size."
            )
        return out

    def _embed_local(self, texts: list[str]) -> list[list[float]]:
        # Lan dau co the tai model ONNX ve may (can mang 1 lan).
        if self._local is None:
            from fastembed import TextEmbedding

            self._local = TextEmbedding(model_name=self.model_name)
        out = [list(map(float, vec)) for vec in self._local.embed(texts)]
        if out and len(out[0]) != self.dim:
            raise ValueError(
                f"Local embedding dim {len(out[0])} != schema dim {self.dim}."
            )
        return out


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    """Lay 1 Embedder dung chung (cache trong process)."""
    if OPENAI_EMBEDDING_MODEL and OPENAI_API_KEY and not OPENAI_API_KEY.startswith("replace_"):
        try:
            e = Embedder(OPENAI_EMBEDDING_MODEL, "openai")
            e.embed_one("ping")  # thu quyen model
            return e
        except Exception:
            pass  # khong co quyen / loi -> local
    model = LOCAL_EMBEDDING_MODEL
    if model.startswith("sentence-transformers/"):
        model = "sentence-transformers/all-MiniLM-L6-v2"
    return Embedder(model, "local")
