import json
from pathlib import Path
from typing import Any

from config import settings
from modules.logger import obter_logger

logger = obter_logger("robo.estado")


def caminho_estado() -> Path:
    return settings.ESTADO_DIR / "estado.json"


def carregar_estado() -> dict[str, dict[str, Any]]:
    """Carrega Robo/estado/estado.json ou devolve estrutura vazia se nao existir."""
    caminho = caminho_estado()
    padrao: dict[str, dict[str, Any]] = {"erp": {}, "portal": {}}
    if not caminho.exists():
        return padrao

    try:
        with open(caminho, mode="r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
        if not isinstance(dados, dict):
            return padrao
        dados.setdefault("erp", {})
        dados.setdefault("portal", {})
        return dados
    except (OSError, json.JSONDecodeError) as exc:
        logger.error("Erro ao ler estado em %s: %s", caminho, exc)
        return padrao


def salvar_estado(estado: dict[str, dict[str, Any]]) -> None:
    """Grava o estado atual em Robo/estado/estado.json."""
    caminho = caminho_estado()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, mode="w", encoding="utf-8") as arquivo:
        json.dump(estado, arquivo, ensure_ascii=False, indent=2)


def limpar_estado() -> None:
    """Apaga Robo/estado/estado.json se ele existir."""
    caminho = caminho_estado()
    if caminho.exists():
        caminho.unlink()
        logger.info("Arquivo de estado apagado: %s", caminho)
