# Demonstração: agente de suporte (3 turnos)

Modelo: `gemini-flash-lite-latest`

## Turno 1

**Cliente:** Olá, comprei um iPhone e a tela parou de funcionar depois de uma atualização.

**Chamadas à ferramenta:**
- `classify_ticket(text="Hello, I bought an iPhone and the screen stopped working after an update.") -> {"intent":"Product inquiry","probability":0.4520507679606362}`

**Agente:** Olá! Seja muito bem-vindo ao nosso suporte. 

Com base no seu relato sobre a tela do seu iPhone após a atualização, identifiquei provável relação com **Product inquiry** (Consulta sobre o produto), mas com uma precisão um pouco incerta (probabilidade de 45%). 

Para que eu possa direcionar seu atendimento da melhor forma e entender se você precisa de orientações técnicas, reparo ou suporte de garantia, você poderia me informar se a atualização foi feita diretamente pelo sistema do aparelho (iOS) e se o toque ainda responde ou se a tela está totalmente preta?

## Turno 2

**Cliente:** Se isso não for resolvido, eu também gostaria de cancelar minha assinatura.

**Chamadas à ferramenta:**
- `classify_ticket(text="If this is not resolved, I would also like to cancel my subscription.") -> {"intent":"Billing inquiry","probability":0.6632915481943462}`

**Agente:** Identifiquei que a sua intenção principal no momento é **Billing inquiry** (Consulta de faturamento/cobrança), com uma probabilidade de cerca de 66%. 

Como você mencionou o desejo de cancelar caso o problema do iPhone não seja resolvido, o nosso próximo passo é verificar a situação da sua assinatura atual e quais seriam as implicações ou os passos necessários para realizar o cancelamento (ou mantê-la caso o problema técnico seja solucionado). 

Você gostaria que eu inicie o processo de verificação da sua assinatura ou prefere tentar mais algum procedimento de diagnóstico no seu iPhone primeiro?

## Turno 3

**Cliente:** Aliás, cobraram duas vezes no meu cartão este mês. Podem verificar?

**Chamadas à ferramenta:**
- `classify_ticket(text="By the way, I was charged twice on my card this month. Can you check?") -> {"intent":"Product inquiry","probability":0.4795576658944094}`

**Agente:** Identifiquei que sua solicitação se refere a **Product inquiry** (Consulta sobre o produto / cobrança), com uma probabilidade aproximada de 48% (uma classificação incerta).

Compreendo perfeitamente a sua preocupação com a cobrança duplicada no seu cartão neste mês. Para que eu possa verificar o seu histórico de pagamentos e estornar o valor cobrado indevidamente, você poderia confirmar o e-mail cadastrado na sua conta e os últimos 4 dígitos do cartão utilizado?


---

# Demonstração Tarefa 2: `tool_use_behavior` e `tool_choice`

**Prompt de entrada:** Comprei um iPhone e a tela apagou do nada hoje. Tenho 29 anos, sou homem, estou entrando em contato pelo Chat e o problema é de prioridade High.

## (a) `tool_use_behavior='stop_on_first_tool'`
- **Final Output (retorno bruto da ferramenta sem 2ª chamada ao LLM):** `{"intent":"Refund request","probability":0.7257786727628908}`

## (b) `ModelSettings(tool_choice='register_and_predict_ticket')`
- **Final Output (resposta redigida pelo LLM após executar a tool forçada):** Seu chamado foi registrado com sucesso em nosso sistema! 

Aqui estão os detalhes do seu atendimento:
- **Produto:** iPhone
- **Canal:** Chat
- **Prioridade:** High
- **Intenção prevista:** Consulta de produto / Suporte técnico

Em breve nossa equipe entrará em contato para ajudar com o problema na tela do seu aparelho.
