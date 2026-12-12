import csv
import math
import re
from datetime import datetime
from pathlib import Path

import openpyxl

from config import settings
from modules.logger import obter_logger

logger = obter_logger("robo.lote")

COLUNAS_SAIDA: list[str] = [
    "lote",
    "id_pagamento",
    "cnpj",
    "valor",
    "vencimento",
    "status",
]


def limpar_digitos(texto: str) -> str:
    """Remove tudo que nao for digito de uma string."""
    return re.sub(r"\D", "", texto or "")


def validar_cnpj(cnpj_bruto: str) -> bool:
    """Valida um CNPJ usando o algoritmo oficial dos dois digitos verificadores."""
    digitos = limpar_digitos(cnpj_bruto)
    if len(digitos) != 14:
        return False

    # Rejeita sequencias repetidas (ex.: 00000000000000, 11111111111111)
    if len(set(digitos)) == 1:
        return False

    pesos_dv1 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    soma1 = sum(int(d) * p for d, p in zip(digitos[:12], pesos_dv1))
    resto1 = soma1 % 11
    dv1 = 0 if resto1 < 2 else 11 - resto1

    if int(digitos[12]) != dv1:
        return False

    pesos_dv2 = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
    soma2 = sum(int(d) * p for d, p in zip(digitos[:13], pesos_dv2))
    resto2 = soma2 % 11
    dv2 = 0 if resto2 < 2 else 11 - resto2

    return int(digitos[13]) == dv2


def formatar_cnpj(cnpj_bruto: str) -> str:
    """Formata um CNPJ de 14 digitos no padrao 00.000.000/0000-00."""
    d = limpar_digitos(cnpj_bruto)
    if len(d) != 14:
        return cnpj_bruto.strip()
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"


def normalizar_valor(valor_bruto: str) -> float | None:
    """Normaliza valores monetarios (ex.: 'R$ 1.250,00', '830.40', '450,9') para float."""
    if valor_bruto is None:
        return None

    texto = re.sub(r"r\$", "", str(valor_bruto), flags=re.IGNORECASE).strip()
    texto = texto.replace(" ", "")
    if not texto:
        return None

    if "," in texto:
        # Formato brasileiro: ponto e separador de milhar e virgula e decimal
        texto = texto.replace(".", "").replace(",", ".")

    try:
        numero = float(texto)
    except ValueError:
        return None

    if math.isnan(numero) or math.isinf(numero):
        return None
    return round(numero, 2)


def normalizar_data(data_bruta: str) -> str | None:
    """Normaliza datas em 'dd/mm/aaaa' ou 'aaaa-mm-dd' para 'dd/mm/aaaa'."""
    if data_bruta is None:
        return None

    texto = str(data_bruta).strip()
    if not texto:
        return None

    for formato in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(texto, formato)
            return dt.strftime("%d/%m/%Y")
        except ValueError:
            continue
    return None


def carregar_categorias_fornecedores(caminho_excel: Path) -> dict[str, str]:
    """Le dados/fornecedores.xlsx e retorna um mapa {cnpj_14_digitos: categoria}."""
    categorias: dict[str, str] = {}
    workbook = None
    try:
        workbook = openpyxl.load_workbook(caminho_excel, read_only=True, data_only=True)
        planilha = workbook.active
        linhas = planilha.iter_rows(values_only=True)
        cabecalho = next(linhas, None)
        if not cabecalho:
            logger.error("Planilha de fornecedores vazia: %s", caminho_excel)
            return categorias

        indices = {
            str(col).strip().lower(): idx
            for idx, col in enumerate(cabecalho)
            if col is not None
        }
        idx_doc = indices.get("documento")
        idx_cat = indices.get("categoria")
        if idx_doc is None or idx_cat is None:
            logger.error(
                "Colunas 'documento'/'categoria' ausentes em %s", caminho_excel
            )
            return categorias

        for linha in linhas:
            doc = linha[idx_doc] if idx_doc < len(linha) else None
            cat = linha[idx_cat] if idx_cat < len(linha) else None
            if doc is None or cat is None:
                continue
            digitos = limpar_digitos(str(doc))
            if digitos:
                categorias[digitos] = str(cat).strip()
        logger.info(
            "Fornecedores carregados de %s (%d registros).",
            caminho_excel.name,
            len(categorias),
        )
    except Exception as exc:
        logger.error("Falha ao ler fornecedores em %s: %s", caminho_excel, exc)
    finally:
        if workbook is not None:
            workbook.close()
        logger.info("Fim da tentativa de leitura de %s.", caminho_excel.name)

    return categorias


