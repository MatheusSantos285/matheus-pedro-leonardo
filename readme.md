#  Projeto de Bloco: Agentes de IA e Desenvolvimento Seguro de APIs

Este projeto consiste em uma solução ponta a ponta para um sistema agêntico de suporte ao cliente, integrando **Análise Exploratória de Dados (EDA)** e uma **API RESTful desenvolvida em FastAPI**. A aplicação foi projetada seguindo rigorosas práticas de **Desenvolvimento Seguro (AppSec)** e recomendações do **OWASP Top 10**, com persistência relacional em **SQLite/SQLModel**, autenticação **JWT**, controle de acesso baseado em propriedade (**ownership/BOLA**), **hardening de cabeçalhos HTTP**, **CORS estrito** e **rate limiting**.

---

## Estrutura do Repositório

```text
.
├── README.md                 # Documentação principal com instruções e arquitetura
├── pytest.ini                  # Configuração do pytest (pythonpath = fastapi)
├── data/
│   └── customer_support_tickets.csv # Dataset oficial do Customer Support Ticket
├── eda/
│   └── eda_pb.ipynb    # Notebook Jupyter com a Análise Exploratória de Dados
├── fastapi/
│   ├── config/               # Configurações centralizadas (BaseSettings e SlowAPI)
│   ├── database/             # Conexão e sessão do banco de dados SQLite
│   ├── models/               # Modelos Pydantic (DTOs) e SQLModel (DAOs)
│   ├── routes/               # Roteadores modulares (/health, /auth, /predict, /predictions/{id})
│   ├── security/             # Autenticação JWT, credenciais centralizadas e Middlewares
│   ├── static/swagger-ui/    # Assets locais do Swagger UI (sem CDN, CSP self)
│   ├── scripts/              # Utilitários (ex.: geração de certificado HTTPS local)
│   ├── certs/                # Certificados TLS locais gerados (não versionados)
│   ├── main.py               # Ponto de entrada da aplicação FastAPI
│   ├── sqlite_database.py    # Criação e população do banco via sqlite3 puro
│   ├── database.db           # Banco de dados SQLite populado
│   └── requirements.txt      # Dependências do projeto Python
├── tests/
│   ├── conftest.py           # Fixtures (SQLite em memória, tokens JWT, reset do SlowAPI)
│   ├── test_auth.py          # Testes de autenticação JWT, headers e Rate Limiting (429)
│   └── test_predict.py       # Testes de /predict e /predictions/{id} (BOLA, Mass Assignment e autorização)
└── zap/
    ├── scan_passivo_zap.md   # Análise técnica dos achados do scan passivo OWASP ZAP
    └── owasp_zap_report.html # Relatório bruto exportado pelo OWASP ZAP
```

---

##  Pré-requisitos e Instalação

### 1. Clonar o Repositório e Acessar o Diretório

```bash
git clone <https://github.com/MatheusSantos285/matheus-pedro-leonardo.git>
cd <matheus-pedro-leonardo>
```

### 2. Criar e Ativar o Ambiente Virtual

- **Linux / macOS:**

  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  ```

- **Windows (PowerShell):**

  ```powershell
  python -m venv .venv
  \.venv\Scripts\Activate.ps1
  ```

### 3. Instalar as Dependências

As dependências ficam em `fastapi/requirements.txt`; instale **a partir do diretório `fastapi/`**:

```bash
cd fastapi
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configurar as Variáveis de Ambiente (`.env`)

Crie o arquivo `fastapi/.env` (não versionado) com as variáveis obrigatórias lidas de forma centralizada por `fastapi/security/config.py`:

```env
ADMIN_USERNAME=admin
ADMIN_PASSWORD=admin
SECRET_KEY=<chave-aleatoria-com-pelo-menos-32-caracteres>
```

> As credenciais administrativas usadas pela API e pelo script de seed são lidas exclusivamente de `security.config`, que carrega `fastapi/.env` independentemente do diretório de execução.

---

##  Criação e População do Banco de Dados

