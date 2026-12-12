from pathlib import Path

import pytest

from modules.logger import mascarar_email, mascarar_emails_no_texto
from modules.lote import (
    formatar_cnpj,
    ler_arquivo_lote,
    normalizar_data,
    normalizar_valor,
    processar_linhas_lote,
    validar_cnpj,
)


# ---------------------------------------------------------------------------
# Validacao e formatacao de CNPJ
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "cnpj",
    [
        "11.222.333/0001-81",
        "11222333000181",
        " 22333444000181 ",
        "55.666.777/0001-81",
        "88.999.000/0001-98",
    ],
)
def test_validar_cnpj_validos(cnpj: str) -> None:
    assert validar_cnpj(cnpj) is True


@pytest.mark.parametrize(
    "cnpj",
    [
        "11.222.333/0001-00",  # digitos verificadores invalidos
        "12.345.678/0001",     # menos de 14 digitos
        "1122233300018199",    # mais de 14 digitos
        "00.000.000/0000-00",  # todos os digitos iguais
        "11.111.111/1111-11",  # todos os digitos iguais
        "",
        "abc",
    ],
)
def test_validar_cnpj_invalidos(cnpj: str) -> None:
    assert validar_cnpj(cnpj) is False


def test_formatar_cnpj() -> None:
    assert formatar_cnpj("11222333000181") == "11.222.333/0001-81"
    assert formatar_cnpj(" 22.333.444/0001-81 ") == "22.333.444/0001-81"


# ---------------------------------------------------------------------------
# Normalizacao de valor
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("1.250,00", 1250.00),
        ("R$ 12.500,00", 12500.00),
        ("  830.40 ", 830.40),
        ("450,9", 450.90),
        ("10000.00", 10000.00),
        ("R$ 10.000,01", 10000.01),
        ("-50,00", -50.00),
        ("0,00", 0.00),
    ],
)
def test_normalizar_valor_validos(entrada: str, esperado: float) -> None:
    assert normalizar_valor(entrada) == esperado


@pytest.mark.parametrize(
    "entrada",
    [
        "",
        "   ",
        "R$",
        "R$   ",
        "abc",
        "1.250.00",
        "NaN",
        "inf",
    ],
)
def test_normalizar_valor_invalidos(entrada: str) -> None:
    assert normalizar_valor(entrada) is None


# ---------------------------------------------------------------------------
# Normalizacao de data
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        ("05/12/2026", "05/12/2026"),
        ("2026-12-06", "06/12/2026"),
        (" 2026-01-09 ", "09/01/2026"),
    ],
)
def test_normalizar_data_validas(entrada: str, esperado: str) -> None:
    assert normalizar_data(entrada) == esperado


@pytest.mark.parametrize(
    "entrada",
    [
        "",
        "31/02/2026",
        "2026/12/06",
        "06-12-2026",
        "data-invalida",
    ],
)
def test_normalizar_data_invalidas(entrada: str) -> None:
    assert normalizar_data(entrada) is None


