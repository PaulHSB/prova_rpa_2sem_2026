import csv
from pathlib import Path
from urllib.parse import quote, urljoin

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from config import settings
from modules.estado import carregar_estado, salvar_estado
from modules.logger import obter_logger
from modules.lote import normalizar_valor

logger = obter_logger("robo.portal")

CENTROS_CUSTO: dict[str, str] = {
    "Tecnologia": "CC-100",
    "Limpeza": "CC-200",
    "Logistica": "CC-300",
    "Escritorio": "CC-400",
    "Marketing": "CC-500",
}

COLUNAS_PENDENCIAS: list[str] = [
    "numero",
    "fornecedor",
    "cnpj",
    "categoria",
    "valor",
    "vencimento",
]

COLUNAS_APROVACOES: list[str] = [
    "numero",
    "centro_custo",
    "status",
    "protocolo",
]


def criar_driver() -> webdriver.Chrome:
    """Cria e configura o navegador Chrome para o Selenium."""
    opcoes = Options()
    opcoes.add_argument("--headless=new")
    opcoes.add_argument("--window-size=1280,900")
    opcoes.add_argument("--no-sandbox")
    opcoes.add_argument("--disable-gpu")
    return webdriver.Chrome(options=opcoes)


def obter_centro_custo(categoria: str) -> str:
    """Retorna o codigo de centro de custo correspondente a categoria."""
    cat = categoria.strip()
    if cat not in CENTROS_CUSTO:
        raise ValueError(f"Categoria desconhecida para centro de custo: '{categoria}'")
    return CENTROS_CUSTO[cat]


def fazer_login(driver: webdriver.Chrome, wait: WebDriverWait) -> None:
    """Faz login no Portal de Fornecedores usando as credenciais da configuracao."""
    driver.get(settings.URL_PORTAL)

    campo_usuario = wait.until(
        EC.visibility_of_element_located((By.CSS_SELECTOR, "#usuario"))
    )
    campo_senha = driver.find_element(By.CSS_SELECTOR, "#senha")
    botao_entrar = driver.find_element(By.XPATH, "//button[@id='entrar']")

    campo_usuario.clear()
    campo_usuario.send_keys(settings.PORTAL_USER)
    campo_senha.clear()
    campo_senha.send_keys(settings.PORTAL_SENHA)
    botao_entrar.click()

    # Espera o redirecionamento para a lista de faturas
    wait.until(EC.url_contains("faturas.html"))
    logger.info("Login no portal realizado com sucesso.")


def _esperar_tabela_carregada(wait: WebDriverWait) -> None:
    """Aguarda o carregamento via JS da tabela de faturas."""
    wait.until(EC.invisibility_of_element_located((By.CSS_SELECTOR, "#carregando")))
    wait.until(EC.visibility_of_element_located((By.CSS_SELECTOR, "#conteudo")))


def extrair_pendencias(
    driver: webdriver.Chrome, wait: WebDriverWait
) -> list[dict[str, str]]:
    """Extrai todas as faturas pendentes percorrendo todas as paginas do portal."""
    pendencias: list[dict[str, str]] = []

    while True:
        _esperar_tabela_carregada(wait)

        linhas = driver.find_elements(By.CSS_SELECTOR, "#tabela-faturas tbody tr")
        for linha in linhas:
            numero = linha.find_element(By.CSS_SELECTOR, "td.numero").text.strip()
            fornecedor = linha.find_element(By.CSS_SELECTOR, "td.fornecedor").text.strip()
            cnpj = linha.find_element(By.CSS_SELECTOR, "td.cnpj").text.strip()
            categoria = linha.find_element(By.CSS_SELECTOR, "td.categoria").text.strip()
            valor_bruto = linha.find_element(By.CSS_SELECTOR, "td.valor").text.strip()
            vencimento = linha.find_element(By.CSS_SELECTOR, "td.vencimento").text.strip()

            valor_num = normalizar_valor(valor_bruto)
            valor_formatado = f"{valor_num:.2f}" if valor_num is not None else valor_bruto

            pendencias.append(
                {
                    "numero": numero,
                    "fornecedor": fornecedor,
                    "cnpj": cnpj,
                    "categoria": categoria,
                    "valor": valor_formatado,
                    "vencimento": vencimento,
                }
            )

        info_atual = driver.find_element(By.CSS_SELECTOR, "#info-pagina").text.strip()
        logger.info("Extraida %s (%d itens nesta pagina).", info_atual, len(linhas))

        botao_proxima = driver.find_element(By.XPATH, "//button[@id='proxima']")
        if not botao_proxima.is_enabled():
            break

        botao_proxima.click()
        # Espera o texto da pagina mudar e o conteudo ficar visivel novamente
        wait.until(
            lambda d: d.find_element(By.CSS_SELECTOR, "#info-pagina").text.strip()
            != info_atual
            and d.find_element(By.CSS_SELECTOR, "#conteudo").is_displayed()
        )

    logger.info("Total de faturas pendentes extraidas: %d.", len(pendencias))
    return pendencias


