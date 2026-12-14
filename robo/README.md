# Robô de Contas a Pagar - ContaFacil BPO

Este é o robô em Python que eu fiz para automatizar o processo de Contas a Pagar da ContaFacil BPO. Ele limpa e valida lotes de pagamento, digita os aprovados no ERP desktop antigo, raspa o catálogo de preços, lê faturas em PDF convertendo dólar e euro para real, lança as faturas na API do ERP, aprova pendências no portal web e manda um resumo por e-mail para o gestor.

---

## Arquitetura

Para não deixar tudo num arquivo gigante, dividi o projeto por pastas e módulos dentro de robo/, cada um cuidando de uma parte do trabalho:

```text
robo/
├── main.py                  # Arquivo principal (abre o menu ou roda o comando direto)
├── config/
│   └── settings.py          # Lê o .env e converte os valores (str, int, float, bool, Path)
├── modules/
│   ├── config.py            # Mostra as configurações com type() e esconde senhas/tokens (****)
│   ├── logger.py            # Grava logs no terminal e em arquivo (1 MB, 3 backups) escondendo e-mails
│   ├── estado.py            # Salva o que já foi feito em estado/estado.json para não duplicar
│   ├── lote.py              # Limpa os CSVs de lote e aplica regras de CNPJ, alçada e Marketing
│   ├── desktop.py           # Digita os pagamentos APROVADO no ERP desktop com PyAutoGUI
│   ├── catalogo.py          # Raspa as páginas do catálogo respeitando robots.txt e Crawl-delay
│   ├── faturas.py           # Lê os PDFs com Regex, busca cotações em paralelo e gera o Excel
│   ├── erp.py               # Manda as faturas para a API do ERP usando fila, threads e retry no erro 503
│   └── email_resumo.py      # Junta os totais das etapas e envia o e-mail com o Excel em anexo
├── saida/                   # Onde ficam os CSVs, a planilha Excel e os prints de evidência
├── docs/
│   ├── PDD.md               # Documentação do processo (viabilidade, AS-IS/TO-BE e riscos)
│   └── USO_DE_IA.md         # Registro das perguntas feitas para IA
├── tests/                   # Testes automatizados com pytest
├── .env.example             # Modelo do .env só com os nomes das variáveis (sem senhas)
├── .gitignore
├── requirements.txt
└── README.md
```

### Como o fluxo funciona

```text
.env -> config/settings.py -> main.py
                                │
                                ├── 1. lote      -> lê dados/lotes/*.csv + fornecedores.xlsx -> saida/lote_resultado.csv
                                ├── 2. catalogo  -> lê /robots.txt e /catalogo/              -> saida/catalogo.csv
                                ├── 3. faturas   -> lê dados/faturas/*.pdf + cotação USD/EUR -> saida/relatorio_faturas.xlsx
                                ├── 4. erp       -> fila + 3 threads + retry 503 + estado    -> saida/lancamentos_erp.csv
                                ├── 5. portal    -> Selenium (login, Select, iframe, aba)    -> saida/portal_pendencias.csv
                                │                                                            -> saida/portal_aprovacoes.csv
                                └── 6. email     -> monta o resumo + anexa o Excel           -> envia pelo SMTP

Etapa desktop (roda separado com a janela do ERP aberta na tela):
main.py desktop -> lê os APROVADO de saida/lote_resultado.csv -> PyAutoGUI -> ERP Desktop + saida/evidencias/
```

---

## Como instalar

Entre na pasta robo/ e rode:

```powershell
# 1. Criar o ambiente virtual
python -m venv .venv

# 2. Ativar o ambiente virtual (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# 3. Instalar as bibliotecas do projeto
pip install -r requirements.txt
```

---

## Como configurar o .env

1. Faça uma cópia do arquivo .env.example e renomeie para .env dentro da pasta robo/.
2. Preencha os campos com as credenciais de teste do enunciado e coloque o seu RA em RA_ALUNO:
   - RA_ALUNO (vai na observação da aprovação no portal e no User-Agent do catálogo)
   - PORTAL_USER e PORTAL_SENHA
   - API_ERP_TOKEN
   - SMTP_HOST, SMTP_PORT, SMTP_USE_TLS, SMTP_USER, SMTP_SENHA, EMAIL_REMETENTE e EMAIL_DESTINATARIO
   - LIMITE_ALCADA (padrão 10000.00) e LIMITE_MARKETING (padrão 5000.00)


Para testar se o .env foi lido certinho (com os tipos corretos e senhas escondidas como ****):

```powershell
python main.py config
```

---

## Como executar

Antes de rodar as partes que acessam o portal, catálogo, API ou e-mail, abra um terminal na pasta raiz do repositório e suba o servidor de testes:

```powershell
python sistema/servidor.py --reset
```

