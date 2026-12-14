from collections import Counter
from pathlib import Path
from unittest.mock import MagicMock, patch

from modules.email_resumo import montar_corpo_resumo, montar_email
from modules.erp import enviar_fatura_com_retry


def _resposta_fake(status_code: int, dados: dict | None = None, text: str = "") -> MagicMock:
    resp = MagicMock()
    resp.status_code = status_code
    resp.json.return_value = dados or {}
    resp.text = text
    return resp


def test_enviar_fatura_retry_503_ate_201() -> None:
    payload = {
        "numero": "NF-2026-0102",
        "documento": "22.333.444/0001-81",
        "vencimento": "04/12/2026",
        "valor_brl": 2380.75,
    }
    respostas = [
        _resposta_fake(503),
        _resposta_fake(503),
        _resposta_fake(201, {"id_erp": "ERP-ABC123"}),
    ]
    with patch("modules.erp.requests.post", side_effect=respostas) as mock_post:
        res = enviar_fatura_com_retry(payload, max_retries=3, backoff_base=0.0)

    assert mock_post.call_count == 3
    assert res == {
        "numero": "NF-2026-0102",
        "status": "LANCADO",
        "id_erp": "ERP-ABC123",
        "tentativas": 3,
    }


def test_enviar_fatura_401_nao_repete() -> None:
    payload = {"numero": "NF-2026-0101", "documento": "11.222.333/0001-81", "vencimento": "03/12/2026", "valor_brl": 100.0}
    with patch("modules.erp.requests.post", return_value=_resposta_fake(401, text="nao autorizado")) as mock_post:
        res = enviar_fatura_com_retry(payload, max_retries=3, backoff_base=0.0)

    assert mock_post.call_count == 1
    assert res["status"] == "FALHA"
    assert res["tentativas"] == 1


def test_enviar_fatura_409_ja_lancado() -> None:
    payload = {"numero": "NF-2026-0101", "documento": "11.222.333/0001-81", "vencimento": "03/12/2026", "valor_brl": 100.0}
    with patch("modules.erp.requests.post", return_value=_resposta_fake(409)) as mock_post:
        res = enviar_fatura_com_retry(payload, max_retries=3, backoff_base=0.0)

    assert mock_post.call_count == 1
    assert res["status"] == "JA_LANCADO"


def test_montar_email_com_assunto_corpo_e_anexo(tmp_path: Path) -> None:
    anexo = tmp_path / "relatorio_faturas.xlsx"
    anexo.write_bytes(b"conteudo-excel-teste")

    dados = {
        "pagamentos_status": Counter({"APROVADO": 7, "AUDITORIA": 4}),
        "erp_status": Counter({"LANCADO": 12}),
        "excel_totais": {"faturas": 12, "pendencias": 3, "anomalias": 1},
        "portal_status": Counter({"APROVADA": 10, "AGUARDANDO_HUMANO": 3}),
        "catalogo_total": 27,
    }
    corpo = montar_corpo_resumo(dados)
    msg = montar_email(corpo, anexo, remetente="a@b.com", destinatario="c@d.com")

    assert msg["Subject"].startswith("[RPA ContaFacil] Resumo da execucao")
    assert "APROVADO: 7" in corpo
    assert "Produtos raspados: 27" in corpo
    anexos = list(msg.iter_attachments())
    assert len(anexos) == 1
    assert anexos[0].get_filename() == "relatorio_faturas.xlsx"
