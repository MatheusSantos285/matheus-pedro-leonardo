## 1. Modelo(s) Candidato(s) para Classificação de Intenções

Para a tarefa principal do projeto — a classificação supervisionada multiclasse da intenção do chamado de suporte (variável alvo categórica `Ticket Type`, composta pelas classes *Technical issue*, *Billing inquiry*, *Cancellation request*, *Product inquiry* e *Refund request*) a partir do texto livre da coluna `Ticket Description` —, selecionam-se os seguintes algoritmos candidatos:

### 1.1. Candidato Principal: Regressão Logística Multinomial (*Multinomial Logistic Regression*)

* **Descrição:** Modelo linear generalizado que utiliza a função *Softmax* para estender a classificação binária a cenários com múltiplas classes ($K = 5$), atribuindo uma distribuição de probabilidades sobre as classes possíveis:
  $$P(Y = k \mid \mathbf{x}) = \frac{e^{\mathbf{w}_k^T \mathbf{x} + b_k}}{\sum_{j=1}^{K} e^{\mathbf{w}_j^T \mathbf{x} + b_j}}$$
* **Adequação ao Problema:**
  1. **Excelente Desempenho em Espaços Esparsos de Alta Dimensionalidade:** Em processamento de linguagem natural (NLP), matrizes de contagem de palavras (*Bag-of-Words*) geram milhares de colunas, com esparsidade superior a 95%. Modelos lineares baseados em gradiente convergem rapidamente e mantêm estabilidade numérica sob essas condições.
  2. **Interpretabilidade dos Pesos ($\mathbf{w}$):** Permite inspecionar diretamente os coeficientes associados a cada palavra do vocabulário, viabilizando a auditoria das decisões do modelo e a identificação de termos com maior peso preditivo para cada intenção.
  3. **Calibração de Incerteza:** Produz escores de probabilidade calibrados, fundamentais para estabelecer limiares de confiança (*confidence thresholds*) antes de despachar o chamado para atendimento automático ou humano.
  4. **Controle de Sobreajuste (*Overfitting*):** A inclusão de termos de regularização $L_2$ (Ridge) ou $L_1$ (Lasso) previne a supervalorização de termos espúrios ou ruídos do corpus.

### 1.2. Candidato Secundário: Máquina de Vetores de Suporte com Kernel Linear (*Linear Support Vector Machine - LinearSVC*)

* **Descrição:** Algoritmo que busca encontrar o hiperplano de separação ótimo que maximiza a margem geométrica entre as classes no espaço vetorial de características.
* **Adequação ao Problema:**
  1. **Princípio da Margem Máxima:** Proporciona capacidade de generalização elevada em conjuntos de dados textuais onde o número de variáveis ($p$) é comparável ou superior ao número de observações ($n$).
  2. **Robustez a Outliers e Textos com Variação de Estilo:** Como a fronteira de decisão é delimitada exclusivamente pelos vetores de suporte mais críticos, o modelo é resiliente a variações de extensão ou pontuação presentes nas mensagens dos usuários.
  3. **Baixo Custo Computacional de Inferência:** O produto interno entre o vetor de entrada e os vetores de suporte lineares possui complexidade $\mathcal{O}(d)$, garantindo tempos de resposta na escala de milissegundos na API em produção.

---

## 2. Estratégia de Representação Textual: `CountVectorizer`

Para converter os textos brutos das solicitações (`Ticket Description` combinado ou não ao `Ticket Subject`) em representações numéricas computáveis pelos algoritmos de aprendizado supervisionado, adota-se a técnica **`CountVectorizer`** (modelo *Bag-of-Words*).

### 2.1. Definição da Técnica

O `CountVectorizer` realiza a tokenização do corpus, constrói um vocabulário de termos únicos $V$ e converte cada documento $d_i$ em um vetor esparso $\mathbf{x}_i \in \mathbb{R}^{|V|}$, onde cada dimensão representa a frequência absoluta de ocorrência do token correspondente:
$$\mathbf{x}_{i,j} = \text{contagem do termo } j \text{ no documento } i$$

