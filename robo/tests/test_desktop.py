from pathlib import Path

from modules.desktop import carregar_pagamentos_aprovados, formatar_valor_erp


def test_formatar_valor_erp() -> None:
    assert formatar_valor_erp("1250.00") == "1250,00"
    assert formatar_valor_erp("830.40") == "830,40"
    assert formatar_valor_erp("199.9") == "199,90"


def test_carregar_pagamentos_aprovados_filtra_e_mantem_ordem(tmp_path: Path) -> None:
    csv_path = tmp_path / "lote_resultado.csv"
    csv_path.write_text(
        "lote,id_pagamento,cnpj,valor,vencimento,status\n"
        "lote_01,PG-0101,11.222.333/0001-81,1250.00,05/12/2026,APROVADO\n"
        "lote_01,PG-0103,33.444.555/0001-81,12500.00,07/12/2026,AUDITORIA\n"
        "lote_01,PG-0104,44.555.666/0001-81,450.90,08/12/2026,APROVADO\n"
        "lote_02,PG-0204,,,,ERRO_CRITICO\n",
        encoding="utf-8",
    )

    aprovados = carregar_pagamentos_aprovados(csv_path)
    assert [p["id_pagamento"] for p in aprovados] == ["PG-0101", "PG-0104"]
    assert aprovados[0]["valor"] == "1250.00"
