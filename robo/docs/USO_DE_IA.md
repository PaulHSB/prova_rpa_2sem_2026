*Pergunta*: O que são variáveis de ambiente em python e como usá-las?
*O que aproveitei*: Elas funcionam com uma chave e um valor. São escritas em maiúsculas. Servem para, assim como neste projeto, armazenar e carregar configurações. E para acessá-las usamos a bibliotaca os.

*Pergunta*: Como utilizar a biblioteca pathlib para montar caminhos de diretórios ?
*O que aproveitei*: Aprendi os parâmetro e como usar path, __file__ que referencia o arquivo atual,. parent. resolve que traz o caminho da desde a raiz.

*Pergunta*: O que é o sys arvg e para que serve ?
*O que aproveitei*: Ele serve para passar os comando no terminal sem precisar usar o input. Usei para fazer os comandos não supervisionados. Entendi que ele guarda eles em uma lista sys.argv[] onde o main.py é o índice 0.

*Pergunta*: Para que serve a biblioteca pyperclip ?
*O que aproveitei*: Pode ser usada para copiar e colar textos salvos na área de tranferência.

*Pergunta*: Posso usar um dicionário com o nome do comando como chave e uma tupla com descrição e função como valor para montar o menu e o terminal sem repetir if/elif?
*O que aproveitei*: Vi que em Python dá para guardar a própria função dentro de um dicionário sem os parênteses e chamar depois. Com isso criei o dicionário COMANDOS no main.py e reutilizei a mesma estrutura tanto no menu interativo quanto no sys.argv.

*Pergunta*: Qual o jeito mais seguro de transformar texto do .env em booleano e aceitar tanto caminho relativo quanto absoluto no Path?
*O que aproveitei*: Entendi que bool("false") em Python dá True porque a string não está vazia, então fiz uma função que compara o texto em minúsculo com uma tupla de palavras aceitas. Para os caminhos, aprendi a checar com is_absolute() e juntar com BASE_DIR quando for relativo.

*Pergunta*: Como mascarar senhas e tokens na hora de exibir as configurações sem ter que colocar o nome de cada variável no if?
*O que aproveitei*: Aproveitei a ideia de guardar palavras-chave como SENHA e TOKEN numa tupla e checar com any() se alguma aparece no nome da variável em maiúsculo. Assim qualquer segredo novo que eu criar já sai como **** sozinho.

*Pergunta*: Como faço para mascarar e-mails automaticamente em todas as mensagens de log sem precisar chamar uma função em cada logger.info()?
*O que aproveitei*: Descobri que dá para criar uma função de filtro e ligar ela no handler com addFilter(). Aí eu passo o regex no record.msg e no record.args, e qualquer e-mail que passar pelo log já sai mascarado automaticamente.

*Pergunta*: Quando dou break no meio de um for por causa de um erro crítico, como consigo pegar o resto das linhas do lote para marcar como NAO_PROCESSADO?
*O que aproveitei*: Usei enumerate() para guardar o índice da linha onde deu erro antes do break. Depois do loop, fiz um fatiamento da lista a partir de indice + 1 para percorrer só o que sobrou e gravar o status.

*Pergunta*: Por que o pyautogui.write() está errando a barra "/" do CNPJ e da data no Windows e como resolver isso?
*O que aproveitei*: Entendi que o write() tem problema com teclado ABNT2. Resolvi copiando o texto com pyperclip.copy() e colando com hotkey("ctrl", "a") e hotkey("ctrl", "v"), que funcionou sem errar nenhum caractere.

*Pergunta*: Como converter valores em texto para float quando alguns vêm no padrão brasileiro (1.500,00) e outros no padrão americano (1,200.00)?
*O que aproveitei*: Aprendi a olhar qual separador aparece por último usando rfind(). Se a vírgula estiver depois do ponto, ela é decimal e eu removo os pontos; se o ponto vier por último, removo as vírgulas. Resolveu os três modelos de fatura.

*Pergunta*: Minha regex para pegar a data de emissão ("Date") também está pegando o "Due date" das faturas em inglês, como evito isso?
*O que aproveitei*: Descobri o lookbehind negativo (?<!Due\s) antes de Date, que faz a regex ignorar a palavra quando tem "Due " logo antes. Ficou bem mais simples do que tentar filtrar depois no código.

*Pergunta*: Como faço para encerrar threads que ficam num while True pegando itens de uma queue.Queue sem travar o programa no final?
*O que aproveitei*: Aprendi o truque de colocar None na fila (um para cada worker) depois de enfileirar as faturas. Quando a thread pega None ela dá return e sai do loop, e no fim eu uso fila.join() e thread.join() para esperar tudo terminar.

*Pergunta*: Como usar WebDriverWait quando preciso esperar algo que não tem pronto no expected_conditions, como o texto da página mudar ou um select carregar opções?
*O que aproveitei*: Descobri que o wait.until() aceita uma função lambda que recebe o driver e retorna True ou False. Usei isso para esperar o select ter mais de uma opção e para confirmar que o texto de #info-pagina mudou depois de clicar em próxima.

*Pergunta*: Se der erro no meio da aprovação dentro de um iframe ou na nova aba do comprovante, como evito que o robô quebre nas próximas faturas?
*O que aproveitei*: Usei um try/finally na leitura da nova aba para sempre fechar com driver.close() e voltar para a aba original. No loop de aprovações também coloquei um switch_to.default_content() no except para não ficar preso dentro do iframe.

*Pergunta*: Qual maintype e subtype preciso passar no add_attachment() do EmailMessage para anexar uma planilha Excel (.xlsx)?
*O que aproveitei*: Peguei o tipo MIME certinho do Excel (maintype="application" e subtype="vnd.openxmlformats-officedocument.spreadsheetml.sheet") e vi que preciso abrir o arquivo em modo "rb" antes de anexar.
