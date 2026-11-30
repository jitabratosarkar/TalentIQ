
from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _load_model() -> SentenceTransformer:
    """Load the sentence-embedding model once and reuse it."""
    return SentenceTransformer(MODEL_NAME)


def calculate_similarity(
    resume_text: str,
    job_description: str,
) -> dict[str, float]:
    """
    Calculate semantic similarity between a resume and a job description.

    Returns:
        A dictionary containing the cosine similarity score as a percentage.
    """
    if not isinstance(resume_text, str) or not isinstance(job_description, str):
        raise TypeError("Resume text and job description must be strings.")

    resume_text = resume_text.strip()
    job_description = job_description.strip()

    if not resume_text:
        raise ValueError("Resume text cannot be empty.")

    if not job_description:
        raise ValueError("Job description cannot be empty.")

    model = _load_model()

    embeddings = model.encode(
        [resume_text, job_description],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )

    if embeddings.shape[0] != 2 or not np.isfinite(embeddings).all():
        raise ValueError("The model produced invalid text embeddings.")

    score = float(np.dot(embeddings[0], embeddings[1]))

    # Cosine similarity can be negative, so clamp it to the valid range
    # used for this application's displayed percentage.
    score = max(0.0, min(1.0, score))

    return {
        "similarity_score": round(score * 100, 2),
    }
