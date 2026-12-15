"""Agente de suporte ao cliente (OpenAI Agents SDK) que consome POST /classify e POST /predict.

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
import json
import os
import sys
from enum import Enum
from pathlib import Path
import argparse
import httpx
import time
import requests
from dotenv import load_dotenv
from openai import APITimeoutError, AsyncOpenAI, InternalServerError, RateLimitError
from pydantic import BaseModel, Field
from agents import (
    Agent,
    ModelSettings,
    OpenAIChatCompletionsModel,
    Runner,
    SQLiteSession,
    function_tool,
    set_tracing_disabled,
)

# Permite importar o pacote `security` ao executar de fastapi/agents/
_FASTAPI_DIR = str(Path(__file__).resolve().parents[1])
if _FASTAPI_DIR not in sys.path:
    sys.path.insert(0, _FASTAPI_DIR)

from security.config import ADMIN_PASSWORD, ADMIN_USERNAME  # noqa: E402

load_dotenv()

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")

SESSION_DB_PATH = (
    Path(__file__).resolve().parent / "agent_sessions.db"
)

SESSION_ID = os.getenv(
    "AGENT_SESSION_ID",
    "suporte_demo_001"
)
# Tracing desativado: o SDK enviaria os traces à plataforma da OpenAI, que exige
# uma chave dela. O modelo de linguagem usado aqui é o Gemini (Google), acessado
# pelo endpoint compatível com a API da OpenAI; o SDK de agentes continua o mesmo.
set_tracing_disabled(True)

cliente_llm = AsyncOpenAI(
    api_key=os.environ["LLM_API_KEY"],
    base_url=os.getenv(
        "LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"
    ),
    timeout=30,
    max_retries=0,
)
MODELO_LLM = os.getenv("LLM_MODEL", "gemini-flash-lite-latest")
LLM_MODEL_INSTANCE = OpenAIChatCompletionsModel(
    model=MODELO_LLM, openai_client=cliente_llm
)

# Abaixo deste valor o agente trata a classificação como incerta.
LIMIAR_CONFIANCA = 0.5

_token_cache: str | None = None
_chamadas_ferramenta: list[str] = []


def _get_token(force: bool = False) -> str:
    """Faz login uma vez e reutiliza o token (o /auth/token tem rate limit de 10/min)."""
    global _token_cache
    if _token_cache is None or force:
        # Credenciais centralizadas em fastapi/security/config.py (TP1 — Questão 6)
        username = os.getenv("API_USER") or ADMIN_USERNAME
        password = os.getenv("API_PASSWORD") or ADMIN_PASSWORD
        resp = httpx.post(
            f"{API_URL}/auth/token",
            data={"username": username, "password": password},
            timeout=10,
        )
        resp.raise_for_status()
        _token_cache = resp.json()["access_token"]
    return _token_cache


# ==============================================================================
# TAREFA 1: Modelos Pydantic Tipados para Inputs das @function_tool
# ==============================================================================
class CustomerGenderEnum(str, Enum):
    MALE = "Male"
    FEMALE = "Female"


class TicketPriorityEnum(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class TicketChannelEnum(str, Enum):
    EMAIL = "Email"
    CHAT = "Chat"
    PHONE = "Phone"
    SOCIAL_MEDIA = "Social media"


class ProductPurchasedEnum(str, Enum):
    CANON_EOS = "Canon EOS"
    GOPRO_HERO = "GoPro Hero"
    NEST_THERMOSTAT = "Nest Thermostat"
    AMAZON_ECHO = "Amazon Echo"
    IPHONE = "iPhone"


class ClassifyTicketInput(BaseModel):
    """Modelo Pydantic tipado para entrada da ferramenta de classificação rápida."""
    text: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description="Texto do chamado em inglês (idioma em que o modelo ML foi treinado).",
    )


class RegisterPredictTicketInput(BaseModel):
    """Modelo Pydantic tipado para registrar e obter predição completa via POST /predict."""
    text: str = Field(
        ...,
        min_length=10,
        max_length=1000,
        description="Texto descritivo da queixa ou solicitação do cliente (mínimo 10 caracteres).",
    )
    customer_age: int = Field(
        default=30,
        ge=18,
        le=70,
        description="Idade do cliente entre 18 e 70 anos (padrão: 30 se não informada).",
    )
    customer_gender: CustomerGenderEnum = Field(
        default=CustomerGenderEnum.FEMALE,
        description="Gênero do cliente ('Male' ou 'Female').",
    )
    ticket_priority: TicketPriorityEnum = Field(
        default=TicketPriorityEnum.MEDIUM,
        description="Prioridade do ticket ('Low', 'Medium', 'High' ou 'Critical').",
    )
    ticket_channel: TicketChannelEnum = Field(
        default=TicketChannelEnum.CHAT,
        description="Canal de atendimento ('Email', 'Chat', 'Phone' ou 'Social media').",
    )
    product_purchased: ProductPurchasedEnum = Field(
        ...,
        description="Produto adquirido pelo cliente (ex.: 'iPhone', 'Canon EOS', 'GoPro Hero', 'Nest Thermostat', 'Amazon Echo').",
    )


# ==============================================================================
# @function_tool 1: Classificação ML via POST /classify
# ==============================================================================
@function_tool
def classify_ticket(payload: ClassifyTicketInput) -> str:
    """Classifica a intenção de um ticket de suporte chamando POST /classify.

    Retorna um JSON com 'intent' (intenção prevista) e 'probability' (0 a 1).
    """
    resp = None
    for attempt in range(2):
        resp = httpx.post(
            f"{API_URL}/classify",
            json=payload.model_dump(mode="json"),
            headers={"Authorization": f"Bearer {_get_token(force=attempt == 1)}"},
            timeout=10,
        )
        if resp.status_code != 401:
            break
    resp.raise_for_status()

    registro = f'classify_ticket(text="{payload.text}") -> {resp.text}'
    _chamadas_ferramenta.append(registro)
    print(f"[ferramenta] {registro}", flush=True)
    return resp.text


# ==============================================================================
# @function_tool 2 (Tarefa 1): Registro + Predição na API FastAPI via `requests`
# ==============================================================================
@function_tool
def register_and_predict_ticket(ticket: RegisterPredictTicketInput) -> str:
    """Registra um novo ticket no banco de dados e executa a predição completa via requests
    no endpoint protegido POST /predict da API FastAPI local.
    """
    resp = None
    for attempt in range(2):
        resp = requests.post(
            f"{API_URL}/predict",
            json=ticket.model_dump(mode="json"),
            headers={"Authorization": f"Bearer {_get_token(force=attempt == 1)}"},
            timeout=10,
        )
        if resp.status_code != 401:
            break
    resp.raise_for_status()

    resultado_json = json.dumps(resp.json(), ensure_ascii=False)
    registro = f"register_and_predict_ticket({ticket.model_dump(mode='json')}) -> {resultado_json}"
    _chamadas_ferramenta.append(registro)
    print(f"[ferramenta] {registro}", flush=True)
    return resultado_json


# ==============================================================================
# Agente Principal (Multi-turno)
# ==============================================================================
agent = Agent(
    name="Agente de Suporte",
    model=LLM_MODEL_INSTANCE,
    instructions=(
        "Você é um atendente de suporte ao cliente, cordial e objetivo. "
        "NUNCA responda apenas 'um momento' ou diga que vai analisar sem agir: "
        "você DEVE chamar a ferramenta `classify_ticket` imediatamente em CADA turno "
        "antes de gerar qualquer texto ao cliente. "
        "Cumprimente o cliente apenas na primeira mensagem da conversa. "
        "Caso o cliente forneça dados completos de produto e perfil para abrir um chamado formal, "
        "você também pode usar `register_and_predict_ticket`. "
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
    tools=[classify_ticket, register_and_predict_ticket],
)


# ==============================================================================
# TAREFA 2: Agentes configurados com stop_on_first_tool e tool_choice
# ==============================================================================

# 2(a) Agente que encerra o ciclo automaticamente após executar classify_ticket
agente_stop_on_first_tool = Agent(
    name="AgenteClassificadorStopOnFirstTool",
    model=LLM_MODEL_INSTANCE,
    instructions=(
        "Traduza a queixa do cliente para o inglês e execute a ferramenta `classify_ticket`."
    ),
    tools=[classify_ticket],
    tool_use_behavior="stop_on_first_tool",
)

# 2(b) Agente que força o uso obrigatório de uma ferramenta específica via tool_choice
agente_tool_choice_forcado = Agent(
    name="AgenteRegistroObrigatorio",
    model=LLM_MODEL_INSTANCE,
    instructions=(
        "Você é um assistente de triagem. Registre obrigatoriamente o chamado do cliente "
        "usando `register_and_predict_ticket` e depois confirme o protocolo ao cliente em português."
    ),
    tools=[classify_ticket, register_and_predict_ticket],
    model_settings=ModelSettings(
        tool_choice="register_and_predict_ticket"
    ),
    reset_tool_choice=True,  # Volta para 'auto' após a 1ª rodada para não gerar loop infinito
)
# ==============================================================================
# Comparativos controlados
# ==============================================================================

INSTRUCOES_COMPARATIVO = (
    "Você é um agente de suporte ao cliente. "
    "Classifique o relato utilizando classify_ticket "
    "quando necessário. Traduza o relato para o inglês "
    "antes de chamar a ferramenta. "
    "Apresente a intenção e a probabilidade retornadas. "
    "Se não utilizar a ferramenta, informe isso claramente."
)


agente_comparativo_auto = Agent(
    name="ComparativoAuto",
    model=LLM_MODEL_INSTANCE,
    instructions=INSTRUCOES_COMPARATIVO,
    tools=[classify_ticket],
    model_settings=ModelSettings(
        tool_choice="auto"
    ),
    tool_use_behavior="run_llm_again"
)


agente_comparativo_required = Agent(
    name="ComparativoRequired",
    model=LLM_MODEL_INSTANCE,
    instructions=INSTRUCOES_COMPARATIVO,
    tools=[classify_ticket],
    model_settings=ModelSettings(
        tool_choice="required"
    ),
    tool_use_behavior="run_llm_again",
    reset_tool_choice=True
)


agente_comparativo_stop = Agent(
    name="ComparativoStop",
    model=LLM_MODEL_INSTANCE,
    instructions=INSTRUCOES_COMPARATIVO,
    tools=[classify_ticket],
    model_settings=ModelSettings(
        tool_choice="required"
    ),
    tool_use_behavior="stop_on_first_tool",
    reset_tool_choice=True
)

TURNOS = [
    "Olá, comprei um iPhone e a tela parou de funcionar depois de uma atualização.",
    "Se isso não for resolvido, eu também gostaria de cancelar minha assinatura.",
    "Aliás, cobraram duas vezes no meu cartão este mês. Podem verificar?",
]


async def executar_com_retry(
    agente_alvo: Agent,
    entrada,
    tentativas: int = 5,
    session: SQLiteSession | None = None
):
    """
    Executa o agente, permitindo a utilização de uma sessão
    persistente quando fornecida.
    """

    for i in range(tentativas):

        try:

            return await Runner.run(
                agente_alvo,
                entrada,
                session=session
            )

        except (
            InternalServerError,
            RateLimitError,
            APITimeoutError
        ) as erro:

            # Evita repetir automaticamente operações
            # que possam ter realizado gravações no banco.
            ferramentas = {
                tool.name for tool in agente_alvo.tools
            }

            if "register_and_predict_ticket" in ferramentas:
                raise

            if i == tentativas - 1:
                raise

            espera = 3 * 2**i

            print(
                f"Provedor indisponível "
                f"({type(erro).__name__}); "
                f"nova tentativa em {espera}s...",
                flush=True
            )

            await asyncio.sleep(espera)

    raise RuntimeError(
        "Provedor de LLM indisponível."
    )


async def demonstrar_tarefa_2() -> str:

    prompt_teste = (
        "Comprei um iPhone e a tela parou "
        "de funcionar após uma atualização."
    )

    configuracoes = [

        (
            "A1 - tool_choice auto",
            agente_comparativo_auto
        ),

        (
            "A2 - tool_choice required",
            agente_comparativo_required
        ),

        (
            "B1 - run_llm_again",
            agente_comparativo_required
        ),

        (
            "B2 - stop_on_first_tool",
            agente_comparativo_stop
        )
    ]

    resultados = []

    linhas = [
        "# Comparativo de ferramentas",
        f"\n**Prompt utilizado:** {prompt_teste}",
        "\n## Resultados individuais"
    ]

    for nome, agente_alvo in configuracoes:

        _chamadas_ferramenta.clear()

        print(f"\n>>> Executando: {nome}")

        inicio = time.perf_counter()

        resultado = await Runner.run(
            agente_alvo,
            prompt_teste
        )

        tempo = time.perf_counter() - inicio

        chamadas = list(_chamadas_ferramenta)

        usage = resultado.context_wrapper.usage

        dados = {
            "configuracao": nome,
            "chamadas_tool": len(chamadas),
            "requisicoes_llm": usage.requests,
            "tokens_entrada": usage.input_tokens,
            "tokens_saida": usage.output_tokens,
            "tokens_total": usage.total_tokens,
            "tempo_segundos": round(tempo, 3),
            "final_output": str(resultado.final_output),
            "ferramentas": chamadas
        }

        resultados.append(dados)

        print(
            json.dumps(
                dados,
                ensure_ascii=False,
                indent=2
            )
        )

        linhas.append(
            f"\n### {nome}\n\n"
            f"```json\n"
            f"{json.dumps(dados, ensure_ascii=False, indent=2)}"
            f"\n```\n"
        )

    linhas.extend([
        "\n## Comparativo consolidado\n",
        "| Configuração | Tools | Chamadas LLM | Tokens | Tempo (s) |",
        "|---|---:|---:|---:|---:|"
    ])

    for item in resultados:

        linhas.append(
            f"| {item['configuracao']} "
            f"| {item['chamadas_tool']} "
            f"| {item['requisicoes_llm']} "
            f"| {item['tokens_total']} "
            f"| {item['tempo_segundos']} |"
        )

    return "\n".join(linhas)


async def main() -> None:

    parser = argparse.ArgumentParser(
        description="Agente de suporte com memória persistente"
    )

    parser.add_argument(
        "--mode",
        choices=["demo", "chat", "compare", "history"],
        default="demo"
    )

    parser.add_argument(
        "--session-id",
        default=SESSION_ID
    )

    parser.add_argument(
        "--reset-session",
        action="store_true"
    )

    args = parser.parse_args()

    # Experimentos de ferramentas são independentes da memória.
    if args.mode == "compare":

        relatorio = await demonstrar_tarefa_2()

        destino = (
            Path(__file__).resolve().parent
            / "demo_comparativo_tools.md"
        )

        destino.write_text(
            relatorio,
            encoding="utf-8"
        )

        print(f"Comparativo salvo em: {destino}")

        return

    session = SQLiteSession(
        args.session_id,
        str(SESSION_DB_PATH)
    )

    if args.reset_session:
        await session.clear_session()

    historico_anterior = await session.get_items()

    print(f"ID da sessão: {args.session_id}")
    print(f"Banco de sessões: {SESSION_DB_PATH}")
    print(
        f"Itens recuperados: {len(historico_anterior)}"
    )

    # Consulta do histórico persistido.
    if args.mode == "history":

        print(
            json.dumps(
                historico_anterior,
                ensure_ascii=False,
                indent=2,
                default=str
            )
        )

        return

    # Conversa interativa.
    if args.mode == "chat":

        print("\nDigite 'sair' para encerrar.\n")

        while True:

            mensagem = input("CLIENTE: ").strip()

            if mensagem.lower() in {"sair", "exit"}:
                break

            if not mensagem:
                continue

            _chamadas_ferramenta.clear()

            resultado = await executar_com_retry(
                agent,
                mensagem,
                session=session
            )

            print(
                f"\nAGENTE: {resultado.final_output}\n"
            )

            itens = await session.get_items()

            print(
                f"[SQLiteSession] "
                f"Itens persistidos: {len(itens)}\n"
            )

        print("Sessão preservada no SQLite.")

        return

    # Demonstração automática dos três turnos.
    linhas = [
        "# Demonstração: agente com SQLiteSession",
        f"\nModelo: `{MODELO_LLM}`",
        f"\nSession ID: `{args.session_id}`",
        f"\nItens recuperados: {len(historico_anterior)}"
    ]

    for i, mensagem in enumerate(TURNOS, start=1):

        _chamadas_ferramenta.clear()

        resultado = await executar_com_retry(
            agent,
            mensagem,
            session=session
        )

        print(f"\n--- Turno {i} ---")
        print(f"CLIENTE: {mensagem}")
        print(f"AGENTE: {resultado.final_output}")

        ferramentas = "\n".join(
            f"- `{c}`"
            for c in _chamadas_ferramenta
        ) or "- (nenhuma)"

        itens = await session.get_items()

        linhas.append(
            f"\n## Turno {i}\n\n"
            f"**Cliente:** {mensagem}\n\n"
            f"**Chamadas às ferramentas:**\n"
            f"{ferramentas}\n\n"
            f"**Agente:** {resultado.final_output}\n\n"
            f"**Itens persistidos:** {len(itens)}\n"
        )

    destino = (
        Path(__file__).resolve().parent
        / "demo_sqlite_session.md"
    )

    destino.write_text(
        "\n".join(linhas),
        encoding="utf-8"
    )

    print(f"\nDemonstração salva em: {destino}")


if __name__ == "__main__":
    asyncio.run(main())