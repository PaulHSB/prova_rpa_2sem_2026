import asyncio
import logging
import re
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import openpyxl
import requests
from pypdf import PdfReader

from config import settings
from modules.logger import obter_logger
from modules.lote import formatar_cnpj, limpar_digitos, normalizar_data

# Evita avisos ruidosos do pypdf no console ao abrir PDFs simples
logging.getLogger("pypdf").setLevel(logging.ERROR)

logger = obter_logger("robo.faturas")

CAMPOS_OBRIGATORIOS: tuple[str, ...] = (
    "numero",
    "documento",
    "emissao",
    "vencimento",
    "valor_original",
    "email_contato",
)

COLUNAS_FATURAS: list[str] = [
    "arquivo",
    "numero",
    "documento",
    "razao_social",
    "categoria",
    "emissao",
    "vencimento",
    "moeda",
    "valor_original",
    "cotacao",
    "valor_brl",
    "email_contato",
]

COLUNAS_PENDENCIAS: list[str] = ["arquivo", "motivo"]
COLUNAS_RESUMO: list[str] = ["razao_social", "qtd_faturas", "total_brl"]
COLUNAS_ANOMALIAS: list[str] = ["arquivo", "tipo", "detalhe"]


def normalizar_valor_fatura(valor_bruto: str) -> float | None:
    if not valor_bruto:
        return None

    texto = re.sub(r"(?:R\$|USD|EUR)", "", valor_bruto, flags=re.IGNORECASE).strip()
    texto = texto.replace(" ", "")
    if not texto:
        return None

    if "," in texto and "." in texto:
        # O separador que aparece por ultimo e o decimal
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        partes = texto.split(",")
        if len(partes) == 2 and len(partes[1]) in (1, 2):
            texto = texto.replace(",", ".")
        else:
            texto = texto.replace(",", "")

    try:
        return round(float(texto), 2)
    except ValueError:
        return None


def extrair_campos_fatura(texto: str) -> dict[str, Any]:
    # Numero da fatura (ex.: NF-2026-0101)
    m_numero = re.search(r"\b(NF-\d{4}-\d{4})\b", texto, flags=re.IGNORECASE)
    numero = m_numero.group(1).upper() if m_numero else None

    # Documento: CNPJ (com ou sem mascara, 14 digitos) ou NIF estrangeiro (9 digitos)
    documento: str | None = None
    m_cnpj_mask = re.search(r"\b(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})\b", texto)
    if m_cnpj_mask:
        documento = formatar_cnpj(m_cnpj_mask.group(1))
    else:
        m_cnpj_14 = re.search(
            r"(?:CNPJ|Supplier\s+ID|Tax\s+ID|Documento)\s*:?\s*(\d{14})\b",
            texto,
            flags=re.IGNORECASE,
        )
        if m_cnpj_14:
            documento = formatar_cnpj(m_cnpj_14.group(1))
        else:
            m_nif_9 = re.search(
                r"(?:Tax\s+ID|NIF|Supplier\s+ID|Documento)\s*:?\s*(\d{9})\b",
                texto,
                flags=re.IGNORECASE,
            )
            if m_nif_9:
                documento = m_nif_9.group(1)

    # Emissao (evita confundir "Due date" com "Date")
    m_emissao = re.search(
        r"(?:Emiss[aã]o|Issue\s+date|(?<!Due\s)Date)\s*:?\s*(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})",
        texto,
        flags=re.IGNORECASE,
    )
    emissao = normalizar_data(m_emissao.group(1)) if m_emissao else None

    # Vencimento
    m_venc = re.search(
        r"(?:Vencimento|Due\s+date|Due)\s*:?\s*(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})",
        texto,
        flags=re.IGNORECASE,
    )
    vencimento = normalizar_data(m_venc.group(1)) if m_venc else None

    # Valor original (ex.: R$ 1.500,00 | Total: 2380.75 | Total: USD 1,200.00)
    m_valor = re.search(
        r"(?:VALOR\s+TOTAL|Total)\s*:?\s*(?:R\$|USD|EUR)?\s*([\d.,]+)",
        texto,
        flags=re.IGNORECASE,
    )
    if not m_valor:
        m_valor = re.search(r"R\$\s*([\d.,]+)", texto, flags=re.IGNORECASE)
    valor_original = normalizar_valor_fatura(m_valor.group(1)) if m_valor else None

    # E-mail de contato
    m_email = re.search(
        r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
        texto,
    )
    email_contato = m_email.group(0) if m_email else None

    return {
        "numero": numero,
        "documento": documento,
        "emissao": emissao,
        "vencimento": vencimento,
        "valor_original": valor_original,
        "email_contato": email_contato,
    }


def ler_texto_pdf(caminho_pdf: Path) -> str:
    leitor = PdfReader(caminho_pdf)
    if not leitor.pages:
        raise ValueError("PDF sem paginas.")
    partes = [pagina.extract_text() or "" for pagina in leitor.pages]
    texto = "\n".join(partes).strip()
    if not texto:
        raise ValueError("PDF sem texto extraivel.")
    return texto