### 2.2. Justificativa da Escolha

1. **Alinhamento com as Evidências da Análise Exploratória (EDA):** A análise univariada e os testes formais de hipótese (Mann-Whitney U com $p > 0.05$) comprovaram que métricas estruturais (como a extensão do texto em caracteres ou palavras) não diferenciam as intenções dos tickets. A discriminação reside estritamente na presença de termos-chave temáticos (ex.: *refund*, *billing*, *error*, *hardware*, *cancel*). O `CountVectorizer` captura diretamente essa frequência de unigramas e bigramas.
2. **Linha de Base Sólida (*Strong Baseline*):** Em problemas de classificação de intenções com vocabulário de domínio fechado (suporte técnico e transacional), representações de contagem aliadas a regressores lineares frequentemente atingem desempenho equivalente a arquiteturas neurais mais complexas, com fração do custo computacional.
3. **Simplicidade de Pipeline e Menor Latência:** A geração de matrizes de contagem dispensa o cálculo de inversão de frequências de documentos (*IDF*) ou inferências de redes de embeddings, minimizando o tempo de pré-processamento nos endpoints síncronos da API.
4. **Configuração Otimizada de Parâmetros:**
   * **`ngram_range=(1, 2)`:** Permite capturar unigramas e pares de termos contíguos (bigramas como *refund request*, *system crash*, *credit card*).
   * **`stop_words='english'`:** Remove termos gramaticais de alta frequência sem conteúdo semântico específico.
   * **`min_df=3` e `max_df=0.85`:** Elimina ruídos de digitação pontuais e remove palavras excessivamente genéricas presentes em quase todos os chamados.

---

## 3. Alvo Autorizado para Testes Adversariais (TP4 / TP5)

Para a condução das atividades de testes de robustez, ataques adversariais de evasão e testes de intrusão (*pentest*) dinâmico planejados para as etapas subsequentes, delimita-se o ambiente alvo e o escopo de autorização:

### 3.1. Identificação do Alvo

* **Ambiente de Homologação / Staging Local:**
  * **URL Base Autorizada:** `http://127.0.0.1:8000` (ou `http://localhost:8000`)
  * **Endereço de Rede para Testes em Contêiner:** `http://host.docker.internal:8000`
* **Especificação OpenAPI / Swagger:** `http://127.0.0.1:8000/openapi.json`
* **Documentação Interativa:** `http://127.0.0.1:8000/docs`

### 3.2. Endpoints no Escopo de Testes Adversariais

| Endpoint | Método | Descrição | Aspectos de segurança avaliados |
|---|---|---|---|
| `/auth/token` | POST | Autenticação e emissão de JWT | Robustez da autenticação, proteção de credenciais e limitação de requisições |
| `/predict` | POST | Classificação por regras e persistência | Validação de entradas, autorização, integridade dos dados e controle de acesso |
| `/classify` | POST | Inferência mediante pipeline de Machine Learning | Robustez adversarial do classificador, validação textual, autenticação e disponibilidade da inferência |

Os testes deverão ser realizados exclusivamente no ambiente autorizado de desenvolvimento ou homologação.

### 3.3. Parâmetros de Autorização e Salvaguardas

* Os testes devem ser realizados estritamente na base de dados de homologação ou réplica de testes, sem conexão com ambientes produtivos ou serviços externos pagos.
* Fica autorizada a execução de scanners dinâmicos (OWASP ZAP), frameworks de ataques adversariais para texto (ex.: TextAttack / Adversarial Robustness Toolbox) e ferramentas de injeção de carga controlada (cURL / Postman / Locust).

## 4. Aplicação da Tríade CIA à Arquitetura do Sistema

