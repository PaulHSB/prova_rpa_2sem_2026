import sys
from typing import Callable

from modules.config import exibir_configuracoes
from modules.desktop import executar_desktop
from modules.lote import executar_lotes
from modules.portal import executar_portal


def _nao_implementado(nome: str) -> Callable[[], None]:
    def _executar() -> None:
        print(f"Comando '{nome}' ainda nao foi implementado.")
    return _executar


COMANDOS: dict[str, tuple[str, Callable[[], None]]] = {
    "config": ("Mostrar configuracoes carregadas", exibir_configuracoes),
    "lote": ("Processar lotes de pagamento", executar_lotes),
    "desktop": ("Lancar pagamentos aprovados no ERP desktop", executar_desktop),
    "catalogo": ("Raspar catalogo de precos", _nao_implementado("catalogo")),
    "faturas": ("Ler faturas PDF e gerar relatorio Excel", _nao_implementado("faturas")),
    "erp": ("Lancar faturas na API do ERP", _nao_implementado("erp")),
    "portal": ("Extrair pendencias e aprovar faturas no portal", executar_portal),
    "email": ("Enviar resumo da execucao por e-mail", _nao_implementado("email")),
    "tudo": ("Executar fluxo completo", _nao_implementado("tudo")),
}


def executar_comando(comando: str) -> int:
    entrada = COMANDOS.get(comando.lower())
    if entrada is None:
        print(f"Erro: comando '{comando}' desconhecido.")
        print(f"Comandos disponiveis: {', '.join(COMANDOS.keys())}")
        return 1

    _, funcao = entrada
    try:
        funcao()
        return 0
    except Exception as exc:
        print(f"Erro ao executar '{comando}': {exc}")
        return 1


def menu_interativo() -> int:
    lista_comandos = list(COMANDOS.items())

    while True:
        print("\n=== ROBO CONTAS A PAGAR - CONTAFACIL BPO ===")
        for indice, (nome, (descricao, _)) in enumerate(lista_comandos, start=1):
            print(f"{indice} - {nome:<10} ({descricao})")
        print("0 - Sair")

        try:
            escolha = input("\nEscolha uma opcao: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nEncerrando.")
            return 0

        if escolha == "0":
            print("Saindo...")
            return 0

        if escolha.isdigit():
            idx = int(escolha) - 1
            if 0 <= idx < len(lista_comandos):
                nome_cmd = lista_comandos[idx][0]
                executar_comando(nome_cmd)
                continue

        print("Opcao invalida. Tente novamente.")


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        return menu_interativo()
    return executar_comando(args[0])


if __name__ == "__main__":
    sys.exit(main())
