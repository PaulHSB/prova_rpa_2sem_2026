import pytest

from modules.faturas import (
    detectar_anomalias,
    extrair_campos_fatura,
    montar_resumo_fornecedor,
    normalizar_valor_fatura,
)


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [
        ("R$ 1.500,00", 1500.00),
        ("2380.75", 2380.75),
        ("USD 1,200.00", 1200.00),
        ("EUR 850.50", 850.50),
        ("450,9", 450.90),
    ],
)
def test_normalizar_valor_fatura(bruto: str, esperado: float) -> None:
    assert normalizar_valor_fatura(bruto) == esperado


def test_extrair_campos_tres_leiautes() -> None:
    layout1 = """
    Numero: NF-2026-0101
    Emissao: 03/11/2026        Vencimento: 03/12/2026
    CNPJ: 11.222.333/0001-81
    Contato: faturamento@alfatec.com.br
    VALOR TOTAL: R$ 1.500,00
    """
    c1 = extrair_campos_fatura(layout1)
    assert c1["numero"] == "NF-2026-0101"
    assert c1["documento"] == "11.222.333/0001-81"
    assert c1["emissao"] == "03/11/2026"
    assert c1["vencimento"] == "03/12/2026"
    assert c1["valor_original"] == 1500.00
    assert c1["email_contato"] == "faturamento@alfatec.com.br"

    layout2 = """
    Doc No. NF-2026-0102
    Supplier ID 22333444000181
    Issue date 2026-11-04
    Due 2026-12-04
    E-mail para duvidas: contas@brilholimpeza.com.br
    Total: 2380.75
    """
    c2 = extrair_campos_fatura(layout2)
    assert c2["numero"] == "NF-2026-0102"
    assert c2["documento"] == "22.333.444/0001-81"
    assert c2["emissao"] == "04/11/2026"
    assert c2["vencimento"] == "04/12/2026"
    assert c2["valor_original"] == 2380.75

    layout3 = """
    Invoice number: NF-2026-0109
    Tax ID: 512345678
    Date: 2026-11-11   Due date: 2026-12-11
    Billing contact: billing@cloudnorth.io
    Total: USD 1,200.00
    """
    c3 = extrair_campos_fatura(layout3)
    assert c3["numero"] == "NF-2026-0109"
    assert c3["documento"] == "512345678"
    assert c3["emissao"] == "11/11/2026"
    assert c3["vencimento"] == "11/12/2026"
    assert c3["valor_original"] == 1200.00
    assert c3["email_contato"] == "billing@cloudnorth.io"


def test_detectar_anomalias_todos_os_tipos() -> None:
    faturas = [
        {
            "arquivo": "a.pdf",
            "numero": "NF-2026-0001",
            "emissao": "10/11/2026",
            "vencimento": "05/11/2026",
            "valor_brl": 15000.00,
        },
        {
            "arquivo": "b.pdf",
            "numero": "NF-2026-0001",
            "emissao": "10/11/2026",
            "vencimento": "20/11/2026",
            "valor_brl": 500.00,
        },
    ]

    anomalias = detectar_anomalias(faturas, limite_alcada=10000.00)
    pares = [(a["arquivo"], a["tipo"]) for a in anomalias]
    assert pares == [
        ("a.pdf", "NUMERO_DUPLICADO"),
        ("a.pdf", "VALOR_ACIMA_ALCADA"),
        ("a.pdf", "VENCIMENTO_ANTES_EMISSAO"),
        ("b.pdf", "NUMERO_DUPLICADO"),
    ]


def test_montar_resumo_fornecedor_ordenado_decrescente() -> None:
    faturas = [
        {"razao_social": "Empresa A", "valor_brl": 100.00},
        {"razao_social": "Empresa B", "valor_brl": 500.00},
        {"razao_social": "Empresa A", "valor_brl": 250.00},
    ]
    resumo = montar_resumo_fornecedor(faturas)
    assert resumo == [
        {"razao_social": "Empresa B", "qtd_faturas": 1, "total_brl": 500.00},
        {"razao_social": "Empresa A", "qtd_faturas": 2, "total_brl": 350.00},
    ]