A arquitetura da API Customer Support AI foi analisada considerando os princípios de Confidencialidade, Integridade e Disponibilidade, identificando os mecanismos de segurança presentes na implementação e os requisitos complementares de proteção.

### 4.1. Confidencialidade (Confidentiality)

A confidencialidade tem como objetivo impedir o acesso e a divulgação não autorizada de informações.

Na implementação atual, esse princípio está associado aos seguintes mecanismos:

- Autenticação baseada em credenciais e emissão de tokens JWT.
- Verificação das senhas mediante comparação com hashes armazenados.
- Utilização de uma dependência de autenticação no endpoint de predição.
- Mensagens genéricas de erro para credenciais inválidas.
- Configuração de uma lista de origens permitidas pelo CORS.
- Associação dos registros de predição ao usuário autenticado.

Como requisitos complementares, recomenda-se proteger as chaves de assinatura dos tokens, restringir o acesso ao arquivo SQLite, evitar a exposição de informações sensíveis em logs e utilizar HTTPS em ambientes publicados.

A configuração CORS não substitui a autenticação e a autorização, pois atua principalmente sobre as restrições de acesso realizadas por navegadores.

### 4.2. Integridade (Integrity)

A integridade busca preservar a consistência dos dados e impedir modificações não autorizadas.

Os mecanismos identificados na implementação incluem:

- Utilização de modelos Pydantic para validação das requisições e respostas.
- Dependência de autenticação JWT no endpoint de predição.
- Consultas estruturadas por meio do ORM SQLModel.
- Atribuição explícita dos campos durante a criação dos registros de predição, reduzindo riscos de Mass Assignment.
- Definição do `owner_id` com base no usuário autenticado, em vez de aceitar esse identificador diretamente do cliente.
- Utilização de chaves primárias e declaração de chave estrangeira entre usuários e predições.
- Persistência das alterações mediante transações no banco de dados.

A integridade da classificação também depende da preservação das regras utilizadas pelo classificador provisório.

A consistência dos dados não garante a precisão semântica das intenções previstas, que constitui um aspecto distinto da avaliação do classificador.

### 4.3. Disponibilidade (Availability)

A disponibilidade tem como objetivo manter as funcionalidades acessíveis aos usuários autorizados.

Os mecanismos identificados incluem:

- Limitação de dez requisições por minuto, por endereço IP, no endpoint de autenticação.
- Tratamento de exceções relacionadas à ultrapassagem do limite de requisições.
- Criação das tabelas e inicialização dos dados necessários durante a inicialização da API.
- Gerenciamento do ciclo de vida das sessões do banco de dados.
- Registro de um router destinado ao monitoramento da aplicação, cuja implementação deverá ser avaliada separadamente.

Como requisitos complementares, recomenda-se implementar limites de tamanho das requisições, avaliar a aplicação de Rate Limiting nos endpoints de classificação, monitorar o consumo de recursos e estabelecer procedimentos de recuperação do banco de dados.

### 4.4. Matriz de Aplicação da Tríade CIA

| Componente | Confidencialidade | Integridade | Disponibilidade |
|---|---|---|---|
| E1 — Cliente / Navegador | Proteção das credenciais e tokens | Envio consistente dos dados | Acesso aos serviços da API |
| Comunicação Cliente–API | HTTPS proposto | Proteção contra adulteração em trânsito mediante TLS, proposta | Tratamento de falhas de comunicação |
| P1 — FastAPI | Controle de exposição e política CORS | Validação por modelos Pydantic | Gerenciamento de requisições e tratamento de limites |
| P2 — Autenticação | Verificação de senhas por hash e mensagens genéricas | Emissão de JWT e identificação do usuário | Rate Limiting de 10 requisições por minuto, por IP |
| P3 — Predição por regras | Dependência de autenticação JWT | Atribuição explícita dos campos e vínculo com o usuário | Limitação de carga proposta |
| P4 — Classificação ML | Dependência de autenticação JWT | Preservação do pipeline e verificação de integridade proposta | Cache do modelo com `lru_cache` |
| P5 — SQLModel | Acesso aos dados intermediado pela aplicação | Consultas estruturadas e transações | Gerenciamento de sessões |
| D1 — SQLite | Armazenamento de senhas com hash e restrição de acesso proposta | Chaves, vínculos e persistência transacional | Inicialização das tabelas e backup proposto |
| D2 — Artefato Joblib | Restrição de acesso proposta | Controle de origem, versão e hash propostos | Disponibilidade do arquivo necessário à inferência |

