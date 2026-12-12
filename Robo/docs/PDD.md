# PDD - Documentação do Processo de Contas a Pagar (ContaFacil BPO)

## 1. Sobre o processo

A ContaFacil BPO cuida do financeiro (Contas a Pagar) de outras empresas. Hoje a equipe gasta bastante tempo fazendo tarefas repetitivas na mão: conferir planilhas de lotes, digitar pagamentos num ERP desktop antigo, copiar preços do catálogo, ler PDFs de faturas para montar planilha no Excel, lançar essas faturas no sistema, aprovar pendências no portal web e mandar o resumo por e-mail para o gestor.

A ideia deste robô é automatizar as partes repetitivas que seguem regras fixas e deixar para o pessoal do financeiro só o que precisa de análise humana (como valores muito altos, arquivos com problema ou dados errados).

---

## 2. Matriz de viabilidade

Para decidir o que vale a pena automatizar, avaliei cada etapa do processo usando os critérios vistos em aula (regras claras, dados estruturados, volume, repetição e estabilidade do sistema), com notas simples de **Baixo**, **Médio** e **Alto**:

### 1. Processar lotes (`lote`)
- **Regras claras:** Alto
- **Dados estruturados:** Médio (o CSV vem sujo, mas dá para limpar)
- **Volume:** Alto
- **Repetição:** Alto
- **Estabilidade do sistema:** Alto (arquivos locais)
- **Decisão:** Automatizar
- **Justificativa:** As regras de validação (CNPJ, valor, alçada e Marketing) são bem definidas e o processo se repete em vários arquivos.

### 2. Lançar no ERP Desktop (`desktop`)
- **Regras claras:** Alto
- **Dados estruturados:** Alto (lê o CSV já limpo)
- **Volume:** Médio
- **Repetição:** Alto
- **Estabilidade do sistema:** Médio (tela desktop antiga)
- **Decisão:** Automatizar
- **Justificativa:** Como o ERP antigo não tem API, dá para automatizar com PyAutoGUI ativando a janela antes, usando `FAILSAFE`, `PAUSE` e tirando prints de evidência.

### 3. Raspar catálogo (`catalogo`)
- **Regras claras:** Alto
- **Dados estruturados:** Alto (HTML com padrão fixo)
- **Volume:** Médio
- **Repetição:** Médio
- **Estabilidade do sistema:** Alto
- **Decisão:** Automatizar
- **Justificativa:** É só percorrer as páginas seguindo o botão "Próxima" e pegar SKU, nome, fornecedor e preço, respeitando o `robots.txt`.

### 4. Ler faturas PDF e gerar Excel (`faturas`)
- **Regras claras:** Alto
- **Dados estruturados:** Médio (3 modelos de PDF diferentes)
- **Volume:** Alto
- **Repetição:** Alto
- **Estabilidade do sistema:** Alto
- **Decisão:** Automatizar
- **Justificativa:** Apesar de serem 3 layouts de PDF, todos seguem padrões que dá para extrair com Regex. O que der erro vai para a aba de pendências sem travar o robô.

### 5. Lançar faturas na API do ERP (`erp`)
- **Regras claras:** Alto
- **Dados estruturados:** Alto (JSON)
- **Volume:** Alto
- **Repetição:** Alto
- **Estabilidade do sistema:** Médio (dá erro 503 às vezes)
- **Decisão:** Automatizar
- **Justificativa:** Por ser API REST, dá para usar fila (`Queue`) com threads e fazer retry automático quando vier erro `503`.

### 6. Extrair e aprovar no Portal (`portal`)
- **Regras claras:** Alto
- **Dados estruturados:** Alto (tabela e formulário web)
- **Volume:** Médio
- **Repetição:** Alto
- **Estabilidade do sistema:** Alto
- **Decisão:** Automatizar (até a alçada)
- **Justificativa:** O robô consegue fazer login, ler a tabela paginada e aprovar faturas dentro do limite usando Selenium. Acima do limite fica para um humano.

### 7. Enviar resumo por e-mail (`email`)
- **Regras claras:** Alto
- **Dados estruturados:** Alto
- **Volume:** Baixo
- **Repetição:** Alto
- **Estabilidade do sistema:** Alto
- **Decisão:** Automatizar
- **Justificativa:** Depois que o robô já gerou os arquivos de saída, montar o resumo e anexar o Excel via `smtplib` é rápido e evita esquecimento.

### 8. Analisar exceções, auditorias e valores altos
- **Regras claras:** Baixo
- **Dados estruturados:** Baixo
- **Volume:** Baixo
- **Repetição:** Baixo
- **Estabilidade do sistema:** Não se aplica
- **Decisão:** Não automatizar
- **Justificativa:** Quando uma fatura passa do limite, tem número duplicado, PDF quebrado ou CNPJ errado, precisa de uma pessoa para conferir e falar com o fornecedor ou gestor.