O banco `fastapi/database.db` é criado e populado por `fastapi/sqlite_database.py` utilizando **`sqlite3` puro** (`CREATE TABLE IF NOT EXISTS` e `INSERT` parametrizados), com o mesmo schema esperado pelos modelos SQLModel da API (`user` e `predictionrecord`, incluindo `owner_id` como chave estrangeira e índice).

Para criar/popular o banco com os usuários `admin` e `analyst_01` e predições de proprietários diferentes (`owner_id`), execute **de dentro de `fastapi/`**:

```bash
cd fastapi
python sqlite_database.py
```

O script é idempotente (pode ser reexecutado sem duplicar dados).

> **Nota:** A aplicação também executa `seed_database()` no `lifespan` (`main.py`) ao iniciar, garantindo que o banco seja criado/populado caso ainda não exista.

---

## Execução da API FastAPI

O servidor deve ser iniciado **a partir do diretório `fastapi/`** (onde ficam `.env` e `database.db`):

```bash
cd fastapi
uvicorn main:app --reload
```

A API estará acessível em:

- **Base URL:** `http://127.0.0.1:8000`
- **Documentação Interativa (Swagger UI local):** `http://127.0.0.1:8000/docs` (assets servidos de `/static/swagger-ui`, sem CDN externa)

### Execução local com HTTPS (recomendado para auditoria OWASP ZAP)

Para corrigir o Finding **High** do ZAP (*Transmissão de credenciais por HTTP*), suba a API com TLS local usando um certificado autoassinado para `localhost`/`127.0.0.1`.

Com o script incluso no projeto (usa `cryptography`, já instalado via `requirements.txt`), a partir de `fastapi/`:

```powershell
cd fastapi
python scripts/generate_local_https_cert.py
uvicorn main:app --reload --ssl-keyfile certs/key.pem --ssl-certfile certs/cert.pem
```

Alternativa com OpenSSL (Linux/macOS/Git Bash), também a partir de `fastapi/`:

```bash
mkdir -p certs
openssl req -x509 -newkey rsa:2048 -nodes \
  -keyout certs/key.pem -out certs/cert.pem -days 365 \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
uvicorn main:app --reload --ssl-keyfile certs/key.pem --ssl-certfile certs/cert.pem
```

A API ficará em **`https://127.0.0.1:8000`** e o Swagger UI em **`https://127.0.0.1:8000/docs`**. Os arquivos em `fastapi/certs/` são de teste local e estão no `.gitignore` (nunca versione chaves privadas). Para o navegador, aceite o aviso de certificado autoassinado; no OWASP ZAP, importe `certs/cert.pem` como confiável ou configure para aceitar o certificado do alvo.

---

## Contrato da Rota `POST /predict`

- **Autenticação:** obrigatória via cabeçalho `Authorization: Bearer <access_token>` (obtido em `POST /auth/token`).
- **Content-Type:** `application/json`.
- **Validação:** Pydantic com `extra="forbid"` — campos adicionais desconhecidos são rejeitados com `422 Unprocessable Entity`.

### Campos do corpo da requisição (`PredictRequest`)

| Campo | Tipo | Obrigatório | Regra / Valores permitidos |
| :--- | :--- | :---: | :--- |
| `text` | string | Sim | Texto da solicitação do cliente, entre **10 e 1000 caracteres** |
| `customer_age` | inteiro | Sim | Idade do cliente entre **18 e 70 anos** |
| `customer_gender` | string (enum) | Sim | `Male` ou `Female` |
| `ticket_priority` | string (enum) | Sim | `Low`, `Medium`, `High` ou `Critical` |
| `ticket_channel` | string (enum) | Sim | `Email`, `Chat`, `Phone` ou `Social media` |
| `product_purchased` | string (enum) | Sim | `Canon EOS`, `GoPro Hero`, `Nest Thermostat`, `Amazon Echo` ou `iPhone` |

### Exemplo completo de requisição