Os mecanismos foram identificados mediante análise estática dos arquivos da implementação. Os controles não comprovados são classificados como requisitos complementares de segurança.

### 4.5. Segurança do Pipeline de Machine Learning

O endpoint `/classify` utiliza um pipeline de aprendizado de máquina previamente treinado e serializado no arquivo `models/intent_classifier_pipeline.joblib`.

O carregamento ocorre sob demanda mediante a função `joblib.load()`, enquanto o decorador `lru_cache(maxsize=1)` permite manter o pipeline em memória após o carregamento.

A aplicação da tríade CIA ao pipeline considera:

**Confidencialidade**

- Dependência de autenticação JWT para acesso ao endpoint de classificação.
- Proteção do conteúdo textual submetido pelo usuário.
- Restrição de acesso aos artefatos do modelo como requisito complementar.

**Integridade**

- Utilização do pipeline previamente treinado para realizar a inferência.
- Validação dos dados mediante modelos Pydantic.
- Preservação das classes e dos parâmetros utilizados pelo classificador.
- Verificação de hash, controle de versões e validação da origem do artefato como requisitos complementares.

**Disponibilidade**

- Reutilização do pipeline em memória mediante `lru_cache`, evitando carregamentos repetidos.
- Disponibilidade do arquivo serializado no ambiente de execução.
- Controle do consumo de recursos e tratamento de falhas no carregamento como requisitos complementares.

O carregamento de arquivos Joblib provenientes de fontes não confiáveis pode representar um risco à segurança da aplicação. Portanto, recomenda-se restringir as permissões de escrita sobre o artefato e verificar sua origem e integridade antes da implantação.

As probabilidades retornadas pelo classificador representam estimativas produzidas pelo modelo, não constituindo garantia de precisão ou de confiança calibrada.


## 5. Fronteiras de Confiança (Trust Boundaries)

As fronteiras de confiança identificam os pontos da arquitetura em que ocorre uma alteração no nível de confiança, nas permissões ou no domínio administrativo dos componentes.

### 5.1. TB01 — Cliente externo e servidor FastAPI

A principal fronteira de confiança identificada separa os consumidores externos da API do ambiente controlado de execução do servidor.

Essa fronteira é representada por uma linha tracejada no DFD.

**Origem:** Cliente, navegador ou consumidor externo da API.

**Destino:** Ambiente de execução do FastAPI.

**Dados que atravessam a fronteira:**

- Credenciais de autenticação.
- Tokens JWT.
- Texto submetido para classificação.
- Informações demográficas e operacionais dos chamados.
- Intenção prevista.
- Escore de confiança.
- Respostas e mensagens de erro.

**Principais riscos:**

- Acesso não autorizado.
- Manipulação de requisições.
- Utilização de credenciais ou tokens inválidos.
- Entradas incompatíveis com os modelos esperados.
- Exposição de dados sensíveis.
- Abuso de recursos computacionais.

**Mecanismos identificados:**

- Autenticação baseada em credenciais e tokens JWT.
- Dependência de autenticação no endpoint de predição.
- Validação das entradas com Pydantic.
- Rate Limiting no endpoint de autenticação.
- CORS com lista de origens permitidas.
- Registro de middleware de cabeçalhos de segurança.

A autenticação do cliente não torna automaticamente confiáveis os dados enviados. Todas as entradas devem continuar sujeitas às regras de validação e autorização da aplicação.

