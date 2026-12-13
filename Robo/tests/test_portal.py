import pytest

from modules.portal import obter_centro_custo


@pytest.mark.parametrize(
    ("categoria", "esperado"),
    [
        ("Tecnologia", "CC-100"),
        ("Limpeza", "CC-200"),
        ("Logistica", "CC-300"),
        ("Escritorio", "CC-400"),
        ("Marketing", "CC-500"),
    ],
)
def test_obter_centro_custo_validos(categoria: str, esperado: str) -> None:
    assert obter_centro_custo(categoria) == esperado


def test_obter_centro_custo_invalido() -> None:
    with pytest.raises(ValueError):
        obter_centro_custo("Desconhecida")