def carregar_fornecedores(caminho_excel: Path) -> dict[str, dict[str, str]]:
    fornecedores: dict[str, dict[str, str]] = {}
    wb = None
    try:
        wb = openpyxl.load_workbook(caminho_excel, read_only=True, data_only=True)
        ws = wb.active
        linhas = ws.iter_rows(values_only=True)
        cabecalho = next(linhas, None)
        if not cabecalho:
            logger.error("Planilha de fornecedores vazia: %s", caminho_excel)
            return fornecedores

        idx = {
            str(col).strip().lower(): i
            for i, col in enumerate(cabecalho)
            if col is not None
        }
        for linha in linhas:
            doc = linha[idx["documento"]]
            if doc is None:
                continue
            chave = limpar_digitos(str(doc))
            fornecedores[chave] = {
                "razao_social": str(linha[idx["razao_social"]] or "").strip(),
                "categoria": str(linha[idx["categoria"]] or "").strip(),
                "moeda": str(linha[idx["moeda"]] or "BRL").strip().upper(),
            }
        logger.info("Cadastro de fornecedores carregado (%d itens).", len(fornecedores))
    except Exception as exc:
        logger.error("Erro ao ler fornecedores em %s: %s", caminho_excel, exc)
    finally:
        if wb is not None:
            wb.close()
        logger.info("Fim da tentativa de leitura de %s.", caminho_excel.name)

    return fornecedores


def _buscar_cotacao_sync(moeda: str) -> float:
    base = settings.URL_API_COTACAO.rstrip("/").replace("://localhost:", "://127.0.0.1:")
    url = f"{base}/{moeda}-BRL"
    resp = requests.get(url, timeout=settings.TIMEOUT_SEGUNDOS)
    if resp.status_code != 200:
        raise RuntimeError(f"Erro ao buscar cotacao {moeda}: HTTP {resp.status_code}")

    dados = resp.json()
    chave = f"{moeda}BRL"
    if chave not in dados or "bid" not in dados[chave]:
        raise ValueError(f"Resposta inesperada da API de cotacao para {moeda}.")
    return float(dados[chave]["bid"])


async def _buscar_cotacoes_async(moedas: list[str]) -> dict[str, float]:
    inicio = time.perf_counter()
    tarefas = [asyncio.to_thread(_buscar_cotacao_sync, moeda) for moeda in moedas]
    valores = await asyncio.gather(*tarefas)
    duracao = time.perf_counter() - inicio

    resultado = dict(zip(moedas, valores))
    logger.info(
        "Cotacoes %s obtidas em paralelo em %.2f s: %s",
        ", ".join(moedas),
        duracao,
        resultado,
    )
    return resultado


def buscar_cotacoes(moedas: list[str] | None = None) -> dict[str, float]:
    cotacoes: dict[str, float] = {"BRL": 1.0}
    alvo = [m.upper() for m in (moedas or ["USD", "EUR"]) if m.upper() != "BRL"]
    if alvo:
        estrangeiras = asyncio.run(_buscar_cotacoes_async(alvo))
        cotacoes.update(estrangeiras)
    return cotacoes


def detectar_anomalias(
    faturas: list[dict[str, Any]], limite_alcada: float
) -> list[dict[str, str]]:
    anomalias: list[dict[str, str]] = []
    contagem_numeros = Counter(f["numero"] for f in faturas)

    for fatura in faturas:
        arquivo = fatura["arquivo"]
        numero = fatura["numero"]

        if contagem_numeros[numero] > 1:
            anomalias.append(
                {
                    "arquivo": arquivo,
                    "tipo": "NUMERO_DUPLICADO",
                    "detalhe": f"Numero {numero} aparece em {contagem_numeros[numero]} arquivos.",
                }
            )

        dt_emissao = datetime.strptime(fatura["emissao"], "%d/%m/%Y")
        dt_vencimento = datetime.strptime(fatura["vencimento"], "%d/%m/%Y")
        if dt_vencimento < dt_emissao:
            anomalias.append(
                {
                    "arquivo": arquivo,
                    "tipo": "VENCIMENTO_ANTES_EMISSAO",
                    "detalhe": (
                        f"Vencimento ({fatura['vencimento']}) anterior a "
                        f"emissao ({fatura['emissao']})."
                    ),
                }
            )

        if fatura["valor_brl"] > limite_alcada:
            anomalias.append(
                {
                    "arquivo": arquivo,
                    "tipo": "VALOR_ACIMA_ALCADA",
                    "detalhe": (
                        f"Valor R$ {fatura['valor_brl']:.2f} acima da alcada "
                        f"de R$ {limite_alcada:.2f}."
                    ),
                }
            )

    anomalias.sort(key=lambda item: (item["arquivo"], item["tipo"]))
    return anomalias