# ---------------------------------------------------------------------------
# Regras de negocio do lote
# ---------------------------------------------------------------------------
def test_processar_lote_regras_e_continue() -> None:
    categorias = {
        "11222333000181": "Tecnologia",
        "55666777000181": "Marketing",
        "88999000000198": "Marketing",
    }
    linhas = [
        {
            "id_pagamento": "PG-1",
            "cnpj_fornecedor": "11222333000181",
            "valor": "1.250,00",
            "vencimento": "2026-12-05",
        },
        {
            "id_pagamento": "PG-2",
            "cnpj_fornecedor": " 11.222.333/0001-00 ",
            "valor": "300,00",
            "vencimento": "06/12/2026",
        },
        {
            "id_pagamento": "PG-3",
            "cnpj_fornecedor": "11.222.333/0001-81",
            "valor": "R$ 10.000,01",
            "vencimento": "07/12/2026",
        },
        {
            "id_pagamento": "PG-4",
            "cnpj_fornecedor": "55666777000181",
            "valor": "6000.00",
            "vencimento": "08/12/2026",
        },
        {
            "id_pagamento": "PG-5",
            "cnpj_fornecedor": "88.999.000/0001-98",
            "valor": "5000.00",
            "vencimento": "09/12/2026",
        },
        {
            # CNPJ valido mas fora do cadastro de fornecedores: nao cai na regra Marketing
            "id_pagamento": "PG-6",
            "cnpj_fornecedor": "33.444.555/0001-81",
            "valor": "8000.00",
            "vencimento": "10/12/2026",
        },
    ]

    resultado = processar_linhas_lote(
        nome_lote="lote_teste",
        linhas=linhas,
        categorias_por_cnpj=categorias,
        limite_alcada=10000.00,
        limite_marketing=5000.00,
    )

    assert [r["status"] for r in resultado] == [
        "APROVADO",
        "REJEITADO_CADASTRO",
        "AUDITORIA",
        "AUDITORIA",
        "APROVADO",
        "APROVADO",
    ]
    # CNPJ valido sai mascarado e data em dd/mm/aaaa
    assert resultado[0]["cnpj"] == "11.222.333/0001-81"
    assert resultado[0]["vencimento"] == "05/12/2026"
    assert resultado[0]["valor"] == "1250.00"
    # REJEITADO_CADASTRO mantem o CNPJ original sem espacos nas pontas
    assert resultado[1]["cnpj"] == "11.222.333/0001-00"


def test_processar_lote_break_em_erro_critico() -> None:
    linhas = [
        {
            "id_pagamento": "PG-1",
            "cnpj_fornecedor": "11.222.333/0001-81",
            "valor": "500,00",
            "vencimento": "05/12/2026",
        },
        {
            "id_pagamento": "PG-2",
            "cnpj_fornecedor": "22.333.444/0001-81",
            "valor": "-10,00",
            "vencimento": "06/12/2026",
        },
        {
            "id_pagamento": "PG-3",
            "cnpj_fornecedor": "33.444.555/0001-81",
            "valor": "100,00",
            "vencimento": "07/12/2026",
        },
    ]

    resultado = processar_linhas_lote(
        nome_lote="lote_erro",
        linhas=linhas,
        categorias_por_cnpj={},
        limite_alcada=10000.00,
        limite_marketing=5000.00,
    )

    assert [r["status"] for r in resultado] == [
        "APROVADO",
        "ERRO_CRITICO",
        "NAO_PROCESSADO",
    ]
    assert resultado[1]["cnpj"] == ""
    assert resultado[2]["valor"] == ""


def test_processar_lote_mudanca_limite_alcada() -> None:
    linhas = [
        {
            "id_pagamento": "PG-1",
            "cnpj_fornecedor": "11.222.333/0001-81",
            "valor": "2500.00",
            "vencimento": "05/12/2026",
        },
    ]

    aprovado = processar_linhas_lote(
        nome_lote="lote_alcada",
        linhas=linhas,
        categorias_por_cnpj={},
        limite_alcada=3000.00,
        limite_marketing=5000.00,
    )
    auditoria = processar_linhas_lote(
        nome_lote="lote_alcada",
        linhas=linhas,
        categorias_por_cnpj={},
        limite_alcada=2000.00,
        limite_marketing=5000.00,
    )

    assert aprovado[0]["status"] == "APROVADO"
    assert auditoria[0]["status"] == "AUDITORIA"


def test_ler_arquivo_lote_ausente_nao_derruba_robo(tmp_path: Path) -> None:
    caminho_inexistente = tmp_path / "nao_existe.csv"
    linhas = ler_arquivo_lote(caminho_inexistente)
    assert linhas == []


def test_mascarar_email_lgpd() -> None:
    assert mascarar_email("financeiro@empresa.com.br") == "f***@empresa.com.br"
    texto = "Contato: cobranca@deltapapel.com.br enviado"
    assert mascarar_emails_no_texto(texto) == "Contato: c***@deltapapel.com.br enviado"
