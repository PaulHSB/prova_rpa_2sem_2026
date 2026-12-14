import csv
import time
from pathlib import Path
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from config import settings
from modules.logger import obter_logger
from modules.lote import normalizar_valor

logger = obter_logger("robo.catalogo")

COLUNAS_CATALOGO: list[str] = [
    "sku",
    "nome",
    "fornecedor",
    "preco",
    "em_promocao",
]


def montar_user_agent() -> str:
    if settings.RA_ALUNO:
        return f"ContaFacilBot/1.0 (RA {settings.RA_ALUNO})"
    return "ContaFacilBot/1.0"


def limpar_texto(texto: str) -> str:
    return " ".join(texto.split())


def ler_robots(url_catalogo: str, headers: dict[str, str]) -> RobotFileParser:
    url_robots = urljoin(url_catalogo, "/robots.txt")
    rp = RobotFileParser()
    rp.set_url(url_robots)

    resp = requests.get(
        url_robots, headers=headers, timeout=settings.TIMEOUT_SEGUNDOS
    )
    if resp.status_code != 200:
        raise RuntimeError(
            f"Falha ao ler robots.txt ({url_robots}): status {resp.status_code}"
        )

    rp.parse(resp.text.splitlines())
    logger.info("robots.txt lido com sucesso de %s.", url_robots)
    return rp


def extrair_produtos_da_pagina(html: str) -> tuple[list[dict[str, str]], str | None]:
    soup = BeautifulSoup(html, "html.parser")
    produtos: list[dict[str, str]] = []

    cards = soup.select("article.produto-card")
    for card in cards:
        el_sku = card.select_one(".sku")
        el_nome = card.select_one(".produto-nome")
        el_fornecedor = card.select_one(".fornecedor")
        el_promo = card.select_one(".preco--promocional")
        el_regular = card.select_one(".preco--regular")

        sku = limpar_texto(el_sku.get_text()) if el_sku else ""
        nome = limpar_texto(el_nome.get_text()) if el_nome else ""
        fornecedor = limpar_texto(el_fornecedor.get_text()) if el_fornecedor else ""

        if el_promo is not None:
            preco_bruto = el_promo.get_text()
            em_promocao = "sim"
        else:
            preco_bruto = el_regular.get_text() if el_regular else ""
            em_promocao = "nao"

        valor_num = normalizar_valor(preco_bruto)
        preco_formatado = f"{valor_num:.2f}" if valor_num is not None else ""

        produtos.append(
            {
                "sku": sku,
                "nome": nome,
                "fornecedor": fornecedor,
                "preco": preco_formatado,
                "em_promocao": em_promocao,
            }
        )

    link_proxima = soup.select_one("a.proxima")
    proximo_href = link_proxima.get("href") if link_proxima else None
    return produtos, str(proximo_href) if proximo_href else None


def salvar_catalogo(produtos: list[dict[str, str]], caminho_saida: Path) -> None:
    ordenados = sorted(produtos, key=lambda item: item["sku"])
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho_saida, mode="w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(
            arquivo, fieldnames=COLUNAS_CATALOGO, delimiter=","
        )
        escritor.writeheader()
        escritor.writerows(ordenados)
    logger.info(
        "Catalogo salvo em %s (%d produtos).", caminho_saida, len(ordenados)
    )


def executar_catalogo() -> list[dict[str, str]]:
    user_agent = montar_user_agent()
    headers = {"User-Agent": user_agent}

    rp = ler_robots(settings.URL_CATALOGO, headers)
    crawl_delay = rp.crawl_delay(user_agent)
    espera = float(crawl_delay) if crawl_delay is not None else 0.0
    logger.info("Crawl-delay configurado pelo robots.txt: %.1f s.", espera)

    produtos: list[dict[str, str]] = []
    visitadas: set[str] = set()
    url_atual: str | None = settings.URL_CATALOGO
    primeira_requisicao = True

    while url_atual:
        if url_atual in visitadas:
            break
        visitadas.add(url_atual)

        if not rp.can_fetch(user_agent, url_atual):
            logger.warning(
                "Acesso proibido pelo robots.txt para %s. Pulando.", url_atual
            )
            break

        if not primeira_requisicao and espera > 0:
            time.sleep(espera)
        primeira_requisicao = False

        resp = requests.get(
            url_atual, headers=headers, timeout=settings.TIMEOUT_SEGUNDOS
        )
        if resp.status_code != 200:
            logger.error(
                "Status inesperado ao acessar %s: HTTP %d.",
                url_atual,
                resp.status_code,
            )
            raise RuntimeError(
                f"Falha ao acessar {url_atual}: status HTTP {resp.status_code}"
            )

        itens_pagina, proximo_href = extrair_produtos_da_pagina(resp.text)
        produtos.extend(itens_pagina)
        logger.info(
            "Pagina %s raspada (%d produtos).", url_atual, len(itens_pagina)
        )

        url_atual = urljoin(url_atual, proximo_href) if proximo_href else None

    salvar_catalogo(produtos, settings.SAIDA_DIR / "catalogo.csv")
    return produtos
