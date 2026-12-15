# Comparativo de ferramentas

**Prompt utilizado:** Comprei um iPhone e a tela parou de funcionar após uma atualização.

## Resultados individuais

### A1 - tool_choice auto

```json
{
  "configuracao": "A1 - tool_choice auto",
  "chamadas_tool": 1,
  "requisicoes_llm": 2,
  "tokens_entrada": 558,
  "tokens_saida": 51,
  "tokens_total": 609,
  "tempo_segundos": 8.223,
  "final_output": "A intenção classificada foi **Billing inquiry** com uma probabilidade de **0,28**.",
  "ferramentas": [
    "classify_ticket(text=\"I bought an iPhone and the screen stopped working after an update.\") -> {\"intent\":\"Billing inquiry\",\"probability\":0.2782552702472597}"
  ]
}
```


### A2 - tool_choice required

```json
{
  "configuracao": "A2 - tool_choice required",
  "chamadas_tool": 1,
  "requisicoes_llm": 2,
  "tokens_entrada": 558,
  "tokens_saida": 107,
  "tokens_total": 665,
  "tempo_segundos": 1.732,
  "final_output": "A intenção classificada foi **Billing inquiry** (Consulta de faturamento), com uma probabilidade de **0.2783** (cerca de 27,8%). \n\n*(Nota: O texto foi traduzido para o inglês \"I bought an iPhone and the screen stopped working after an update.\" antes de ser enviado para a ferramenta de classificação).*",
  "ferramentas": [
    "classify_ticket(text=\"I bought an iPhone and the screen stopped working after an update.\") -> {\"intent\":\"Billing inquiry\",\"probability\":0.2782552702472597}"
  ]
}
```


### B1 - run_llm_again

```json
{
  "configuracao": "B1 - run_llm_again",
  "chamadas_tool": 1,
  "requisicoes_llm": 2,
  "tokens_entrada": 558,
  "tokens_saida": 54,
  "tokens_total": 612,
  "tempo_segundos": 1.74,
  "final_output": "A intenção classificada para o chamado foi **Billing inquiry** com uma probabilidade de **0.28**.",
  "ferramentas": [
    "classify_ticket(text=\"I bought an iPhone and the screen stopped working after an update.\") -> {\"intent\":\"Billing inquiry\",\"probability\":0.2782552702472597}"
  ]
}
```


### B2 - stop_on_first_tool

```json
{
  "configuracao": "B2 - stop_on_first_tool",
  "chamadas_tool": 1,
  "requisicoes_llm": 1,
  "tokens_entrada": 244,
  "tokens_saida": 30,
  "tokens_total": 274,
  "tempo_segundos": 0.688,
  "final_output": "{\"intent\":\"Billing inquiry\",\"probability\":0.2782552702472597}",
  "ferramentas": [
    "classify_ticket(text=\"I bought an iPhone and the screen stopped working after an update.\") -> {\"intent\":\"Billing inquiry\",\"probability\":0.2782552702472597}"
  ]
}
```


## Comparativo consolidado

| Configuração | Tools | Chamadas LLM | Tokens | Tempo (s) |
|---|---:|---:|---:|---:|
| A1 - tool_choice auto | 1 | 2 | 609 | 8.223 |
| A2 - tool_choice required | 1 | 2 | 665 | 1.732 |
| B1 - run_llm_again | 1 | 2 | 612 | 1.74 |
| B2 - stop_on_first_tool | 1 | 1 | 274 | 0.688 |