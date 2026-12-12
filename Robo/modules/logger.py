import logging
import re
from logging.handlers import RotatingFileHandler

from config import settings

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(threadName)s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
MAX_BYTES = 1_048_576  # 1 MB
BACKUP_COUNT = 3

_EMAIL_REGEX = re.compile(r"([a-zA-Z0-9._%+-]+)@([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})")


def mascarar_email(email: str) -> str:
    """Mascara um endereco de e-mail para conformidade com a LGPD (ex.: j***@dominio.com)."""
    texto = email.strip()
    if "@" not in texto:
        return texto
    usuario, dominio = texto.split("@", 1)
    prefixo = usuario[:1] if usuario else ""
    return f"{prefixo}***@{dominio}"


def mascarar_emails_no_texto(texto: str) -> str:
    return _EMAIL_REGEX.sub(lambda m: mascarar_email(m.group(0)), texto)


class _FiltroLGPD(logging.Filter):

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = mascarar_emails_no_texto(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    mascarar_emails_no_texto(arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: mascarar_emails_no_texto(v) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
        return True


def obter_logger(nome: str = "robo") -> logging.Logger:
    """Configura e retorna um logger com RotatingFileHandler (1MB, 3 backups) e console."""
    logger = logging.getLogger(nome)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    logger.propagate = False

    settings.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_path = settings.LOGS_DIR / "robo.log"

    formatter = logging.Formatter(fmt=LOG_FORMAT, datefmt=DATE_FORMAT)
    filtro_lgpd = _FiltroLGPD()

    file_handler = RotatingFileHandler(
        filename=log_path,
        maxBytes=MAX_BYTES,
        backupCount=BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    file_handler.addFilter(filtro_lgpd)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(filtro_lgpd)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger
