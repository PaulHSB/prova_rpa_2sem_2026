import csv
import queue
import threading
import time
from pathlib import Path
from typing import Any

import openpyxl
import requests

from config import settings
from modules.estado import carregar_estado, salvar_estado
from modules.logger import obter_logger

logger = obter_logger("robo.erp")

COLUNAS_ERP: list[str] = ["numero", "status", "id_erp", "tentativas"]
NUM_WORKERS: int = 3


def carregar_faturas_do_relatorio(caminho_excel: Path) -> list[dict[str, Any]]:
    faturas: list[dict[str, Any]] = []
    wb = None
    try:
        wb = openpyxl.load_workbook(caminho_excel, read_only=True, data_only=True)
        if "faturas" not in wb.sheetnames:
            logger.error("Aba 'faturas' nao encontrada em %s.", caminho_excel)
            return faturas

        ws = wb["faturas"]
        linhas = ws.iter_rows(values_only=True)
        cabecalho = next(linhas, None)
        if not cabecalho:
            return faturas

        idx = {
            str(col).strip().lower(): i
            for i, col in enumerate(cabecalho)
            if col is not None
        }
        for linha in linhas:
            numero = str(linha[idx["numero"]] or "").strip()
            if not numero:
                continue
            faturas.append(
                {
                    "numero": numero,
                    "documento": str(linha[idx["documento"]] or "").strip(),
                    "vencimento": str(linha[idx["vencimento"]] or "").strip(),
                    "valor_brl": round(float(linha[idx["valor_brl"]]), 2),
                }
            )
        logger.info(
            "Carregadas %d faturas de %s para lancamento no ERP.",
            len(faturas),
            caminho_excel.name,
        )
    except Exception as exc:
        logger.error("Erro ao ler %s: %s", caminho_excel, exc)
    finally:
        if wb is not None:
            wb.close()
        logger.info("Fim da tentativa de leitura de %s.", caminho_excel.name)

    return faturas


def enviar_fatura_com_retry(
    payload: dict[str, Any],
    max_retries: int | None = None,
    backoff_base: float = 0.5,
) -> dict[str, Any]:
    limite = max(1, settings.MAX_RETRIES if max_retries is None else max_retries)
    headers = {
        "Authorization": f"Bearer {settings.API_ERP_TOKEN}",
        "Content-Type": "application/json",
    }
    numero = payload["numero"]

    for tentativa in range(1, limite + 1):
        try:
            resp = requests.post(
                settings.URL_API_ERP,
                json=payload,
                headers=headers,
                timeout=settings.TIMEOUT_SEGUNDOS,
            )
        except requests.RequestException as exc:
            logger.warning(
                "Fatura %s: erro de conexao na tentativa %d/%d (%s).",
                numero,
                tentativa,
                limite,
                exc,
            )
            if tentativa < limite:
                time.sleep(backoff_base * (2 ** (tentativa - 1)))
                continue
            return {
                "numero": numero,
                "status": "FALHA",
                "id_erp": "",
                "tentativas": tentativa,
            }

        if resp.status_code == 201:
            dados = resp.json()
            id_erp = str(dados.get("id_erp", ""))
            logger.info(
                "Fatura %s lancada com sucesso (id_erp=%s, tentativas=%d).",
                numero,
                id_erp,
                tentativa,
            )
            return {
                "numero": numero,
                "status": "LANCADO",
                "id_erp": id_erp,
                "tentativas": tentativa,
            }

        if resp.status_code == 409:
            logger.info(
                "Fatura %s ja estava lancada no ERP (HTTP 409, tentativas=%d).",
                numero,
                tentativa,
            )
            return {
                "numero": numero,
                "status": "JA_LANCADO",
                "id_erp": "",
                "tentativas": tentativa,
            }

        if resp.status_code == 503:
            logger.warning(
                "Fatura %s: ERP retornou 503 na tentativa %d/%d.",
                numero,
                tentativa,
                limite,
            )
            if tentativa < limite:
                espera = backoff_base * (2 ** (tentativa - 1))
                time.sleep(espera)
                continue
            logger.error(
                "Fatura %s: esgotadas as %d tentativas (503).", numero, limite
            )
            return {
                "numero": numero,
                "status": "FALHA",
                "id_erp": "",
                "tentativas": tentativa,
            }

        # 400, 401 ou outro erro definitivo: nao repete
        logger.error(
            "Fatura %s: erro definitivo HTTP %d (%s). Sem retry.",
            numero,
            resp.status_code,
            resp.text.strip(),
        )
        return {
            "numero": numero,
            "status": "FALHA",
            "id_erp": "",
            "tentativas": tentativa,
        }

    return {"numero": numero, "status": "FALHA", "id_erp": "", "tentativas": limite}


def salvar_lancamentos_erp(
    registros: list[dict[str, Any]], caminho_saida: Path
) -> None:
    ordenados = sorted(registros, key=lambda item: item["numero"])
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho_saida, mode="w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=COLUNAS_ERP, delimiter=",")
        escritor.writeheader()
        escritor.writerows(ordenados)
    logger.info(
        "Lancamentos do ERP salvos em %s (%d linhas).", caminho_saida, len(ordenados)
    )


def executar_erp() -> list[dict[str, Any]]:
    caminho_excel = settings.SAIDA_DIR / "relatorio_faturas.xlsx"
    caminho_saida = settings.SAIDA_DIR / "lancamentos_erp.csv"

    faturas = carregar_faturas_do_relatorio(caminho_excel)
    if not faturas:
        logger.warning("Nenhuma fatura encontrada para enviar ao ERP.")
        salvar_lancamentos_erp([], caminho_saida)
        return []

    estado = carregar_estado()
    erp_estado = estado["erp"]

    fila: queue.Queue[dict[str, Any] | None] = queue.Queue()
    resultados: list[dict[str, Any]] = []
    lock = threading.Lock()

    # Produtor: separa o que ja esta no estado e coloca o resto na fila
    for fatura in faturas:
        numero = fatura["numero"]
        if numero in erp_estado:
            salvo = erp_estado[numero]
            resultados.append(
                {
                    "numero": numero,
                    "status": "JA_LANCADO",
                    "id_erp": salvo.get("id_erp", ""),
                    "tentativas": 0,
                }
            )
            logger.info(
                "Fatura %s ja registrada no estado local -> JA_LANCADO (tentativas=0).",
                numero,
            )
        else:
            fila.put(fatura)

    def _worker() -> None:
        while True:
            item = fila.get()
            try:
                if item is None:
                    return
                res = enviar_fatura_com_retry(item)
                with lock:
                    resultados.append(res)
                    if res["status"] in ("LANCADO", "JA_LANCADO"):
                        erp_estado[res["numero"]] = {
                            "status": res["status"],
                            "id_erp": res["id_erp"],
                        }
                        salvar_estado(estado)
            except Exception as exc:
                logger.error("Erro inesperado no worker ERP: %s", exc)
            finally:
                fila.task_done()

    # Inicia workers (pelo menos 2 threads)
    workers: list[threading.Thread] = []
    for i in range(1, NUM_WORKERS + 1):
        t = threading.Thread(target=_worker, name=f"ERPWorker-{i}", daemon=True)
        t.start()
        workers.append(t)

    # Envia sentinelas para encerrar cada worker de forma limpa
    for _ in workers:
        fila.put(None)

    fila.join()
    for t in workers:
        t.join()

    salvar_lancamentos_erp(resultados, caminho_saida)
    return resultados
