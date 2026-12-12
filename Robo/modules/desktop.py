import csv
import time
from pathlib import Path

import pyautogui
import pyperclip

from config import settings
from modules.logger import obter_logger

logger = obter_logger("robo.desktop")

TITULO_JANELA_ERP = "ERP Legado - Contas a Pagar"
TITULO_JANELA_ERRO = "ERP Legado - Erro"


def formatar_valor_erp(valor_csv: str) -> str:
    numero = float(valor_csv.strip().replace(",", "."))
    return f"{numero:.2f}".replace(".", ",")


def carregar_pagamentos_aprovados(caminho_csv: Path) -> list[dict[str, str]]:
    aprovados: list[dict[str, str]] = []
    try:
        with open(caminho_csv, mode="r", encoding="utf-8", newline="") as arquivo:
            leitor = csv.DictReader(arquivo, delimiter=",")
            for linha in leitor:
                if (linha.get("status") or "").strip() == "APROVADO":
                    aprovados.append(
                        {
                            "id_pagamento": (linha.get("id_pagamento") or "").strip(),
                            "cnpj": (linha.get("cnpj") or "").strip(),
                            "valor": (linha.get("valor") or "").strip(),
                            "vencimento": (linha.get("vencimento") or "").strip(),
                        }
                    )
        logger.info(
            "Encontrados %d pagamentos APROVADO em %s.",
            len(aprovados),
            caminho_csv.name,
        )
    except OSError as exc:
        logger.error("Nao foi possivel ler %s: %s", caminho_csv, exc)
    finally:
        logger.info("Fim da tentativa de leitura de %s.", caminho_csv.name)

    return aprovados


def ativar_janela_erp() -> bool:
    """Procura a janela do ERP pelo titulo e traz ela para frente."""
    janelas = pyautogui.getWindowsWithTitle(TITULO_JANELA_ERP)
    if not janelas:
        logger.error(
            "Janela '%s' nao encontrada. Abra o ERP desktop antes de executar.",
            TITULO_JANELA_ERP,
        )
        return False

    janela = janelas[0]
    try:
        if janela.isMinimized:
            janela.restore()
        janela.activate()
        time.sleep(0.5)
        logger.info("Janela '%s' localizada e ativada.", TITULO_JANELA_ERP)
        return True
    except Exception as exc:
        logger.error("Erro ao ativar janela do ERP: %s", exc)
        return False


def tirar_evidencia(pasta_evidencias: Path, nome_arquivo: str) -> Path:
    """Salva uma captura de tela na pasta de evidencias."""
    pasta_evidencias.mkdir(parents=True, exist_ok=True)
    caminho = pasta_evidencias / nome_arquivo
    pyautogui.screenshot(str(caminho))
    logger.info("Evidencia salva em %s.", caminho)
    return caminho


def preencher_campo(texto: str) -> None:
    """Seleciona o campo atual e cola o texto usando Ctrl+V (evita erro de barra no teclado ABNT2)."""
    pyperclip.copy(texto)
    pyautogui.hotkey("ctrl", "a")
    pyautogui.hotkey("ctrl", "v")


def lancar_pagamento(pagamento: dict[str, str]) -> bool:
    """Digita um pagamento no formulario do ERP seguindo a ordem do TAB e pressiona ENTER."""
    id_pagamento = pagamento["id_pagamento"]
    cnpj = pagamento["cnpj"]
    valor_erp = formatar_valor_erp(pagamento["valor"])
    vencimento = pagamento["vencimento"]

    # Ordem do TAB no ERP: ID do pagamento -> CNPJ -> Valor -> Vencimento -> [Salvar]
    preencher_campo(id_pagamento)
    pyautogui.press("tab")

    preencher_campo(cnpj)
    pyautogui.press("tab")

    preencher_campo(valor_erp)
    pyautogui.press("tab")

    preencher_campo(vencimento)
    pyautogui.press("enter")

    # Pequena espera para conferir se apareceu janela de erro (ex.: pagamento ja lancado)
    time.sleep(0.3)
    erros = pyautogui.getWindowsWithTitle(TITULO_JANELA_ERRO)
    if erros:
        logger.warning(
            "ERP exibiu janela de erro ao lancar %s (provavelmente ja lancado). Fechando aviso.",
            id_pagamento,
        )
        pyautogui.press("enter")
        time.sleep(0.2)
        # Quando da erro de duplicado, o foco fica em Vencimento: 2 TABs voltam para ID
        pyautogui.press("tab")
        pyautogui.press("tab")
        return False

    logger.info(
        "Pagamento %s lancado no ERP desktop (CNPJ=%s, valor=%s, vencimento=%s).",
        id_pagamento,
        cnpj,
        valor_erp,
        vencimento,
    )
    return True


def executar_desktop() -> None:
    """Orquestra o lancamento no ERP desktop de todos os pagamentos APROVADO."""
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.25

    caminho_lote = settings.SAIDA_DIR / "lote_resultado.csv"
    pasta_evidencias = settings.SAIDA_DIR / "evidencias"

    pagamentos = carregar_pagamentos_aprovados(caminho_lote)
    if not pagamentos:
        logger.warning("Nenhum pagamento APROVADO encontrado para lancar.")
        print("Nenhum pagamento APROVADO encontrado em lote_resultado.csv.")
        return

    if not ativar_janela_erp():
        raise RuntimeError(
            f"Janela '{TITULO_JANELA_ERP}' nao esta aberta. Comando encerrado sem digitar."
        )

    # Captura de tela antes do primeiro lancamento
    tirar_evidencia(pasta_evidencias, "01_antes_lancamentos.png")

    lancados = 0
    for pagamento in pagamentos:
        try:
            if lancar_pagamento(pagamento):
                lancados += 1
        except pyautogui.FailSafeException:
            logger.error("Execucao interrompida pelo FAILSAFE do PyAutoGUI.")
            raise
        except Exception as exc:
            logger.error(
                "Falha ao lancar %s no ERP desktop: %s",
                pagamento.get("id_pagamento", "?"),
                exc,
            )

    # Captura de tela depois do ultimo lancamento
    tirar_evidencia(pasta_evidencias, "02_depois_lancamentos.png")

    mensagem = f"Total de registros lancados no ERP desktop: {lancados}/{len(pagamentos)}"
    logger.info(mensagem)
    print(mensagem)