def ler_arquivo_lote(caminho_csv: Path) -> list[dict[str, str]]:
    """Le um CSV de lote (separador ';') com tratamento de erro e log no finally."""
    linhas: list[dict[str, str]] = []
    try:
        with open(caminho_csv, mode="r", encoding="utf-8-sig", newline="") as arquivo:
            leitor = csv.DictReader(arquivo, delimiter=";")
            for linha in leitor:
                linhas.append(
                    {
                        (k or "").strip(): (v or "").strip()
                        for k, v in linha.items()
                        if k is not None
                    }
                )
        logger.info("Lote '%s' lido com %d linhas.", caminho_csv.stem, len(linhas))
    except (OSError, UnicodeDecodeError, csv.Error) as exc:
        logger.error("Erro ao ler arquivo de lote %s: %s", caminho_csv, exc)
    finally:
        logger.info("Fim da tentativa de leitura do arquivo %s.", caminho_csv.name)

    return linhas


def processar_linhas_lote(
    nome_lote: str,
    linhas: list[dict[str, str]],
    categorias_por_cnpj: dict[str, str],
    limite_alcada: float,
    limite_marketing: float,
) -> list[dict[str, str]]:
    """Aplica as regras de negocio linha a linha para um lote de pagamentos."""
    resultados: list[dict[str, str]] = []
    indice_interrupcao: int | None = None

    for idx, linha in enumerate(linhas):
        id_pagamento = (linha.get("id_pagamento") or "").strip()
        cnpj_bruto = (linha.get("cnpj_fornecedor") or "").strip()
        valor_bruto = (linha.get("valor") or "").strip()
        vencimento_bruto = (linha.get("vencimento") or "").strip()

        valor = normalizar_valor(valor_bruto)
        vencimento = normalizar_data(vencimento_bruto) or ""

        # Regra 1: Valor invalido ou <= 0 -> ERRO_CRITICO e interrompe o lote com break
        if valor is None or valor <= 0:
            resultados.append(
                {
                    "lote": nome_lote,
                    "id_pagamento": id_pagamento,
                    "cnpj": "",
                    "valor": "",
                    "vencimento": "",
                    "status": "ERRO_CRITICO",
                }
            )
            logger.error(
                "[%s] %s -> ERRO_CRITICO (valor invalido ou <= 0: '%s'). Interrompendo lote.",
                nome_lote,
                id_pagamento,
                valor_bruto,
            )
            indice_interrupcao = idx
            break

        valor_formatado = f"{valor:.2f}"

        # Regra 2: CNPJ invalido -> REJEITADO_CADASTRO e continue
        if not validar_cnpj(cnpj_bruto):
            resultados.append(
                {
                    "lote": nome_lote,
                    "id_pagamento": id_pagamento,
                    "cnpj": cnpj_bruto,
                    "valor": valor_formatado,
                    "vencimento": vencimento,
                    "status": "REJEITADO_CADASTRO",
                }
            )
            logger.warning(
                "[%s] %s -> REJEITADO_CADASTRO (CNPJ invalido: '%s').",
                nome_lote,
                id_pagamento,
                cnpj_bruto,
            )
            continue

        cnpj_mascarado = formatar_cnpj(cnpj_bruto)
        cnpj_digitos = limpar_digitos(cnpj_bruto)

        # Regra 3: Valor > LIMITE_ALCADA -> AUDITORIA e continue
        if valor > limite_alcada:
            resultados.append(
                {
                    "lote": nome_lote,
                    "id_pagamento": id_pagamento,
                    "cnpj": cnpj_mascarado,
                    "valor": valor_formatado,
                    "vencimento": vencimento,
                    "status": "AUDITORIA",
                }
            )
            logger.warning(
                "[%s] %s -> AUDITORIA (valor %.2f > limite_alcada %.2f).",
                nome_lote,
                id_pagamento,
                valor,
                limite_alcada,
            )
            continue

        # Regra 4: Categoria Marketing e valor > LIMITE_MARKETING -> AUDITORIA e continue
        categoria = categorias_por_cnpj.get(cnpj_digitos, "")
        if categoria.lower() == "marketing" and valor > limite_marketing:
            resultados.append(
                {
                    "lote": nome_lote,
                    "id_pagamento": id_pagamento,
                    "cnpj": cnpj_mascarado,
                    "valor": valor_formatado,
                    "vencimento": vencimento,
                    "status": "AUDITORIA",
                }
            )
            logger.warning(
                "[%s] %s -> AUDITORIA (Marketing com valor %.2f > limite_marketing %.2f).",
                nome_lote,
                id_pagamento,
                valor,
                limite_marketing,
            )
            continue

        # Regra 5: Demais casos -> APROVADO
        resultados.append(
            {
                "lote": nome_lote,
                "id_pagamento": id_pagamento,
                "cnpj": cnpj_mascarado,
                "valor": valor_formatado,
                "vencimento": vencimento,
                "status": "APROVADO",
            }
        )
        logger.info(
            "[%s] %s -> APROVADO (CNPJ=%s, valor=%s, vencimento=%s).",
            nome_lote,
            id_pagamento,
            cnpj_mascarado,
            valor_formatado,
            vencimento,
        )

    # Linhas apos ERRO_CRITICO recebem NAO_PROCESSADO
    if indice_interrupcao is not None:
        for linha_restante in linhas[indice_interrupcao + 1 :]:
            id_restante = (linha_restante.get("id_pagamento") or "").strip()
            resultados.append(
                {
                    "lote": nome_lote,
                    "id_pagamento": id_restante,
                    "cnpj": "",
                    "valor": "",
                    "vencimento": "",
                    "status": "NAO_PROCESSADO",
                }
            )
            logger.info(
                "[%s] %s -> NAO_PROCESSADO (lote interrompido por ERRO_CRITICO).",
                nome_lote,
                id_restante,
            )

    return resultados


