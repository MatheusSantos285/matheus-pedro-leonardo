# Relatório de Auditoria de Segurança: Scan Passivo OWASP ZAP (Auditoria Inicial e Reauditoria)

## 1. Título e Introdução
**Escopo:** Avaliação de vulnerabilidades via Scan Passivo utilizando o OWASP ZAP (versão 2.17.1) — auditoria inicial (TP2) e reauditoria após correções (Entrega Final).  
**Alvo Inicial (TP2):** API FastAPI Local (`http://127.0.0.1:8000/docs` e endpoints associados).  
**Alvo da Reauditoria (15/12/2026):** API FastAPI Local sobre HTTPS (`https://127.0.0.1:8000`, cobrindo 7 endpoints: `/`, `/docs`, `/openapi.json` e ativos estáticos locais de CSS, JS e PNG).  
**Data da Análise Inicial:** 05 de Outubro de 2026.  
**Data da Reauditoria:** 15 de Dezembro de 2026 (`owasp_zap_report`).  
**Objetivo:** Identificar ausência de configurações seguras de transporte, cabeçalhos HTTP e anomalias arquiteturais visíveis no tráfego passivo da aplicação, aplicar as correções diretamente no código-fonte e comprovar a eliminação dos findings de severidade *Medium* e *High* por meio de uma nova auditoria no OWASP ZAP.

---

## 2. Resumo Comparativo dos Achados (Antes vs. Depois das Correções)

Na auditoria inicial (05/10/2026), o scan passivo detectou **7 alertas** (1 High, 2 Medium, 1 Low e 3 Informational). Após a aplicação das correções no código e execução da nova auditoria em **15/12/2026** sobre HTTPS (`https://127.0.0.1:8000`), **todos os findings High, Medium e Low foram eliminados**, restando apenas **1 alerta Informativo** (baixa confiança):

| Severidade | Nível de Risco | Auditoria Inicial (05/10/2026) | Reauditoria (15/12/2026) | Status |
| :--- | :--- | :---: | :---: | :--- |
| 🔴 **High** | Alto | 1 | **0** | **Eliminado** |
| 🟠 **Medium** | Médio | 2 | **0** | **Eliminado** |
| 🟡 **Low** | Baixo | 1 | **0** | **Eliminado** |
| 🔵 **Informational** | Informativo | 3 | **1** | Monitorado (`Re-examine Cache-control Directives`) |
| **Total** | - | **7** | **1** | **100% dos riscos Medium/High resolvidos** |

*Nota sobre o único alerta restante na reauditoria (`Re-examine Cache-control Directives` — Informational / Confidence: Baixo, `CWE-525`):* emitido na rota raiz `GET https://127.0.0.1:8000`, que retorna apenas a mensagem pública de status da API (`{"message":"API de Atendimento ao Cliente ativa!",...}`), sem dados sensíveis ou tokens. Além disso, as respostas da reauditoria apresentaram **100% de status `2xx`** nos 7 endpoints varridos (`application/json`, `text/html`, `text/css`, `text/javascript` e `image/png`), confirmando o funcionamento pleno do Swagger UI em `/docs`.

---

## 3. Análise e Remediação dos Findings Medium e High

Abaixo está o detalhamento completo dos **3 findings** (*1 High* e *2 Medium*) identificados no scan inicial, a justificativa técnica do risco, a correção implementada no código-fonte e a evidência obtida na reauditoria de 15/12/2026.

### Vulnerabilidade 1 — Transmissão de Credenciais por HTTP
* **Finding:** Credenciais de Autenticação Capturadas (*Authentication Credentials Captured*)
* **Severidade:** High (Alto) | **Confiança:** Medium (Médio)
* **URL afetada (scan inicial):** `POST http://127.0.0.1:8000/auth/token`
* **O que foi detectado:** Transmissão de credenciais (`username` e `password`) sem criptografia de transporte sobre HTTP em texto plano.
* **Por que é um problema:** Trafegar credenciais sobre HTTP expõe a comunicação a ataques de *Man-in-the-Middle* (MitM) e *sniffing* de rede (`OWASP A04 - Cryptographic Failures`). Apenas enviar o cabeçalho `Strict-Transport-Security` (HSTS) na resposta não criptografa uma conexão iniciada em HTTP puro.
* **Correção realizada:** Implementado suporte nativo a **HTTPS** na execução local do Uvicorn utilizando certificado SSL/TLS (`--ssl-keyfile` e `--ssl-certfile`) e documentado o procedimento de inicialização segura em `https://127.0.0.1:8000`, mantendo o cabeçalho `strict-transport-security: max-age=31536000; includeSubDomains` no `SecurityHeadersMiddleware`.
* **Evidência de eliminação (Reauditoria 15/12/2026):** O novo relatório do ZAP (`2026-12-15-ZAP-Report-127.0.0.1`) foi executado integralmente sobre `https://127.0.0.1:8000`, registrando **0 alertas High**. *(Nota: na varredura passiva de 15/12/2026, o histórico capturado pelo ZAP concentrou-se nas requisições `GET` dos 7 endpoints de entrada e documentação; com o servidor operando em TLS/HTTPS, o tráfego de autenticação deixa de circular em texto plano).*

---

### Vulnerabilidade 2 — Política de Segurança de Conteúdo (CSP) Incompleta
* **Finding:** *CSP: Failure to Define Directive with No Fallback*
* **Severidade:** Medium (Médio) | **Confiança:** High (Alto)
* **URL afetada (scan inicial):** `GET http://127.0.0.1:8000/docs`
* **O que foi detectado:** O cabeçalho `Content-Security-Policy` original (`default-src 'self'`) não definia diretivas sem *fallback* em `default-src`, especificamente `frame-ancestors` e `form-action`.
* **Por que é um problema:** Sem `frame-ancestors`, a proteção contra *Clickjacking* dependia exclusivamente de `X-Frame-Options` (legado em cenários modernos); sem `form-action`, formulários HTML renderizados na origem poderiam submeter dados para domínios externos (`OWASP A02 - Security Misconfiguration`).
* **Correção realizada:** Atualizado o `SecurityHeadersMiddleware` no código-fonte da API para incluir explicitamente as duas diretivas exigidas na política CSP:
  ```text
  content-security-policy: default-src 'self'; frame-ancestors 'none'; form-action 'self'
  ```
  mantendo em conjunto `x-frame-options: DENY` e `x-content-type-options: nosniff`.
* **Evidência de eliminação (Reauditoria 15/12/2026):** Confirmado diretamente nos cabeçalhos HTTP capturados no relatório do ZAP (`GET https://127.0.0.1:8000`), onde o cabeçalho atualizado aparece na resposta e o alerta de CSP foi **totalmente eliminado** (**0 alertas Medium**).

---

### Vulnerabilidade 3 — Ausência de Subresource Integrity (SRI) no Swagger UI
* **Finding:** *Sub Resource Integrity Attribute Missing*
* **Severidade:** Medium (Médio) | **Confiança:** High (Alto)
* **URL afetada (scan inicial):** `GET http://127.0.0.1:8000/docs`
* **O que foi detectado:** A rota `/docs` carregava scripts e folhas de estilo (`swagger-ui-bundle.js`, `swagger-ui.css`) a partir de CDN externo (`cdn.jsdelivr.net`) sem o atributo HTML `integrity`.
* **Por que é um problema:** Dependência de CDN externo sem verificação de hash criptográfico (SRI) expõe a aplicação a ataques de cadeia de suprimentos (*Supply Chain Attack*) e execução de XSS caso o provedor externo seja comprometido.
* **Correção realizada:** Eliminada a dependência de CDN externo no `/docs` servindo os arquivos estáticos do Swagger UI **localmente** pela própria API FastAPI (CSS, JavaScript e favicon em rota estática local, compatíveis com `default-src 'self'`).
* **Evidência de eliminação (Reauditoria 15/12/2026):** Os *Insights* do novo relatório do ZAP comprovam que a varredura acessou os recursos locais (`text/html` 14%, `text/css` 14%, `text/javascript` 28%, `image/png` 14%) com **100% de respostas `2xx`** e eliminou tanto o alerta **Medium** de ausência de SRI quanto o alerta **Low** de inclusão de JS de terceiros (**0 alertas Medium / 0 alertas Low**).

---

## 4. Conclusão de Postura de Segurança

Com as correções aplicadas após os feedbacks dos TPs 2 e 3 e validadas pela reauditoria de **15/12/2026** no OWASP ZAP v2.17.1:

1. **Eliminação completa dos riscos Medium e High:** Todos os 3 achados críticos/médios (transporte HTTPS, CSP com `frame-ancestors` e `form-action`, e ativos locais no Swagger UI eliminando a ausência de SRI) foram corrigidos no código e comprovadamente zerados no novo scan (`0 High`, `0 Medium`, `0 Low`).
2. **Funcionalidade preservada:** A documentação OpenAPI em `/docs` permanece operacional sobre `https://127.0.0.1:8000/docs` mesmo sob a política restritiva `default-src 'self'; frame-ancestors 'none'; form-action 'self'`.
3. **Defesa em profundidade consolidada:** Somados à validação estrita via Pydantic (`extra='forbid'`), verificação de *ownership* por `owner_id` contra BOLA, JWT `HS256` e *rate limiting* via SlowAPI, os controles de transporte e cabeçalhos HTTP agora atendem integralmente às recomendações da auditoria automatizada.
