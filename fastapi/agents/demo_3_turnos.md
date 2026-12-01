# Demonstração: agente de suporte (3 turnos)

Modelo: `gemini-flash-lite-latest`

## Turno 1

**Cliente:** Olá, comprei um iPhone e a tela parou de funcionar depois de uma atualização.

**Chamadas à ferramenta:**
- `classify_ticket(text="Hello, I bought an iPhone and the screen stopped working after an update.") -> {"intent":"Product inquiry","probability":0.4520507679606362}`

**Agente:** Olá! Seja muito bem-vindo ao nosso suporte. 

Como a inteligência do nosso sistema ficou um pouco incerta sobre o seu caso (classificado como *Product inquiry* com baixa probabilidade), você poderia me confirmar se deseja saber mais informações sobre as especificações do aparelho, se precisa acionar a garantia por defeito ou se gostaria de solicitar a troca/reembolso?

## Turno 2

**Cliente:** Se isso não for resolvido, eu também gostaria de cancelar minha assinatura.

**Chamadas à ferramenta:**
- `classify_ticket(text="If this is not resolved, I would also like to cancel my subscription.") -> {"intent":"Billing inquiry","probability":0.6632915481943462}`

**Agente:** Identifiquei que sua solicitação está relacionada a uma consulta de cobrança ou gestão de conta (*Billing inquiry*). 

Para prosseguir, o próximo passo adequado é verificar o status da sua assinatura e as opções disponíveis para o cancelamento em nosso sistema. Poderia me informar o e-mail cadastrado na sua conta para que eu possa localizar a assinatura?

## Turno 3

**Cliente:** Aliás, cobraram duas vezes no meu cartão este mês. Podem verificar?

**Chamadas à ferramenta:**
- `classify_ticket(text="By the way, they charged my card twice this month. Can you check?") -> {"intent":"Product inquiry","probability":0.4795576658944094}`

**Agente:** Notamos que a classificação do seu pedido ficou um pouco incerta (*Product inquiry*). Para que eu possa te ajudar da forma correta, você poderia confirmar se o seu objetivo é verificar a duplicidade da cobrança na fatura ou tirar dúvidas sobre o valor cobrado?