### 5.2. Separação lógica da camada de persistência

A aplicação utiliza uma camada de persistência implementada com SQLModel e SQLite, responsável pelo armazenamento de usuários e registros de predição.

Os dados acessados nessa camada incluem:

- Identificadores dos usuários.
- Nomes de usuário.
- Hashes de senhas.
- Perfis de acesso.
- Textos submetidos para classificação.
- Informações demográficas e operacionais.
- Intenções previstas e escores de confiança.

Os principais riscos incluem consultas indevidas, adulteração de registros, acesso não autorizado ao arquivo SQLite e associação incorreta entre usuários e predições.

A implementação utiliza consultas estruturadas por meio do ORM, gerenciamento de sessões, atribuição explícita dos campos persistidos e associação do registro ao usuário autenticado.

Como o SQLite opera localmente e não foi comprovada a existência de um domínio administrativo ou de permissões distinto entre a aplicação e o banco, essa camada é representada como uma separação lógica interna, e não como uma segunda fronteira de confiança efetivamente estabelecida.

### 5.3. Fronteira de confiança adicional proposta

Uma segunda fronteira, denominada TB02, poderá ser estabelecida mediante isolamento da camada de persistência em um domínio com permissões próprias e acesso restrito.

Essa proposta envolveria:

- Separação das identidades de execução.
- Restrição de permissões sobre os dados armazenados.
- Controle de acesso à infraestrutura de persistência.
- Monitoramento de operações de leitura e escrita.
- Mecanismos de recuperação dos dados.

A TB02 constitui uma melhoria arquitetural proposta e não representa um mecanismo de isolamento já comprovado na implementação atual.

### 5.4. Separação lógica entre a API e os artefatos de Machine Learning

O endpoint `/classify` realiza o carregamento do pipeline treinado a partir de um arquivo Joblib localizado no repositório da aplicação.

Essa comunicação representa uma separação lógica entre o processo de inferência e o armazenamento do artefato.

Os principais riscos associados incluem:

- Substituição não autorizada do pipeline.
- Adulteração dos parâmetros do modelo.
- Carregamento de arquivos serializados maliciosos.
- Indisponibilidade do arquivo.
- Incompatibilidade entre versões do modelo e das bibliotecas utilizadas.

Como não foi identificada uma separação efetiva de identidades, permissões ou domínios administrativos entre a API e o armazenamento do modelo, esse fluxo não é classificado como uma fronteira de confiança independente na arquitetura atual.

Uma fronteira de confiança adicional poderá ser estabelecida entre o ambiente de treinamento e o ambiente de implantação mediante um processo controlado de publicação, verificação de integridade e autorização dos artefatos utilizados em produção.



## 6. Diagrama de Fluxo de Dados (DFD)

O Diagrama de Fluxo de Dados representa os componentes e os fluxos de informações identificados na implementação da API Customer Support AI.

### 6.1. Diagrama da arquitetura

![DFD - Arquitetura da API Customer Support AI](./dfd_arquitetura_api.png)

### 6.2. Componentes

| ID | Componente | Tipo | Responsabilidade |
|---|---|---|---|
| E1 | Cliente / Navegador | Entidade externa | Enviar requisições e receber respostas |
| P1 | FastAPI | Processo | Receber, validar e encaminhar requisições |
| P2 | Autenticação | Processo | Consultar usuários, verificar credenciais e emitir JWT |
| P3 | Predição por regras | Processo | Classificar intenções mediante palavras-chave e persistir resultados |
| P4 | Classificação ML | Processo | Utilizar o pipeline treinado para estimar probabilidades e classificar intenções |
| P5 | SQLModel | Processo | Gerenciar sessões, consultas e transações |
| D1 | SQLite | Armazenamento | Persistir usuários e registros de predição |
| D2 | Pipeline Joblib | Armazenamento | Disponibilizar o modelo treinado para inferência |

