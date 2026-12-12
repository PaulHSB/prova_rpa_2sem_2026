import os
from pathlib import Path
from typing import Any
from dotenv import load_dotenv


# Raiz da pasta Robo/ e raiz do repositorio
BASE_DIR: Path = Path(__file__).resolve().parent.parent
PROJETO_DIR: Path = BASE_DIR.parent

load_dotenv(BASE_DIR / ".env")


def _get_str(name: str, default: str = "") -> str:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return value.strip()


def _get_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return int(value.strip())


def _get_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return float(value.strip())


def _get_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    normalizado = value.strip().lower()
    if normalizado in ("true", "1", "yes", "sim", "y", "s", "verdadeiro", "v"):
        return True
    if normalizado in ("false", "0", "no", "nao", "não", "n", "falso", "f"):
        return False
    return default


def _get_path(name: str, default: Path) -> Path:
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    caminho = Path(value.strip())
    return caminho if caminho.is_absolute() else (BASE_DIR / caminho).resolve()


# Identificacao e comportamento do robo
BOT_NAME: str = _get_str("BOT_NAME", "confaBot")
RA_ALUNO: str = _get_str("RA_ALUNO", "")
MAX_RETRIES: int = _get_int("MAX_RETRIES", 3)
TIMEOUT_SEGUNDOS: float = _get_float("TIMEOUT_SEGUNDOS", 10.0)
MODO_PRODUCAO: bool = _get_bool("MODO_PRODUCAO", False)

# Regras de negocio (alcadas)
LIMITE_ALCADA: float = _get_float("LIMITE_ALCADA", 10000.00)
LIMITE_MARKETING: float = _get_float("LIMITE_MARKETING", 5000.00)

# URLs dos sistemas-alvo
URL_PORTAL: str = _get_str("URL_PORTAL", "http://localhost:8000/portal/login.html")
URL_CATALOGO: str = _get_str("URL_CATALOGO", "http://localhost:8000/catalogo/")
URL_API_COTACAO: str = _get_str("URL_API_COTACAO", "http://localhost:8000/api/cotacao")
URL_API_ERP: str = _get_str("URL_API_ERP", "http://localhost:8000/api/erp/lancamentos")

# Credenciais e tokens (nunca fixados no codigo)
PORTAL_USER: str = _get_str("PORTAL_USER", "")
PORTAL_SENHA: str = _get_str("PORTAL_SENHA", "")
API_ERP_TOKEN: str = _get_str("API_ERP_TOKEN", "")

# E-mail / SMTP
SMTP_HOST: str = _get_str("SMTP_HOST", "localhost")
SMTP_PORT: int = _get_int("SMTP_PORT", 1025)
SMTP_USE_TLS: bool = _get_bool("SMTP_USE_TLS", False)
SMTP_USER: str = _get_str("SMTP_USER", "")
SMTP_SENHA: str = _get_str("SMTP_SENHA", "")
EMAIL_REMETENTE: str = _get_str("EMAIL_REMETENTE", "robo@contafacil.com.br")
EMAIL_DESTINATARIO: str = _get_str("EMAIL_DESTINATARIO", "gestor@contafacil.com.br")

# Caminhos
DADOS_DIR: Path = _get_path("DADOS_DIR", PROJETO_DIR / "dados")
SAIDA_DIR: Path = _get_path("SAIDA_DIR", BASE_DIR / "saida")
ESTADO_DIR: Path = _get_path("ESTADO_DIR", BASE_DIR / "estado")
LOGS_DIR: Path = _get_path("LOGS_DIR", SAIDA_DIR / "logs")

# Dados sensíveis que precisam ser mascarados
TERMOS_SENSIVEIS: tuple[str, ...] = ("SENHA", "PASSWORD", "TOKEN", "SECRET", "KEY", "CRED")


def eh_configuracao_sensivel(nome: str) -> bool:
    nome_upper = nome.upper()
    return any(termo in nome_upper for termo in TERMOS_SENSIVEIS)


def obter_configuracoes() -> dict[str, Any]:
    return {
        "BOT_NAME": BOT_NAME,
        "RA_ALUNO": RA_ALUNO,
        "MAX_RETRIES": MAX_RETRIES,
        "TIMEOUT_SEGUNDOS": TIMEOUT_SEGUNDOS,
        "MODO_PRODUCAO": MODO_PRODUCAO,
        "LIMITE_ALCADA": LIMITE_ALCADA,
        "LIMITE_MARKETING": LIMITE_MARKETING,
        "URL_PORTAL": URL_PORTAL,
        "URL_CATALOGO": URL_CATALOGO,
        "URL_API_COTACAO": URL_API_COTACAO,
        "URL_API_ERP": URL_API_ERP,
        "PORTAL_USER": PORTAL_USER,
        "PORTAL_SENHA": PORTAL_SENHA,
        "API_ERP_TOKEN": API_ERP_TOKEN,
        "SMTP_HOST": SMTP_HOST,
        "SMTP_PORT": SMTP_PORT,
        "SMTP_USE_TLS": SMTP_USE_TLS,
        "SMTP_USER": SMTP_USER,
        "SMTP_SENHA": SMTP_SENHA,
        "EMAIL_REMETENTE": EMAIL_REMETENTE,
        "EMAIL_DESTINATARIO": EMAIL_DESTINATARIO,
        "DADOS_DIR": DADOS_DIR,
        "SAIDA_DIR": SAIDA_DIR,
        "ESTADO_DIR": ESTADO_DIR,
        "LOGS_DIR": LOGS_DIR,
    }
