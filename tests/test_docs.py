from fastapi.testclient import TestClient

# ====================================================================
# TESTES DA DOCUMENTAÇÃO SWAGGER UI SELF-HOSTED (Finding ZAP - SRI/CSP)
# ====================================================================


def test_docs_usa_assets_locais_sem_cdn(client: TestClient):
    """GET /docs não pode depender de CDN externa nem de scripts inline."""
    response = client.get("/docs")

    assert response.status_code == 200
    body = response.text
    assert "cdn.jsdelivr.net" not in body
    assert "https://" not in body
    assert '<link rel="stylesheet" href="/static/swagger-ui/swagger-ui.css">' in body
    assert '<script src="/static/swagger-ui/swagger-ui-bundle.js"></script>' in body
    assert '<script src="/static/swagger-ui/swagger-initializer.js"></script>' in body
    assert "<script>" not in body  # sem script inline: compatível com CSP default-src 'self'


def test_assets_estaticos_swagger_ui_disponiveis(client: TestClient):
    """Todos os arquivos referenciados por /docs são servidos localmente."""
    for path in (
        "/static/swagger-ui/swagger-ui-bundle.js",
        "/static/swagger-ui/swagger-ui.css",
        "/static/swagger-ui/swagger-initializer.js",
        "/static/swagger-ui/favicon-32x32.png",
    ):
        response = client.get(path)
        assert response.status_code == 200, path


def test_csp_inclui_frame_ancestors_e_form_action(client: TestClient):
    """CSP completa conforme Finding ZAP Medium (diretivas sem fallback)."""
    response = client.get("/health")

    csp = response.headers.get("Content-Security-Policy", "")
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "form-action 'self'" in csp