Com o servidor rodando, abra outro terminal dentro da pasta robo/ e escolha o comando:

```powershell
python main.py                       # Abre o menu interativo
python main.py config                # Mostra as configurações, tipos e segredos mascarados
python main.py lote                  # Processa os lotes de pagamento
python main.py catalogo              # Raspa o catálogo de preços
python main.py faturas               # Lê os PDFs e cria relatorio_faturas.xlsx
python main.py erp                   # Lança as faturas na API do ERP
python main.py portal                # Extrai pendências e aprova faturas no portal
python main.py email                 # Envia o e-mail de resumo com o Excel em anexo
python main.py tudo                  # Roda lote, catalogo, faturas, erp, portal e email na ordem
python main.py tudo --limpar-estado  # Apaga estado/estado.json antes de rodar tudo do zero
```

Para rodar a parte do ERP desktop, abra a janela do ERP em outro terminal (python sistema/erp_desktop.py) e depois rode dentro de robo/:

```powershell
python main.py desktop
```

Para rodar os testes unitários (funcionam mesmo com o servidor e o ERP fechados):

```powershell
pytest -v
```

---

## Decisões e limitações

### Decisões técnicas

1. **Usar pyperclip + Ctrl+V no modules/desktop.py em vez de pyautogui.write()**
   - **Alternativa descartada:** digitar caractere por caractere com pyautogui.write().
   - **Motivo:** nos testes no Windows com teclado brasileiro (ABNT2), o pyautogui.write() erra caracteres como a barra /, que aparece tanto no CNPJ (00.000.000/0000-00) quanto no vencimento (dd/mm/aaaa). Colar com Ctrl+V depois de selecionar o campo (Ctrl+A) continua sendo interação 100% via teclado pelo PyAutoGUI e evitou erros de digitação.

2. **Usar pypdf em vez de pdfplumber para extrair texto das faturas em modules/faturas.py**
   - **Alternativa descartada:** pdfplumber.
   - **Motivo:** os 3 leiautes de PDF da ContaFacil são de texto simples (não têm tabelas complexas onde eu precisaria ler linhas/colunas por coordenada). O pypdf extrai todo o texto rápido para aplicar as Regex e traz menos dependências.

3. **Centralizar os comandos num dicionário COMANDOS no main.py em vez de if/elif duplicados**
   - **Alternativa descartada:** fazer uma cadeia de if/elif para sys.argv e outra igual dentro do while True do menu interativo.
   - **Motivo:** com o dicionário COMANDOS guardando (descricao, funcao), tanto o menu quanto a linha de comando leem a mesma estrutura e chamam o mesmo executar_comando() com try/except. Assim não corro o risco de atualizar um lugar e esquecer o outro.

### Limitações conhecidas e como eu corrigiria

1. **A etapa desktop.py depende de ninguém mexer no computador e pode perder o foco em erros diferentes**
   - **Limitação:** como o PyAutoGUI controla o teclado e o mouse de verdade, se alguém clicar em outra janela durante os lançamentos no erp_desktop.py, o robô vai digitar no lugar errado. Além disso, o desktop ainda não salva no estado.json quais pagamentos já foram lançados, e para voltar ao primeiro campo depois de um erro de duplicidade eu usei 2 TABs fixos (que funcionam só quando o foco ficou em Vencimento).
   - **Como corrigiria:** eu guardaria os IDs já lançados no estado.json para não tentar digitar duas vezes, e usaria busca por imagem (locateOnScreen) para clicar direto no primeiro campo antes de cada pagamento, em vez de depender só da contagem de TABs.

2. **A leitura de PDFs em faturas.py só funciona com texto e com os 3 modelos conhecidos**
   - **Limitação:** se chegar um PDF escaneado como foto (sem texto selecionável) ou uma fatura de um fornecedor novo com palavras diferentes das que coloquei nas expressões regulares (como Numero, Doc No. ou Total), o robô não consegue ler e manda tudo para a aba pendencias.
   - **Como corrigiria:** eu adicionaria uma biblioteca de leitura de texto em imagem (OCR) para quando o pypdf retornar texto vazio, e deixaria mais padrões de busca preparados para novos formatos de fatura.

3. **Se o servidor for resetado sem usar --limpar-estado, o estado.json fica desatualizado**
   - **Limitação:** o robô confia no arquivo estado/estado.json para saber o que já foi lançado no ERP ou aprovado no portal. Se alguém apagar os registros no servidor e rodar o robô de novo sem o --limpar-estado, ele vai pular esses itens achando que já estão lá.
   - **Como corrigiria:** antes de pular um item que está no estado.json, o ideal seria consultar o próprio ERP ou portal para confirmar se aquele registro realmente ainda existe lá, ou avisar no log quando o estado local tiver registros antigos.