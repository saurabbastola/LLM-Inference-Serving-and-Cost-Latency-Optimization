"""Embedding-similarity cache: serve a stored answer when a new prompt is close enough to an old one."""

import threading
from typing import Any, Callable, List, Optional, Tuple

import numpy as np

DEFAULT_EMBED_MODEL = "BAAI/bge-base-en-v1.5"


def load_embedder(name: str = DEFAULT_EMBED_MODEL) -> Callable[[List[str]], np.ndarray]:
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(name, device="cpu")
    return lambda texts: model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)


class SemanticCache:
    # shortcut: brute-force cosine over all entries, O(n) per lookup; swap for FAISS past ~100k entries.
    def __init__(self, embed: Callable[[List[str]], np.ndarray], threshold: float = 0.9):
        self.embed = embed
        self.threshold = threshold
        self._vecs: List[np.ndarray] = []
        self._values: List[Any] = []
        self._lock = threading.Lock()

    def lookup(self, prompt: str) -> Tuple[Optional[Any], float, np.ndarray]:
        """Return (value or None, best similarity, prompt embedding)."""
        vec = self.embed([prompt])[0]
        with self._lock:
            if not self._vecs:
                return None, 0.0, vec
            sims = np.stack(self._vecs) @ vec
            best = int(np.argmax(sims))
            value = self._values[best]
        sim = float(sims[best])
        return (value if sim >= self.threshold else None), sim, vec

    def add(self, vec: np.ndarray, value: Any) -> None:
        with self._lock:
            self._vecs.append(vec)
            self._values.append(value)

    def __len__(self) -> int:
        return len(self._vecs)
