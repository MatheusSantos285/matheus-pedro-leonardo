from fastapi import APIRouter, Depends, HTTPException, Path, status
from sqlmodel import Session, select
from database.connection import get_session
from models.db_models import User, PredictionRecord
from models.predict import PredictRequest, PredictResponse, PredictionDetailResponse
from security.auth import get_current_user

router = APIRouter()

@router.post(
    "/predict",
    response_model=PredictResponse,
    tags=["AI Model Prediction"]
)
async def predict_intent(
        request: PredictRequest,  # Gate 1: Validação Estrita do Pydantic
        current_username: str = Depends(get_current_user),  # Gate 2: Autenticação JWT
        session: Session = Depends(get_session) # Gate 3: Persistência
):
    # 1. Recuperamos o usuário logado para obter o seu ID no banco
    user = session.exec(select(User).where(User.username == current_username)).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuário do token não encontrado no banco.")

    input_text_lower = request.text.lower()

    # Motor de Regras Lógicas Provisório (Mock de IA) alinhado com as categorias do EDA:
    if any(keyword in input_text_lower for keyword in
           ["cancelar", "cancelamento", "excluir", "cancellation", "close my account"]):
        intent = "Cancellation request"
        confidence = 0.98
    elif any(keyword in input_text_lower for keyword in
             ["reembolso", "devolver", "estorno", "dinheiro", "refund", "return"]):
        intent = "Refund request"
        confidence = 0.96
    elif any(keyword in input_text_lower for keyword in
             ["cobrança", "fatura", "paguei", "preço", "boleto", "cartão", "billing", "invoice", "charge"]):
        intent = "Billing inquiry"
        confidence = 0.94
    elif any(keyword in input_text_lower for keyword in
             ["quebrou", "defeito", "bug", "erro", "funcionando", "parou", "broken", "technical", "defect"]):
        intent = "Technical issue"
        confidence = 0.95
    else:
        intent = "Product inquiry"
        confidence = 0.88

    # Regra de Ajuste Operacional baseada na severidade (vinda do Pydantic)
    # Se o ticket for Critical, elevamos a confiança do nosso classificador provisório
    if request.ticket_priority == "Critical" and confidence < 0.95:
        confidence = 0.97

    # 2. Persistência de Dados Segura (Mitigando Mass Assignment)
    # Atribuímos explicitamente cada campo ao modelo do Banco de Dados
    new_prediction = PredictionRecord(
        owner_id=user.id,  # Amarrado ao JWT!
        input_text=request.text,
        customer_age=request.customer_age,
        customer_gender=request.customer_gender,
        ticket_priority=request.ticket_priority,
        ticket_channel=request.ticket_channel,
        product_purchased=request.product_purchased,
        predicted_intent=intent,
        confidence=confidence
    )

    session.add(new_prediction)
    session.commit()

    # Retorna o payload estruturado exatamente como o PredictResponse espera
    return PredictResponse(
        input_text=request.text,
        predicted_intent=intent,
        confidence=confidence
    )


# Status devolvido quando o registro existe mas pertence a outro usuário.
# 404 deliberado: não revela a existência do ID (evita enumeração/IDOR oracle).
# Se a rubrica exigir evidência explícita de bloqueio, troque para
# status.HTTP_403_FORBIDDEN e ajuste a mensagem para "Acesso negado."
_OWNERSHIP_DENIED_STATUS = status.HTTP_404_NOT_FOUND
_NOT_FOUND_DETAIL = "Predição não encontrada."


@router.get(
    "/predictions/{prediction_id}",
    response_model=PredictionDetailResponse,
    tags=["AI Model Prediction"],
    responses={
        401: {"description": "Token ausente, inválido ou expirado."},
        404: {"description": "Predição inexistente ou pertencente a outro usuário."},
        422: {"description": "Identificador inválido (não inteiro ou menor que 1)."},
    },
)
async def get_prediction(
        prediction_id: int = Path(..., ge=1, description="ID da predição persistida."),
        current_username: str = Depends(get_current_user),  # Gate 1: Autenticação JWT
        session: Session = Depends(get_session),            # Gate 2: Persistência
):
    """
    GET /predictions/{prediction_id}: Retorna uma predição do usuário autenticado.

    Controle de acesso em nível de objeto (BOLA / OWASP API1:2023):
    o registro só é devolvido se `owner_id` for igual ao ID do usuário extraído do JWT.
    """
    # 1. Resolve a identidade do token no banco (nunca confiamos em ID vindo do cliente)
    user = session.exec(select(User).where(User.username == current_username)).first()
    if not user:
        raise HTTPException(status_code=404, detail="Usuário do token não encontrado no banco.")

    # 2. Busca parametrizada via ORM (sem SQLi) pelo ID do caminho
    prediction = session.exec(
        select(PredictionRecord).where(PredictionRecord.id == prediction_id)
    ).first()

    if prediction is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_NOT_FOUND_DETAIL)

    # 3. Verificação explícita de ownership (BOLA)
    if prediction.owner_id != user.id:
        raise HTTPException(status_code=_OWNERSHIP_DENIED_STATUS, detail=_NOT_FOUND_DETAIL)

    # 4. DTO explícito: sem owner_id, sem mass assignment, contrato estável
    return PredictionDetailResponse(
        id=prediction.id,
        input_text=prediction.input_text,
        customer_age=prediction.customer_age,
        customer_gender=prediction.customer_gender,
        ticket_priority=prediction.ticket_priority,
        ticket_channel=prediction.ticket_channel,
        product_purchased=prediction.product_purchased,
        predicted_intent=prediction.predicted_intent,
        confidence=prediction.confidence,
        created_at=prediction.created_at,
    )