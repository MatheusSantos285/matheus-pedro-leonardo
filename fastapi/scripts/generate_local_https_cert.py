"""Gera certificado TLS autoassinado para desenvolvimento local (HTTPS via Uvicorn).

Correção Finding ZAP High — credenciais transmitidas por HTTP: permite rodar a API
em https://127.0.0.1:8000 sem depender de openssl instalado no sistema.

Uso (a partir de fastapi/):
    python scripts/generate_local_https_cert.py
    uvicorn main:app --reload --ssl-keyfile certs/key.pem --ssl-certfile certs/cert.pem

Os arquivos gerados em fastapi/certs/ são de teste local e estão no .gitignore.
"""
import ipaddress
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

CERTS_DIR = Path(__file__).resolve().parents[1] / "certs"
KEY_PATH = CERTS_DIR / "key.pem"
CERT_PATH = CERTS_DIR / "cert.pem"


def generate_self_signed_cert(force: bool = False) -> tuple[Path, Path]:
    """Gera key.pem/cert.pem válidos para localhost e 127.0.0.1 (SAN)."""
    if KEY_PATH.exists() and CERT_PATH.exists() and not force:
        print(f"Certificado já existe em {CERTS_DIR} (use --force para regenerar).")
        return KEY_PATH, CERT_PATH

    CERTS_DIR.mkdir(parents=True, exist_ok=True)

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name(
        [x509.NameAttribute(NameOID.COMMON_NAME, "localhost")]
    )

    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=365))
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.DNSName("localhost"),
                    x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
                ]
            ),
            critical=False,
        )
        .add_extension(
            x509.BasicConstraints(ca=True, path_length=None), critical=True
        )
        .sign(key, hashes.SHA256())
    )

    KEY_PATH.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )
    CERT_PATH.write_bytes(cert.public_bytes(serialization.Encoding.PEM))

    print(f"Certificado gerado:\n  key:  {KEY_PATH}\n  cert: {CERT_PATH}")
    return KEY_PATH, CERT_PATH


if __name__ == "__main__":
    import sys

    generate_self_signed_cert(force="--force" in sys.argv)
