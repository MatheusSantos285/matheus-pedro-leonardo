"""Agente de suporte ao cliente (OpenAI Agents SDK) que consome POST /classify.

Pré-requisitos:
  - API FastAPI rodando (uvicorn) em API_URL
  - pip install -r agents/requirements.txt
  - Variáveis de ambiente obrigatórias:
      LLM_API_KEY   chave do provedor de LLM (aqui: Gemini, via Google AI Studio)
      API_USER      usuário da API FastAPI
      API_PASSWORD  senha da API FastAPI
  - Variáveis opcionais:
      LLM_MODEL     modelo do provedor (padrão: gemini-flash-lite-latest)
      LLM_BASE_URL  endpoint compatível com a API da OpenAI
      API_URL       endereço da API FastAPI (padrão: http://127.0.0.1:8000)

Execução (a partir da raiz do repositório):
  python agents/agente_suporte.py

Atenção: NÃO crie __init__.py dentro de agents/ -- o SDK da OpenAI também se
chama `agents` e a pasta local poderia sobrescrevê-lo.
"""
import asyncio
import os
from pathlib import Path

import httpx
from openai import APITimeoutError, AsyncOpenAI, InternalServerError, RateLimitError
from agents import (
    Agent,
    OpenAIChatCompletionsModel,
    Runner,
    function_tool,
    set_tracing_disabled,
)

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

# Tracing desativado: o SDK enviaria os traces à plataforma da OpenAI, que exige
# uma chave dela. O modelo de linguagem usado aqui é o Gemini (Google), acessado
# pelo endpoint compatível com a API da OpenAI; o SDK de agentes continua o mesmo.
set_tracing_disabled(True)

cliente_llm = AsyncOpenAI(
    api_key=os.environ["LLM_API_KEY"],
    base_url=os.getenv(
        "LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"
    ),
    timeout=30,      # falha rápido em vez de ficar esperando o provedor
    max_retries=0,   # as novas tentativas são feitas por executar_com_retry
)
MODELO_LLM = os.getenv("LLM_MODEL", "gemini-flash-lite-latest")

# Abaixo deste valor o agente trata a classificação como incerta.
LIMIAR_CONFIANCA = 0.5

_token_cache: str | None = None
_chamadas_ferramenta: list[str] = []  # registro das chamadas ao /classify (evidência)


def _get_token(force: bool = False) -> str:
    """Faz login uma vez e reutiliza o token (o /auth/token tem rate limit de 10/min)."""
    global _token_cache
    if _token_cache is None or force:
        resp = httpx.post(
            f"{API_URL}/auth/token",
            data={  # OAuth2PasswordRequestForm. Se a rota esperar JSON, troque por json=
                "username": os.environ["API_USER"],
                "password": os.environ["API_PASSWORD"],
            },
            timeout=10,
        )
        resp.raise_for_status()
        _token_cache = resp.json()["access_token"]
    return _token_cache


@function_tool
def classify_ticket(text: str) -> str:
    """Classifica a intenção de um ticket de suporte chamando POST /classify.

    Args:
        text: Texto do chamado, em inglês (idioma em que o modelo foi treinado).

    Retorna um JSON com 'intent' (intenção prevista) e 'probability' (0 a 1).
    """
    resp = None
    for attempt in range(2):
        resp = httpx.post(
            f"{API_URL}/classify",
            json={"text": text},
            headers={"Authorization": f"Bearer {_get_token(force=attempt == 1)}"},
            timeout=10,
        )
        if resp.status_code != 401:  # token expirado -> renova e tenta de novo
            break
    resp.raise_for_status()

    registro = f'classify_ticket(text="{text}") -> {resp.text}'
    _chamadas_ferramenta.append(registro)
    print(f"[ferramenta] {registro}", flush=True)
    return resp.text


agent = Agent(
    name="Agente de Suporte",
    model=OpenAIChatCompletionsModel(model=MODELO_LLM, openai_client=cliente_llm),
    instructions=(
        "Você é um atendente de suporte ao cliente, cordial e objetivo. "
        "Cumprimente o cliente apenas na primeira mensagem da conversa. "
        "Para CADA mensagem nova do cliente, use a ferramenta classify_ticket. "
        "O classificador só entende inglês: se o cliente escrever em outro idioma, "
        "traduza o relato para o inglês antes de chamar a ferramenta. "
        "Depois responda ao cliente no idioma dele, informando a intenção identificada "
        "e o próximo passo adequado (ex.: Technical issue -> orientar diagnóstico; "
        "Billing inquiry -> verificar cobrança; Cancellation request -> explicar o "
        "cancelamento; Refund request -> explicar o reembolso; Product inquiry -> "
        "esclarecer a dúvida do produto). "
        f"Se a probabilidade retornada for menor que {LIMIAR_CONFIANCA}, deixe claro que a "
        "classificação é incerta e faça UMA pergunta para esclarecer o pedido."
    ),
    tools=[classify_ticket],
)

TURNOS = [
    "Olá, comprei um iPhone e a tela parou de funcionar depois de uma atualização.",
    "Se isso não for resolvido, eu também gostaria de cancelar minha assinatura.",
    "Aliás, cobraram duas vezes no meu cartão este mês. Podem verificar?",
]


async def executar_com_retry(historico: list, tentativas: int = 5):
    """Repete a chamada se o provedor estiver sobrecarregado (503), limitando (429) ou lento."""
    for i in range(tentativas):
        try:
            return await Runner.run(agent, historico)
        except (InternalServerError, RateLimitError, APITimeoutError) as erro:
            espera = 3 * 2**i  # 3s, 6s, 12s, 24s, 48s
            print(
                f"Provedor indisponível ({type(erro).__name__}); nova tentativa em {espera}s...",
                flush=True,
            )
            await asyncio.sleep(espera)
    raise RuntimeError("Provedor de LLM indisponível após várias tentativas.")


async def main() -> None:
    historico: list = []
    linhas = [f"# Demonstração: agente de suporte (3 turnos)\n\nModelo: `{MODELO_LLM}`\n"]

    for i, mensagem in enumerate(TURNOS, start=1):
        historico.append({"role": "user", "content": mensagem})
        _chamadas_ferramenta.clear()
        print(f"\n>>> Turno {i}: enviando ao agente...", flush=True)
        resultado = await executar_com_retry(historico)
        historico = resultado.to_input_list()  # mantém o contexto entre turnos

        print(f"\n--- Turno {i} ---\nCLIENTE: {mensagem}\nAGENTE: {resultado.final_output}")
        ferramentas = "\n".join(f"- `{c}`" for c in _chamadas_ferramenta) or "- (nenhuma)"
        linhas.append(
            f"## Turno {i}\n\n**Cliente:** {mensagem}\n\n"
            f"**Chamadas à ferramenta:**\n{ferramentas}\n\n"
            f"**Agente:** {resultado.final_output}\n"
        )

    destino = Path(__file__).resolve().parent / "demo_3_turnos.md"
    destino.write_text("\n".join(linhas), encoding="utf-8")
    print(f"\nTranscrição salva em {destino}")


if __name__ == "__main__":
    asyncio.run(main())