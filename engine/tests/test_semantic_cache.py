import numpy as np

from engine.caching.semantic_cache import SemanticCache

VECS = {"a": [1, 0], "a2": [0.95, 0.312], "b": [0, 1]}


def fake_embed(texts):
    v = np.array([VECS[t] for t in texts], dtype=float)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def test_hit_only_above_threshold():
    cache = SemanticCache(fake_embed, threshold=0.9)
    hit, sim, vec = cache.lookup("a")
    assert hit is None and sim == 0.0  # empty cache
    cache.add(vec, "answer-a")
    hit, sim, _ = cache.lookup("a2")
    assert hit == "answer-a" and sim > 0.9
    hit, sim, _ = cache.lookup("b")
    assert hit is None and sim < 0.1
    assert len(cache) == 1
