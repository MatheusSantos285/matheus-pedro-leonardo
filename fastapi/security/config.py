# Única fonte de verdade para credenciais/configurações sensíveis:
# os valores vêm de config.settings (que carrega fastapi/.env de forma ancorada).
from config.settings import settings

ADMIN_USERNAME = settings.ADMIN_USERNAME
ADMIN_PASSWORD = settings.ADMIN_PASSWORD

SECRET_KEY = settings.SECRET_KEY
ALGORITHM = settings.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES