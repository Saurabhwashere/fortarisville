"""
ssr_scorer.py — Semantic Similarity Rating (SSR) scorer.

Implements the SSR methodology validated by PyMC Labs on 9,300 real survey
responses across 57 product concepts (90% correlation with actual data).

Converts free-text agent responses to numeric 1–5 scores using
sentence-transformer embeddings and cosine similarity to anchor statements.
No new dependencies: sentence-transformers is already installed in the venv.
"""

import logging
from functools import lru_cache

import numpy as np

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Anchor statements — one per point on the 1–5 scale
# ---------------------------------------------------------------------------

_ANCHOR_STATEMENTS = [
    "Terrible idea. Strong opposition. Would not support or recommend this.",           # 1
    "Disappointing and problematic. Unlikely to support or engage with this.",          # 2
    "Mixed feelings. Some merit, some concerns. Could go either way.",                  # 3
    "Positive and encouraging. Likely to participate, purchase, or support this.",      # 4
    "Excellent idea. Enthusiastic endorsement. Strongly recommend and support this.",   # 5
]

_ANCHOR_SCORES = [1.0, 2.0, 3.0, 4.0, 5.0]


# ---------------------------------------------------------------------------
# Model loading — lazy, cached
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def _get_model():
    """Load sentence-transformer model once and cache across requests."""
    from sentence_transformers import SentenceTransformer  # type: ignore

    logger.info("SSR: loading sentence-transformer model (all-MiniLM-L6-v2)...")
    model = SentenceTransformer("all-MiniLM-L6-v2")
    logger.info("SSR: model loaded.")
    return model


@lru_cache(maxsize=1)
def _get_anchor_embeddings() -> "np.ndarray":
    """Embed the 5 anchor statements once and cache. Shape: (5, d)."""
    return _get_model().encode(_ANCHOR_STATEMENTS, normalize_embeddings=True)


# ---------------------------------------------------------------------------
# Scoring functions
# ---------------------------------------------------------------------------


def score_response_ssr(response_text: str) -> float:
    """
    Score a single response text on a 1.0–5.0 scale using SSR.

    Computes cosine similarity between the response embedding and 5 anchor
    statements (strongly negative → strongly positive), then softmax-weights
    the similarities to produce a continuous score.

    Args:
        response_text: Free-text agent response.

    Returns:
        Float in [1.0, 5.0]. Returns 3.0 (neutral) for empty inputs.
    """
    if not response_text or not response_text.strip():
        return 3.0

    model = _get_model()
    anchors = _get_anchor_embeddings()

    response_emb = model.encode([response_text.strip()], normalize_embeddings=True)[0]
    similarities = anchors @ response_emb  # cosine sim (embeddings are unit vectors)

    # Temperature-scaled softmax — sharpens discrimination between anchors.
    # Raw cosine similarities cluster near 0.3–0.6, so without scaling the
    # weights collapse toward uniform (~0.2 each), compressing scores to ~3.0.
    temperature = 15.0
    scaled = similarities * temperature
    exp_sim = np.exp(scaled - scaled.max())
    weights = exp_sim / exp_sim.sum()

    return round(float(np.dot(weights, _ANCHOR_SCORES)), 3)


def score_responses_batch(texts: list[str]) -> list[float]:
    """
    Score a batch of response texts — more efficient than scoring one at a time.

    Args:
        texts: List of free-text agent responses.

    Returns:
        List of floats in [1.0, 5.0], one per input.
    """
    if not texts:
        return []

    model = _get_model()
    anchors = _get_anchor_embeddings()

    # Replace empty strings with neutral placeholder so the batch stays aligned
    clean = [t.strip() if t and t.strip() else "neutral" for t in texts]
    response_embs = model.encode(clean, normalize_embeddings=True)  # (n, d)

    temperature = 15.0
    scores: list[float] = []
    for i, emb in enumerate(response_embs):
        if not texts[i] or not texts[i].strip():
            scores.append(3.0)
            continue
        sims = anchors @ emb
        scaled = sims * temperature
        exp_sim = np.exp(scaled - scaled.max())
        weights = exp_sim / exp_sim.sum()
        scores.append(round(float(np.dot(weights, _ANCHOR_SCORES)), 3))

    return scores


def aggregate_community_scores(scored_responses: list[dict]) -> dict[str, dict]:
    """
    Aggregate SSR scores by Helix community.

    Args:
        scored_responses: List of dicts each containing "community" (str) and
                          "score" (float) keys. Other keys are ignored.

    Returns:
        Dict mapping community name → {mean, std_dev, pct_positive, pct_negative, count}.
        pct_positive: % of responses scoring >= 3.5 (leaning positive)
        pct_negative: % of responses scoring < 2.5 (leaning negative)
    """
    from collections import defaultdict

    buckets: dict[str, list[float]] = defaultdict(list)
    for item in scored_responses:
        community = item.get("community", "Unknown")
        score = item.get("score")
        if score is not None:
            buckets[community].append(float(score))

    result: dict[str, dict] = {}
    for community, scores in buckets.items():
        arr = np.array(scores)
        result[community] = {
            "mean": round(float(np.mean(arr)), 3),
            "std_dev": round(float(np.std(arr)), 3),
            "pct_positive": round(float(np.mean(arr >= 3.0) * 100), 1),
            "pct_negative": round(float(np.mean(arr < 2.5) * 100), 1),
            "count": len(scores),
        }

    return result
