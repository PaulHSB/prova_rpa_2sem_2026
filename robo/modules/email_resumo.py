import csv
import smtplib
from collections import Counter
from datetime import datetime
from email.message import EmailMessage
from pathlib import Path

import openpyxl

from config import settings
from modules.logger import obter_logger

logger = obter_logger("robo.email")


def _contar_coluna_csv(caminho: Path, coluna: str) -> Counter[str]:
    contagem: Counter[str] = Counter()
    if not caminho.exists():
        return contagem
    try:
        with open(caminho, mode="r", encoding="utf-8", newline="") as arquivo:
            for linha in csv.DictReader(arquivo):
                valor = (linha.get(coluna) or "").strip()
                if valor:
                    contagem[valor] += 1
    except OSError as exc:
        logger.error("Erro ao ler %s para resumo de e-mail: %s", caminho, exc)
    return contagem


def _contar_linhas_csv(caminho: Path) -> int:
    if not caminho.exists():
        return 0
    try:
        with open(caminho, mode="r", encoding="utf-8", newline="") as arquivo:
            return sum(1 for _ in csv.DictReader(arquivo))
    except OSError as exc:
        logger.error("Erro ao contar linhas de %s: %s", caminho, exc)
        return 0


def _contar_abas_excel(caminho: Path) -> dict[str, int]:
    totais = {"faturas": 0, "pendencias": 0, "anomalias": 0}
    if not caminho.exists():
        return totais
    wb = None
    try:
        wb = openpyxl.load_workbook(caminho, read_only=True, data_only=True)
        for aba in totais:
            if aba in wb.sheetnames:
                ws = wb[aba]
                linhas = sum(1 for _ in ws.iter_rows(values_only=True))
                totais[aba] = max(0, linhas - 1)  # desconta o cabecalho
    except Exception as exc:
        logger.error("Erro ao ler %s para resumo de e-mail: %s", caminho, exc)
    finally:
        if wb is not None:
            wb.close()
    return totais


def coletar_resumo(pasta_saida: Path | None = None) -> dict[str, object]:
    saida = pasta_saida or settings.SAIDA_DIR
    return {
        "pagamentos_status": _contar_coluna_csv(saida / "lote_resultado.csv", "status"),
        "erp_status": _contar_coluna_csv(saida / "lancamentos_erp.csv", "status"),
        "excel_totais": _contar_abas_excel(saida / "relatorio_faturas.xlsx"),
        "portal_status": _contar_coluna_csv(saida / "portal_aprovacoes.csv", "status"),
        "catalogo_total": _contar_linhas_csv(saida / "catalogo.csv"),
    }


def montar_corpo_resumo(dados: dict[str, object]) -> str:
    pagamentos: Counter[str] = dados["pagamentos_status"]  # type: ignore[assignment]
    erp: Counter[str] = dados["erp_status"]  # type: ignore[assignment]
    excel: dict[str, int] = dados["excel_totais"]  # type: ignore[assignment]
    portal: Counter[str] = dados["portal_status"]  # type: ignore[assignment]
    catalogo_total: int = dados["catalogo_total"]  # type: ignore[assignment]

    linhas = [
        f"Resumo da execucao do robo {settings.BOT_NAME} ({datetime.now().strftime('%d/%m/%Y %H:%M')})",
        "",
        "1. Pagamentos em lotes (por status):",
    ]
    for status in (
        "APROVADO",
        "AUDITORIA",
        "REJEITADO_CADASTRO",
        "ERRO_CRITICO",
        "NAO_PROCESSADO",
    ):
        linhas.append(f"   - {status}: {pagamentos.get(status, 0)}")

    linhas.extend(
        [
            "",
            "2. Faturas PDF e Relatorio Excel:",
            f"   - Faturas lidas: {excel.get('faturas', 0)}",
            f"   - Faturas pendentes: {excel.get('pendencias', 0)}",
            f"   - Anomalias detectadas: {excel.get('anomalias', 0)}",
            "",
            "3. Lancamentos na API do ERP:",
            f"   - LANCADO: {erp.get('LANCADO', 0)}",
            f"   - JA_LANCADO: {erp.get('JA_LANCADO', 0)}",
            f"   - FALHA: {erp.get('FALHA', 0)}",
            "",
            "4. Portal de Fornecedores:",
            f"   - APROVADA: {portal.get('APROVADA', 0)}",
            f"   - AGUARDANDO_HUMANO: {portal.get('AGUARDANDO_HUMANO', 0)}",
            "",
            "5. Catalogo de Precos:",
            f"   - Produtos raspados: {catalogo_total}",
            "",
            "Segue em anexo o arquivo relatorio_faturas.xlsx.",
        ]
    )
    return "\n".join(linhas)


def montar_email(
    corpo: str,
    caminho_anexo: Path,
    remetente: str | None = None,
    destinatario: str | None = None,
) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = remetente or settings.EMAIL_REMETENTE
    msg["To"] = destinatario or settings.EMAIL_DESTINATARIO
    msg["Subject"] = (
        f"[RPA ContaFacil] Resumo da execucao - {datetime.now().strftime('%d/%m/%Y %H:%M')}"
    )
    msg.set_content(corpo)

    if caminho_anexo.exists():
        with open(caminho_anexo, mode="rb") as arquivo:
            conteudo = arquivo.read()
        msg.add_attachment(
            conteudo,
            maintype="application",
            subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename=caminho_anexo.name,
        )
    else:
        logger.warning(
            "Anexo %s nao encontrado; e-mail sera enviado sem anexo.", caminho_anexo
        )

    return msg


def enviar_email(msg: EmailMessage) -> None:
    with smtplib.SMTP(
        settings.SMTP_HOST, settings.SMTP_PORT, timeout=settings.TIMEOUT_SEGUNDOS
    ) as smtp:
        if settings.SMTP_USE_TLS:
            smtp.ehlo()
            smtp.starttls()
            smtp.ehlo()
        if settings.SMTP_USER and settings.SMTP_SENHA:
            smtp.login(settings.SMTP_USER, settings.SMTP_SENHA)
        smtp.send_message(msg)


def executar_email() -> None:
    dados = coletar_resumo(settings.SAIDA_DIR)
    corpo = montar_corpo_resumo(dados)
    anexo = settings.SAIDA_DIR / "relatorio_faturas.xlsx"
    msg = montar_email(corpo, anexo)

    enviar_email(msg)
    logger.info(
        "E-mail de resumo enviado de %s para %s via %s:%d.",
        msg["From"],
        msg["To"],
        settings.SMTP_HOST,
        settings.SMTP_PORT,
    )