def aprovar_fatura(
    driver: webdriver.Chrome,
    wait: WebDriverWait,
    numero: str,
    centro_custo: str,
) -> str:
    """Abre aprovar.html da fatura, preenche Select + iframe, aceita confirm e le protocolo."""
    url_aprovar = urljoin(
        settings.URL_PORTAL, f"aprovar.html?numero={quote(numero)}"
    )
    driver.get(url_aprovar)

    # Espera o <select> ficar habilitado e com as opcoes carregadas via JS
    select_elemento = wait.until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, "#centro-custo"))
    )
    wait.until(lambda d: len(Select(d.find_element(By.CSS_SELECTOR, "#centro-custo")).options) > 1)
    Select(select_elemento).select_by_value(centro_custo)

    # Entra no iframe para preencher a observacao
    wait.until(
        EC.frame_to_be_available_and_switch_to_it((By.CSS_SELECTOR, "#frame-observacao"))
    )
    campo_obs = wait.until(
        EC.visibility_of_element_located((By.XPATH, "//textarea[@id='observacao']"))
    )
    campo_obs.clear()
    texto_obs = f"Aprovado pelo robo - RA {settings.RA_ALUNO}".strip()
    campo_obs.send_keys(texto_obs)
    driver.switch_to.default_content()

    # Clica em "Aprovar fatura" e aceita o confirm do navegador
    botao_aprovar = wait.until(
        EC.element_to_be_clickable((By.XPATH, "//button[@id='aprovar']"))
    )
    botao_aprovar.click()

    alerta = wait.until(EC.alert_is_present())
    alerta.accept()

    # Abre o comprovante em nova aba, le o protocolo, fecha a aba e volta
    link_comprovante = wait.until(
        EC.element_to_be_clickable((By.CSS_SELECTOR, "#link-comprovante"))
    )
    aba_original = driver.current_window_handle
    link_comprovante.click()

    wait.until(EC.number_of_windows_to_be(2))
    nova_aba = [aba for aba in driver.window_handles if aba != aba_original][0]
    driver.switch_to.window(nova_aba)

    try:
        elemento_protocolo = wait.until(
            EC.visibility_of_element_located((By.XPATH, "//strong[@id='protocolo']"))
        )
        protocolo = elemento_protocolo.text.strip()
    finally:
        driver.close()
        driver.switch_to.window(aba_original)

    return protocolo


def salvar_csv(
    registros: list[dict[str, str]], colunas: list[str], caminho: Path
) -> None:
    """Salva lista de dicionarios em CSV UTF-8 com separador ','."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, mode="w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=colunas, delimiter=",")
        escritor.writeheader()
        escritor.writerows(registros)
    logger.info("Arquivo salvo: %s (%d linhas).", caminho, len(registros))


def executar_portal() -> None:
    """Orquestra login, extracao paginada e aprovacao de faturas no portal."""
    if not settings.RA_ALUNO:
        logger.warning(
            "RA_ALUNO nao esta preenchido no .env. Preencha seu RA antes da entrega final."
        )

    estado = carregar_estado()
    aprovadas_estado = estado["portal"]

    driver = criar_driver()
    timeout = max(settings.TIMEOUT_SEGUNDOS, 15.0)
    wait = WebDriverWait(driver, timeout)

    try:
        fazer_login(driver, wait)
        pendencias = extrair_pendencias(driver, wait)
        salvar_csv(
            pendencias,
            COLUNAS_PENDENCIAS,
            settings.SAIDA_DIR / "portal_pendencias.csv",
        )

        aprovacoes: list[dict[str, str]] = []
        for fatura in pendencias:
            numero = fatura["numero"]
            categoria = fatura["categoria"]
            valor = float(fatura["valor"])

            # Idempotencia: se ja foi aprovada em execucao anterior, reaproveita o estado
            if numero in aprovadas_estado:
                salva = aprovadas_estado[numero]
                aprovacoes.append(
                    {
                        "numero": numero,
                        "centro_custo": salva.get("centro_custo", ""),
                        "status": salva.get("status", "APROVADA"),
                        "protocolo": salva.get("protocolo", ""),
                    }
                )
                logger.info(
                    "Fatura %s ja aprovada anteriormente (protocolo=%s). Pulando.",
                    numero,
                    salva.get("protocolo", ""),
                )
                continue

            if valor > settings.LIMITE_ALCADA:
                aprovacoes.append(
                    {
                        "numero": numero,
                        "centro_custo": "",
                        "status": "AGUARDANDO_HUMANO",
                        "protocolo": "",
                    }
                )
                logger.warning(
                    "Fatura %s acima da alcada (%.2f > %.2f) -> AGUARDANDO_HUMANO.",
                    numero,
                    valor,
                    settings.LIMITE_ALCADA,
                )
                continue

            try:
                centro_custo = obter_centro_custo(categoria)
                protocolo = aprovar_fatura(driver, wait, numero, centro_custo)
                registro = {
                    "numero": numero,
                    "centro_custo": centro_custo,
                    "status": "APROVADA",
                    "protocolo": protocolo,
                }
                aprovacoes.append(registro)

                # Salva no estado.json a cada item concluido
                aprovadas_estado[numero] = registro
                salvar_estado(estado)

                logger.info(
                    "Fatura %s aprovada (CC=%s, protocolo=%s).",
                    numero,
                    centro_custo,
                    protocolo,
                )
            except Exception as exc:
                logger.error("Falha ao aprovar fatura %s: %s", numero, exc)
                # Garante que voltamos para o documento principal caso tenha falhado no iframe
                try:
                    driver.switch_to.default_content()
                except Exception:
                    pass

        salvar_csv(
            aprovacoes,
            COLUNAS_APROVACOES,
            settings.SAIDA_DIR / "portal_aprovacoes.csv",
        )
    finally:
        driver.quit()
        logger.info("Navegador Selenium encerrado (driver.quit()).")