```http
POST https://127.0.0.1:8000/predict
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "text": "Minha câmera Canon EOS não está ligando, preciso de ajuda com o suporte técnico.",
  "customer_age": 32,
  "customer_gender": "Female",
  "ticket_priority": "High",
  "ticket_channel": "Chat",
  "product_purchased": "Canon EOS"
}
```

### Exemplo de resposta de sucesso (`200 OK` — `PredictResponse`)

```json
{
  "input_text": "Minha câmera Canon EOS não está ligando, preciso de ajuda com o suporte técnico.",
  "predicted_intent": "Technical issue",
  "confidence": 0.97
}
```

- **`401 Unauthorized`:** token ausente, inválido ou expirado.
- **`422 Unprocessable Entity`:** campo ausente/fora dos limites/fora dos Enums ou presença de campo extra (ex.: `owner_id` ou `confidence` injetados no payload).

---

## Execução dos Testes Automatizados (Pytest)

A suíte de testes utiliza um banco SQLite isolado em memória (`sqlite://`) para garantir que os testes sejam reproduzíveis e não afetem o banco de desenvolvimento.

Os testes cobrem obrigatoriamente:

1. **Tentativa de acesso sem token JWT** (Retorna `HTTP 401 Unauthorized`).
2. **Acesso e isolamento de recursos por propriedade / BOLA** (Garante vinculação via `owner_id` no `POST /predict` e bloqueio de leitura cruzada no `GET /predictions/{prediction_id}`).
3. **Envio de campos extras não mapeados no payload** (Bloqueado com `HTTP 422 Unprocessable Entity` via `extra="forbid"` do Pydantic).
4. **Proteção contra ataques de força bruta no login** (As 10 requisições dentro da cota não retornam `429`; a 11ª retorna `HTTP 429 Too Many Requests`). O contador do SlowAPI é resetado entre os testes por uma fixture autouse.

Para rodar todos os testes, a partir da **raiz do repositório** (o `pytest.ini` adiciona `fastapi/` ao `sys.path`):

```bash
pytest tests/ -v
```

---

## Destaques de Segurança e Controles OWASP Top 10

- **Autenticação JWT (`/auth/token`):** Emissão de tokens Bearer com senhas armazenadas em hash criptográfico (`bcrypt`).
- **Rate Limiting (`SlowAPI`):** Limite estrito de **10 requisições/minuto** no endpoint de autenticação para mitigar Brute Force.
- **Validação Estrita na Borda (Pydantic):** Uso de Enums e `model_config = ConfigDict(extra="forbid")` para anular ataques de *Mass Assignment* (OWASP A08).
- **Controle de Acesso em Nível de Objeto (BOLA / OWASP API1:2023):** O `owner_id` de cada registro é extraído diretamente da identidade do token JWT autenticado, prevenindo adulteração de IDs por parte do cliente. Na consulta `GET /predictions/{prediction_id}`, o registro só é retornado se `owner_id` corresponder ao usuário do token; acessos cruzados recebem `404 Not Found` (resposta genérica que não revela a existência do ID).
- **Prevenção de SQL Injection (OWASP A05):** Consultas 100% parametrizadas através da interface ORM do SQLModel.
- **Hardening de Cabeçalhos HTTP:** Middleware injetando `Strict-Transport-Security` (HSTS), `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff` e `Content-Security-Policy` completa (`default-src 'self'; frame-ancestors 'none'; form-action 'self'`).
- **Política CORS Restritiva:** Configuração de allowlist explícita de origens permitidas, eliminando a permissividade de wildcard (`*`).
- **Swagger UI Self-Hosted:** `/docs` serve JS/CSS/favicon localmente de `/static/swagger-ui` (sem CDN e sem scripts inline), eliminando o finding de SRI ausente e funcionando sob CSP estrita.
- **HTTPS Local para Auditoria:** Suporte a Uvicorn com TLS (`--ssl-keyfile/--ssl-certfile`) e script de certificado autoassinado para `localhost`/`127.0.0.1`, mitigando a transmissão de credenciais em texto plano.
- **Auditoria OWASP ZAP:** Scan passivo executado e documentado em `zap/scan_passivo_zap.md`.