def montar_resumo_fornecedor(
    faturas: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    totais: dict[str, dict[str, Any]] = {}
    for fatura in faturas:
        razao = fatura["razao_social"]
        if razao not in totais:
            totais[razao] = {"razao_social": razao, "qtd_faturas": 0, "total_brl": 0.0}
        totais[razao]["qtd_faturas"] += 1
        totais[razao]["total_brl"] = round(
            totais[razao]["total_brl"] + fatura["valor_brl"], 2
        )

    resumo = list(totais.values())
    resumo.sort(key=lambda item: item["total_brl"], reverse=True)
    return resumo


def salvar_relatorio_excel(
    faturas: list[dict[str, Any]],
    pendencias: list[dict[str, str]],
    resumo: list[dict[str, Any]],
    anomalias: list[dict[str, str]],
    caminho_saida: Path,
) -> None:
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    wb = openpyxl.Workbook()

    abas = [
        ("faturas", COLUNAS_FATURAS, faturas),
        ("pendencias", COLUNAS_PENDENCIAS, pendencias),
        ("resumo_fornecedor", COLUNAS_RESUMO, resumo),
        ("anomalias", COLUNAS_ANOMALIAS, anomalias),
    ]

    for indice, (nome_aba, colunas, linhas) in enumerate(abas):
        ws = wb.active if indice == 0 else wb.create_sheet(title=nome_aba)
        ws.title = nome_aba
        ws.append(colunas)
        for linha in linhas:
            ws.append([linha[col] for col in colunas])

    wb.save(caminho_saida)
    logger.info(
        "Relatorio Excel salvo em %s (faturas=%d, pendencias=%d, resumo=%d, anomalias=%d).",
        caminho_saida,
        len(faturas),
        len(pendencias),
        len(resumo),
        len(anomalias),
    )


def executar_faturas() -> dict[str, list[dict[str, Any]]]:
    pasta_faturas = settings.DADOS_DIR / "faturas"
    caminho_fornecedores = settings.DADOS_DIR / "fornecedores.xlsx"
    caminho_saida = settings.SAIDA_DIR / "relatorio_faturas.xlsx"

    fornecedores = carregar_fornecedores(caminho_fornecedores)
    cotacoes = buscar_cotacoes(["USD", "EUR"])

    faturas_validas: list[dict[str, Any]] = []
    pendencias: list[dict[str, str]] = []

    arquivos_pdf = sorted(pasta_faturas.glob("*.pdf")) if pasta_faturas.exists() else []
    for pdf in arquivos_pdf:
        try:
            texto = ler_texto_pdf(pdf)
        except Exception as exc:
            logger.error("Arquivo ilegivel %s: %s", pdf.name, exc)
            pendencias.append({"arquivo": pdf.name, "motivo": "ARQUIVO_ILEGIVEL"})
            continue

        campos = extrair_campos_fatura(texto)
        campo_faltando = next(
            (campo for campo in CAMPOS_OBRIGATORIOS if campos.get(campo) is None),
            None,
        )
        if campo_faltando is not None:
            motivo = f"CAMPO_AUSENTE:{campo_faltando}"
            logger.warning("Fatura %s enviada para pendencias: %s.", pdf.name, motivo)
            pendencias.append({"arquivo": pdf.name, "motivo": motivo})
            continue

        chave_doc = limpar_digitos(campos["documento"])
        fornecedor = fornecedores.get(chave_doc)
        if fornecedor is None:
            logger.warning(
                "Fatura %s enviada para pendencias: FORNECEDOR_NAO_CADASTRADO (%s).",
                pdf.name,
                campos["documento"],
            )
            pendencias.append(
                {"arquivo": pdf.name, "motivo": "FORNECEDOR_NAO_CADASTRADO"}
            )
            continue

        moeda = fornecedor["moeda"]
        cotacao = cotacoes.get(moeda, 1.0)
        valor_original = float(campos["valor_original"])
        valor_brl = round(valor_original * cotacao, 2)

        faturas_validas.append(
            {
                "arquivo": pdf.name,
                "numero": campos["numero"],
                "documento": campos["documento"],
                "razao_social": fornecedor["razao_social"],
                "categoria": fornecedor["categoria"],
                "emissao": campos["emissao"],
                "vencimento": campos["vencimento"],
                "moeda": moeda,
                "valor_original": valor_original,
                "cotacao": cotacao,
                "valor_brl": valor_brl,
                "email_contato": campos["email_contato"],
            }
        )
        logger.info(
            "Fatura %s lida: %s | %s | %s %.2f -> R$ %.2f | contato %s",
            pdf.name,
            campos["numero"],
            fornecedor["razao_social"],
            moeda,
            valor_original,
            valor_brl,
            campos["email_contato"],
        )

    faturas_validas.sort(key=lambda item: item["numero"])
    pendencias.sort(key=lambda item: item["arquivo"])
    resumo = montar_resumo_fornecedor(faturas_validas)
    anomalias = detectar_anomalias(faturas_validas, settings.LIMITE_ALCADA)

    salvar_relatorio_excel(
        faturas_validas, pendencias, resumo, anomalias, caminho_saida
    )

    return {
        "faturas": faturas_validas,
        "pendencias": pendencias,
        "resumo_fornecedor": resumo,
        "anomalias": anomalias,
    }
