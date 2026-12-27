"""Chunking and vector retrieval (pure logic).

Default embedding = TF-IDF vectors (scikit-learn): deterministic, offline, no model download. VectorIndex is the vector-store
interface; VECTOR_BACKEND=faiss searches a FAISS inner-product index when `faiss` is installed (otherwise exact sparse cosine
search). Dense neural embeddings can be added behind the same interface.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

CHUNK_CHARS = 900
OVERLAP_CHARS = 150


def chunk_pages(pages: Sequence[Tuple[Optional[int], str]], size: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> List[Dict]:
    """pages = [(page_number | None, text)] -> [{"page", "text"}] with paragraph-aware windows and overlap."""
    chunks: List[Dict] = []
    for page, text in pages:
        paras = [p.strip() for p in re.split(r"\n\s*\n|\r\n\s*\r\n", text or "") if p.strip()]
        if len(paras) <= 1:
            paras = [l.strip() for l in (text or "").splitlines() if l.strip()]
        buf = ""
        for para in paras:
            while len(para) > size:                     # hard-split very long paragraphs
                cut = para.rfind(" ", 0, size) or size
                chunks.append({"page": page, "text": (buf + " " + para[:cut]).strip()})
                buf, para = para[max(0, cut - overlap):cut][-overlap:], para[cut:].strip()
            if len(buf) + len(para) + 1 > size and buf.strip():
                chunks.append({"page": page, "text": buf.strip()})
                buf = buf[-overlap:]
            buf = (buf + " " + para).strip()
        if buf.strip():
            chunks.append({"page": page, "text": buf.strip()})
    seen, out = set(), []
    for c in chunks:                                    # drop exact duplicates / empties
        if len(c["text"]) > 20 and c["text"] not in seen:
            seen.add(c["text"])
            out.append(c)
    return out


class VectorIndex:
    def __init__(self, backend: str = "numpy"):
        self.backend = backend
        self.vectorizer: Optional[TfidfVectorizer] = None
        self.matrix = None
        self.items: List[Dict] = []
        self._faiss = None

    def fit(self, items: List[Dict]) -> "VectorIndex":
        """items: dicts with a 'text' key plus any metadata (document_id, title, page, source_type...)."""
        self.items = list(items)
        if not self.items:
            self.vectorizer, self.matrix = None, None
            return self
        faiss_ok = False
        if self.backend == "faiss":
            try:
                import faiss  # type: ignore  # noqa: F401
                faiss_ok = True
            except Exception:
                faiss_ok = False
        self.vectorizer = TfidfVectorizer(sublinear_tf=True, ngram_range=(1, 2), stop_words="english",
                                          max_features=4096 if faiss_ok else 30000)
        self.matrix = self.vectorizer.fit_transform([i["text"] for i in self.items])   # L2-normalised rows
        if faiss_ok:
            import faiss  # type: ignore
            dense = np.ascontiguousarray(self.matrix.toarray().astype("float32"))
            self._faiss = faiss.IndexFlatIP(dense.shape[1])
            self._faiss.add(dense)
        return self

    def search(self, query: str, k: int = 4, min_score: float = 0.08, allow=None) -> List[Dict]:
        if not self.items or self.vectorizer is None or not query.strip():
            return []
        q = self.vectorizer.transform([query])
        if self._faiss is not None:
            scores, idx = self._faiss.search(np.ascontiguousarray(q.toarray().astype("float32")), min(len(self.items), k * 5))
            pairs = [(int(i), float(s)) for i, s in zip(idx[0], scores[0]) if i >= 0]
        else:
            sims = (self.matrix @ q.T).toarray().ravel()
            pairs = [(int(i), float(sims[i])) for i in np.argsort(-sims)[: k * 5]]
        out = []
        for i, s in pairs:
            if s < min_score or (allow is not None and not allow(self.items[i])):
                continue
            out.append({**self.items[i], "score": round(s, 4)})
            if len(out) >= k:
                break
        return out
