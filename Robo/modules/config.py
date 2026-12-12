from typing import Any

from config import settings


def formatar_valor(nome: str, valor: Any) -> str:
    """Formata o valor para exibicao, mascarando senhas e tokens."""
    if settings.eh_configuracao_sensivel(nome):
        return "****"
    return repr(valor) if isinstance(valor, str) else str(valor)


def exibir_configuracoes() -> None:
    """Imprime cada configuracao carregada com seu valor (segredos mascarados) e type()."""
    configs = settings.obter_configuracoes()

    print("CONFIGURACOES CARREGADAS DO ROBO")
    print("-" * 75)
    for nome, valor in configs.items():
        valor_exibido = formatar_valor(nome, valor)
        print(f"{nome:<22} = {valor_exibido:<38} | {type(valor)}")
    print("-" * 75)
