import os
from pathlib import Path
from dotenv import load_dotenv

#Encontra e monta o caminho até o arquivo .env
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

def _to_bool(value: str) -> bool:
    return value.strip().lower() in ("true", "1", "yes", "sim","y", "s", "verdadeiro","v")

BOT_NAME: str = os.getenv("BOT_NAME", "confaBot")
MAX_RETRIES: int = int(os.getenv("MAX_RETRIES",)) #Valor padrão a definir
TIMEOUT_SEGUNDOS: float = float(os.getenv("TIMEOUT_SEGUNDOS",))#Valor padrão a definir
MODO_PRODUCAO: bool = _to_bool(os.getenv("MODO_PRODUCAO", "False"))
PORTAL_USER: str = os.getenv("PORTAL_USER", "None")
PORTAL_SENHA: str = os.getenv("PORTAL_SENHA", "None")
URLS: str #"""A DEFINIR"""
CAMINHOS: str #"""A DEFINIR"""
LIMITE_ALCADA: float = float(os.getenv("LIMITE_ALCADA", "10000.00"))
LIMITE_MARKETING: float = float(os.getenv("LIMITE_MARKETING", "5000.00"))


#def show_configs(Tupla: tuple):