// Inicialização do Swagger UI (self-hosted).
// Mantida em arquivo externo para respeitar a CSP `default-src 'self'`
// (sem <script> inline no HTML de /docs) — correção do finding de SRI do ZAP.
window.onload = function () {
  window.ui = SwaggerUIBundle({
    url: "/openapi.json",
    dom_id: "#swagger-ui",
    deepLinking: true,
    showExtensions: true,
    showCommonExtensions: true,
    presets: [
      SwaggerUIBundle.presets.apis,
      SwaggerUIBundle.SwaggerUIStandalonePreset,
    ],
    layout: "BaseLayout",
  });
};