---

## 3. Fluxo AS-IS (como é hoje) e TO-BE (com o robô)

### 3.1 AS-IS (passo a passo humano)
1. O analista abre os arquivos `lote_01.csv`, `lote_02.csv` e `lote_03.csv`, limpa espaços e formatos de valor/data na mão, confere os CNPJs e olha `fornecedores.xlsx` para checar quem é de Marketing.
2. Depois abre o ERP desktop e digita um por um os pagamentos aprovados.
3. Acessa o catálogo de preços no navegador e copia os produtos e preços promocionais para uma planilha.
4. Abre cada fatura em PDF, copia os dados para o Excel, consulta a cotação do dólar e do euro no dia e faz a conta para reais.
5. Cadastra as faturas no ERP (e tenta de novo na mão quando o sistema dá erro).
6. Entra no Portal de Fornecedores, passa página por página vendo as pendências, escolhe o centro de custo de cada fatura, escreve a observação, confirma o alerta e anota o protocolo do comprovante.
7. No final, conta tudo e manda um e-mail para o gestor com a planilha anexada.

### 3.2 TO-BE (passo a passo do robô)
1. O usuário executa `python main.py` (para usar o menu interativo) ou `python main.py <comando>` / `python main.py tudo`.
2. **Etapa `lote`**: o robô lê os CSVs de entrada, normaliza valores, datas e CNPJs, aplica as regras em ordem e gera `Robo/saida/lote_resultado.csv`.
3. **Etapa `desktop`**: com o ERP desktop aberto, o robô ativa a janela, tira print antes, digita apenas os registros `APROVADO` via PyAutoGUI e tira print no final.
4. **Etapa `catalogo`**: o robô lê o `/robots.txt`, respeita o `Crawl-delay`, percorre todas as páginas do catálogo e salva `Robo/saida/catalogo.csv`.
5. **Etapa `faturas`**: o robô lê os PDFs com Regex, busca as cotações de USD e EUR em paralelo (`asyncio`), cruza com `fornecedores.xlsx`, separa pendências e anomalias e gera `Robo/saida/relatorio_faturas.xlsx`.
6. **Etapa `erp`**: o robô coloca as faturas numa fila (`queue.Queue`), usa workers em threads para enviar via `POST` na API com retry em caso de erro `503`, salva o progresso em `estado/estado.json` e gera `Robo/saida/lancamentos_erp.csv`.
7. **Etapa `portal`**: o robô entra no portal com Selenium (`WebDriverWait`), extrai todas as pendências (`portal_pendencias.csv`), aprova apenas as que estão dentro de `LIMITE_ALCADA` (selecionando centro de custo, preenchendo o iframe, aceitando o `confirm` e pegando o protocolo na nova aba) e gera `portal_aprovacoes.csv`.
8. **Etapa `email`**: o robô lê os resultados gerados, monta o resumo com as quantidades e envia o e-mail para o gestor com `relatorio_faturas.xlsx` em anexo.

---

## 4. Regras de negócio e exceções

### O que o robô decide sozinho
- **Nos lotes (`lote`)**:
  - Remove espaços extras, limpa `R$` e converte valores para 2 casas decimais com ponto (`1250.00`), padroniza datas para `dd/mm/aaaa` e coloca máscara no CNPJ válido (`00.000.000/0000-00`).
  - Marca como `APROVADO` quando o valor é válido e maior que zero, o CNPJ passa na validação dos 2 dígitos verificadores, o valor é `<= LIMITE_ALCADA` e (se for de `Marketing`) `<= LIMITE_MARKETING`.
- **No catálogo (`catalogo`)**: usa o preço promocional se existir; se não existir, usa o preço regular.
- **Nas faturas (`faturas`)**: extrai os dados por Regex, converte USD/EUR para reais usando o `bid` da API (`BRL` usa cotação `1`) e monta o resumo por fornecedor.
- **Na API do ERP (`erp`)**: trata `201` como `LANCADO`, `409` como `JA_LANCADO`, `400`/`401` como `FALHA` (sem tentar de novo) e repete em `503` ou erro de conexão até `MAX_RETRIES`.
- **No portal (`portal`)**: aprova automaticamente faturas com `valor <= LIMITE_ALCADA`, escolhendo o centro de custo pela categoria (`Tecnologia -> CC-100`, `Limpeza -> CC-200`, `Logistica -> CC-300`, `Escritorio -> CC-400`, `Marketing -> CC-500`).

