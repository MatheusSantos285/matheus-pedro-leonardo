---
## Arquitetura do Agente de Suporte (`agents/agente_suporte.py`)

### 1. Ferramentas (`@function_tool`) com Pydantic e `requests`
- **`classify_ticket(payload: ClassifyTicketInput)`:** Consome `POST /classify` (pipeline TF-IDF + LogisticRegression) retornando `intent` e `probability`.
- **`register_and_predict_ticket(ticket: RegisterPredictTicketInput)`:** Valida os metadados do cliente via modelos/Enums Pydantic (`customer_age`, `customer_gender`, `ticket_priority`, `ticket_channel`, `product_purchased`) e envia a requisição autenticada via `requests` para `POST /predict`, persistindo o registro no SQLite.

### 2. Comparativo de `tool_use_behavior` e `tool_choice`

| Configuração | Sem a configuração (Padrão) | Com a configuração | Efeito Observado |
| :--- | :--- | :--- | :--- |
| **`tool_use_behavior`**<br>(`"run_llm_again"` vs `"stop_on_first_tool"`) | O retorno JSON da ferramenta volta ao LLM, que realiza uma segunda inferência para redigir uma resposta conversacional. | O ciclo encerra imediatamente após a primeira tool executar; o retorno bruto da API torna-se o `final_output`. | Reduz latência e consumo de tokens quando o agente atua apenas como extrator/roteador estruturado. |
| **`tool_choice`**<br>(`"auto"` vs `"register_and_predict_ticket"`) | O LLM decide autonomamente se e qual ferramenta chamar com base no contexto da conversa. | Força o LLM a invocar a ferramenta especificada logo na 1ª rodada (`reset_tool_choice=True` volta para `"auto"` na 2ª rodada). | Garante determinismo na persistência do ticket antes de responder ao cliente, evitando loops infinitos. |