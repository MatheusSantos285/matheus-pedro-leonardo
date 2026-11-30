from functools import lru_cache
from pathlib import Path

import joblib
from fastapi import APIRouter, Depends

from models.classify import ClassifyRequest, ClassifyResponse
from security.auth import get_current_user

# routes/classify.py -> routes -> fastapi -> raiz do repositório
MODEL_PATH = (
    Path(__file__).resolve().parents[2] / "models" / "intent_classifier_pipeline.joblib"
)

router = APIRouter()


@lru_cache(maxsize=1)
def get_pipeline():
    """Carrega o pipeline uma única vez (na primeira requisição)."""
    return joblib.load(MODEL_PATH)


@router.post(
    "/classify",
    response_model=ClassifyResponse,
    tags=["AI Model Prediction"],
)
def classify_ticket(
    request: ClassifyRequest,                            # Gate 1: validação estrita
    current_username: str = Depends(get_current_user),   # Gate 2: JWT
):
    pipeline = get_pipeline()
    probabilities = pipeline.predict_proba([request.text])[0]
    best = int(probabilities.argmax())

    return ClassifyResponse(
        intent=str(pipeline.classes_[best]),
        probability=float(probabilities[best]),
    )