### O que o robô devolve para um humano
- **Nos lotes (`lote_resultado.csv`)**:
  - `ERRO_CRITICO`: valor vazio, não numérico ou `<= 0`. O robô para aquele lote (`break`) para não continuar processando um arquivo com problema grave.
  - `NAO_PROCESSADO`: todas as linhas que vinham depois de um `ERRO_CRITICO` no mesmo lote.
  - `REJEITADO_CADASTRO`: CNPJ inválido (não tem 14 dígitos ou os dígitos verificadores não batem). Um analista precisa conferir o CNPJ do fornecedor.
  - `AUDITORIA`: pagamento acima de `LIMITE_ALCADA` (padrão `10000.00`) ou fornecedor da categoria `Marketing` com valor acima de `LIMITE_MARKETING` (padrão `5000.00`). Vai para análise humana.
- **Nas faturas (`relatorio_faturas.xlsx`)**:
  - Aba `pendencias`: `ARQUIVO_ILEGIVEL` (PDF não abre), `CAMPO_AUSENTE:<campo>` (faltou algum dado obrigatório no PDF) e `FORNECEDOR_NAO_CADASTRADO` (CNPJ/NIF não existe em `fornecedores.xlsx`).
  - Aba `anomalias`: a fatura entra na planilha, mas fica sinalizada para atenção humana nos casos de `NUMERO_DUPLICADO` (mesmo número em mais de um PDF), `VENCIMENTO_ANTES_EMISSAO` e `VALOR_ACIMA_ALCADA` (`valor_brl > LIMITE_ALCADA`).
- **No portal (`portal_aprovacoes.csv`)**:
  - `AGUARDANDO_HUMANO`: qualquer fatura com `valor > LIMITE_ALCADA` não é aprovada pelo robô e fica esperando aprovação manual.

---

## 5. Sistemas, credenciais e entradas/saídas

As senhas e tokens nunca ficam escritos no código nem aqui na documentação; tudo vem do arquivo `.env` (que está no `.gitignore`).

### `config`
- **Sistema usado:** Ambiente local
- **Variáveis / Credenciais (`.env`):** Todas as variáveis do `.env`
- **Entradas:** Arquivo `.env` / variáveis de ambiente
- **Saídas:** Impressão das configurações no terminal com `type()` e senhas/tokens mascarados (`****`)

### `lote`
- **Sistema usado:** Arquivos locais
- **Variáveis / Credenciais (`.env`):** `DADOS_DIR`, `LIMITE_ALCADA`, `LIMITE_MARKETING`
- **Entradas:** `dados/lotes/lote_01.csv`, `lote_02.csv`, `lote_03.csv` e `dados/fornecedores.xlsx`
- **Saídas:** `Robo/saida/lote_resultado.csv` e logs em `Robo/saida/logs/robo.log`

### `desktop`
- **Sistema usado:** ERP Legado Desktop (Tkinter)
- **Variáveis / Credenciais (`.env`):** Não usa senha
- **Entradas:** `Robo/saida/lote_resultado.csv` (apenas linhas com status `APROVADO`)
- **Saídas:** Lançamentos digitados no ERP + prints de evidência em `Robo/saida/evidencias/`

### `catalogo`
- **Sistema usado:** Catálogo Web (`URL_CATALOGO`)
- **Variáveis / Credenciais (`.env`):** Não usa senha (`RA_ALUNO` vai no `User-Agent`)
- **Entradas:** `/robots.txt` e páginas HTML de `/catalogo/`
- **Saídas:** `Robo/saida/catalogo.csv`

### `faturas`
- **Sistema usado:** API de Cotação (`URL_API_COTACAO`) + arquivos locais
- **Variáveis / Credenciais (`.env`):** `TIMEOUT_SEGUNDOS`, `LIMITE_ALCADA`
- **Entradas:** `dados/faturas/*.pdf`, `dados/fornecedores.xlsx` e cotações `USD-BRL` / `EUR-BRL`
- **Saídas:** `Robo/saida/relatorio_faturas.xlsx` (4 abas: `faturas`, `pendencias`, `resumo_fornecedor`, `anomalias`)

### `erp`
- **Sistema usado:** API do ERP (`URL_API_ERP`)
- **Variáveis / Credenciais (`.env`):** `API_ERP_TOKEN`, `MAX_RETRIES`, `TIMEOUT_SEGUNDOS`
- **Entradas:** Aba `faturas` do `relatorio_faturas.xlsx` e `Robo/estado/estado.json`
- **Saídas:** `Robo/saida/lancamentos_erp.csv` e `Robo/estado/estado.json` atualizado

### `portal`
- **Sistema usado:** Portal de Fornecedores (`URL_PORTAL`)
- **Variáveis / Credenciais (`.env`):** `PORTAL_USER`, `PORTAL_SENHA`, `RA_ALUNO`, `LIMITE_ALCADA`
- **Entradas:** Telas do portal e `Robo/estado/estado.json`
- **Saídas:** `Robo/saida/portal_pendencias.csv`, `Robo/saida/portal_aprovacoes.csv` e `Robo/estado/estado.json` atualizado