### 6.3. Fluxos de dados

| ID | Origem | Destino | Dados transportados |
|---|---|---|---|
| F01 | Cliente | FastAPI / Autenticação | Credenciais OAuth2 |
| F02 | Autenticação / FastAPI | Cliente | Token JWT |
| F03 | Cliente | FastAPI / Predição | JWT, texto e informações do chamado |
| F04 | Predição / FastAPI | Cliente | Texto original, intenção e confiança |
| F05 | Cliente | FastAPI / Classificação ML | JWT e texto para classificação |
| F06 | Classificação ML / FastAPI | Cliente | Intenção prevista e probabilidade estimada |
| F07 | Autenticação | SQLModel | Consulta por nome de usuário |
| F08 | SQLModel | Autenticação | Usuário, hash da senha e role |
| F09 | Predição | SQLModel | Consulta do usuário autenticado |
| F10 | SQLModel | Predição | Dados do usuário |
| F11 | Predição | SQLModel / SQLite | Registro da predição associado ao usuário |
| F12 | Artefato Joblib | Classificação ML | Pipeline treinado |

Os fluxos F01 a F06 atravessam a fronteira de confiança TB01, representando a comunicação entre o cliente externo e a aplicação.

Os demais fluxos ocorrem internamente no ambiente de execução do servidor.

### 6.4. Estrutura de persistência

O banco de dados utiliza dois modelos identificados na implementação analisada:

- `User`: armazenamento de usuários, hashes de senhas e perfis de acesso.
- `PredictionRecord`: armazenamento dos dados submetidos para classificação, resultados das predições e vínculo com o usuário responsável.

A camada de persistência é inicializada durante o ciclo de inicialização da API.

### 6.5. Motor de classificação

A aplicação disponibiliza dois mecanismos distintos de classificação de intenções:

**Classificação baseada em regras — `/predict`**

O endpoint utiliza um classificador provisório baseado em regras e palavras-chave, alinhado às categorias de intenção identificadas durante a análise exploratória dos dados.

Os escores de confiança são definidos pelas regras da implementação, não correspondendo a probabilidades calculadas por um modelo de aprendizado de máquina.

Os resultados são persistidos no banco de dados SQLite e associados ao usuário autenticado.

**Classificação baseada em Machine Learning — `/classify`**

O endpoint utiliza o pipeline de aprendizado de máquina previamente treinado, armazenado no arquivo `models/intent_classifier_pipeline.joblib`.

O pipeline é carregado mediante `joblib.load()` e mantido em memória por meio de `lru_cache(maxsize=1)`.

A classificação é realizada utilizando o método `predict_proba()`, retornando a intenção correspondente à maior probabilidade estimada pelo modelo.

Diferentemente do endpoint `/predict`, não foram identificadas operações diretas de persistência dos resultados no endpoint `/classify`.

Ambos os endpoints utilizam modelos Pydantic e dependências de autenticação JWT.

### 6.6. Delimitação da arquitetura

O diagrama representa os principais fluxos de autenticação, classificação por regras, classificação por Machine Learning e persistência confirmados mediante análise estática dos arquivos da implementação da API Customer Support AI, versão 2.0.0.

Não são representadas tabelas de chamados ou outras estruturas de armazenamento cuja existência não tenha sido identificada nos modelos analisados.

A representação do banco de dados está fundamentada na versão atual da aplicação, que realiza consultas de usuários, criação de tabelas e persistência das predições.

A representação do pipeline de Machine Learning está fundamentada na implementação do endpoint `/classify`, responsável pelo carregamento do modelo serializado e pela inferência das intenções.

O dataset original utilizado na análise exploratória e no treinamento não integra diretamente o fluxo de inferência representado neste diagrama.

Os controles de segurança não comprovados pela implementação são identificados como requisitos complementares ou propostas de melhoria.

O escopo deste DFD está restrito aos fluxos analisados de autenticação, predição, classificação e persistência.