def salvar_resultado_lote(
    registros: list[dict[str, str]], caminho_saida: Path
) -> None:
    """Grava robo/saida/lote_resultado.csv em UTF-8 com separador ','."""
    caminho_saida.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho_saida, mode="w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(
            arquivo, fieldnames=COLUNAS_SAIDA, delimiter=","
        )
        escritor.writeheader()
        escritor.writerows(registros)
    logger.info(
        "Resultado dos lotes salvo em %s (%d linhas).",
        caminho_saida,
        len(registros),
    )


def executar_lotes(
    pasta_lotes: Path | None = None,
    caminho_fornecedores: Path | None = None,
    caminho_saida: Path | None = None,
    limite_alcada: float | None = None,
    limite_marketing: float | None = None,
) -> list[dict[str, str]]:
    """Orquestra a leitura dos lotes, aplicacao das regras e gravacao do CSV de saida."""
    dir_lotes = pasta_lotes or (settings.DADOS_DIR / "lotes")
    arq_fornecedores = caminho_fornecedores or (
        settings.DADOS_DIR / "fornecedores.xlsx"
    )
    arq_saida = caminho_saida or (settings.SAIDA_DIR / "lote_resultado.csv")
    alcada = settings.LIMITE_ALCADA if limite_alcada is None else limite_alcada
    mkt = settings.LIMITE_MARKETING if limite_marketing is None else limite_marketing

    categorias_por_cnpj = carregar_categorias_fornecedores(arq_fornecedores)

    arquivos_lote = sorted(dir_lotes.glob("*.csv")) if dir_lotes.exists() else []
    if not arquivos_lote:
        logger.error("Nenhum arquivo CSV encontrado em %s.", dir_lotes)

    todos_resultados: list[dict[str, str]] = []
    for arquivo_lote in arquivos_lote:
        linhas = ler_arquivo_lote(arquivo_lote)
        if not linhas:
            continue
        resultados_lote = processar_linhas_lote(
            nome_lote=arquivo_lote.stem,
            linhas=linhas,
            categorias_por_cnpj=categorias_por_cnpj,
            limite_alcada=alcada,
            limite_marketing=mkt,
        )
        todos_resultados.extend(resultados_lote)

    salvar_resultado_lote(todos_resultados, arq_saida)
    return todos_resultados