### `email`
- **Sistema usado:** Servidor SMTP (`SMTP_HOST:SMTP_PORT`)
- **Variáveis / Credenciais (`.env`):** `SMTP_USER`, `SMTP_SENHA`, `SMTP_USE_TLS`, `EMAIL_REMETENTE`, `EMAIL_DESTINATARIO`
- **Entradas:** Arquivos gerados em `Robo/saida/` + `relatorio_faturas.xlsx`
- **Saídas:** E-mail enviado ao gestor com o resumo e a planilha em anexo

---

## 6. Controles e riscos

### 6.1 Limite de alçada e quem define
O `LIMITE_ALCADA` (padrão `10000.00`) e o `LIMITE_MARKETING` (padrão `5000.00`) servem para limitar até quanto o robô pode aprovar sozinho. Quem define esses valores **não é quem programa o robô**, e sim o gestor financeiro ou a diretoria da ContaFacil BPO (de acordo com o contrato de cada cliente). Por isso eles ficam configurados no `.env`, onde podem ser alterados sem precisar mexer no código.

### 6.2 Segregação de funções (o robô que lança também aprova?)
Sim, do jeito que o fluxo está montado hoje, o mesmo robô que lança os pagamentos e faturas (`desktop` e `erp`) também faz a aprovação no portal (`portal`).

- **Qual é o risco disso?**  
  Se houver um erro no robô, um arquivo errado ou alguém tentar fraudar uma fatura com valor abaixo do limite de alçada, não existe uma segunda pessoa (ou outro sistema) conferindo antes da aprovação. Além disso, se alguém conseguir acesso ao ambiente do robô, teria permissão tanto para lançar quanto para aprovar pagamentos.
- **O que eu recomendaria à empresa:**
  1. Usar **usuários/credenciais separados**: uma conta só para lançar no ERP e outra só para aprovar no portal.
  2. Manter a aprovação automática do robô apenas para valores menores (dentro da alçada definida pelo gestor) e obrigar aprovação humana para qualquer valor alto ou com anomalia.
  3. Ter um analista do financeiro fazendo uma conferência diária dos relatórios (`lote_resultado.csv`, `lancamentos_erp.csv`, `portal_aprovacoes.csv`) e dos protocolos gerados.

### 6.3 Duplicidade entre execuções e interrupção no meio
Para evitar pagar ou lançar a mesma coisa duas vezes se o robô rodar de novo ou cair no meio (por `Ctrl+C` ou queda de rede), o progresso é salvo em `Robo/estado/estado.json` **a cada item concluído**, e não só no final.

- Se o robô for interrompido e iniciado de novo, ele lê o `estado.json` e continua de onde parou.
- Na segunda execução do `erp`, o que já estava no estado fica como `JA_LANCADO` com `tentativas = 0`, sem mandar outro `POST`.
- No `portal`, o que já foi aprovado não é aprovado de novo e mantém o `centro_custo` e o `protocolo` salvos.
- Quando for necessário rodar tudo do zero (por exemplo, depois de resetar o servidor de testes), usa-se `python main.py tudo --limpar-estado` para apagar o `estado.json` antes.

### 6.4 E se o `estado.json` e o sistema ficarem diferentes (divergência)?
Podem acontecer dois casos:

1. **O `estado.json` diz que já foi lançado/aprovado, mas no ERP ou Portal o registro não existe** (por exemplo, o servidor foi resetado ou alguém apagou o lançamento lá):  
   Nesse caso, o robô vai confiar no arquivo local e pular o item achando que já foi feito, deixando o pagamento sem lançar no sistema. Para resolver isso, quando o sistema for resetado é preciso rodar com `--limpar-estado`, e no dia a dia o financeiro deve conferir o relatório do robô com o que realmente entrou no ERP/Portal.

2. **O registro já entrou no ERP ou Portal, mas o robô caiu antes de conseguir salvar no `estado.json`**:  
   - Na API do ERP, quando o robô rodar de novo e tentar enviar o `POST`, a API devolve erro `409` (já lançado), então o robô entende que já existe, marca como `JA_LANCADO` e não duplica.
   - No Portal, a fatura já aprovada não vai mais aparecer na lista de pendências, evitando aprovar duas vezes (se o protocolo não tiver ficado salvo antes da queda, o analista consulta direto no portal).

### 6.5 Logs e LGPD
Os logs ficam salvos em `Robo/saida/logs/robo.log` (com rotação de 1 MB e 3 backups) e nunca gravam senhas ou tokens. E-mails de contato também são mascarados antes de ir para o log para respeitar a LGPD.
