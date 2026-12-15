from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Injeta cabeçalhos HTTP de segurança em todas as respostas (Defense in Depth).
    """
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        # Força o uso de HTTPS
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        # Previne ataques de Clickjacking impedindo renderização em iframes
        response.headers["X-Frame-Options"] = "DENY"
        # Impede que o navegador faça MIME-sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        # Correção Finding ZAP Medium (CSP: Failure to Define Directive with No Fallback):
        # `frame-ancestors 'none'` substitui/complementa o X-Frame-Options contra Clickjacking
        # e `form-action 'self'` impede envio de formulários para origens externas.
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; form-action 'self'"
        )
        return response