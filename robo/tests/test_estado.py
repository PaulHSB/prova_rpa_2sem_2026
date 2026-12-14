from pathlib import Path

from modules import estado as modulo_estado


def test_carregar_salvar_e_limpar_estado(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(modulo_estado.settings, "ESTADO_DIR", tmp_path)

    inicial = modulo_estado.carregar_estado()
    assert inicial == {"erp": {}, "portal": {}}

    inicial["erp"]["NF-2026-0101"] = {"status": "LANCADO", "id_erp": "ERP-123"}
    inicial["portal"]["FT-5001"] = {
        "centro_custo": "CC-100",
        "status": "APROVADA",
        "protocolo": "PRT-123",
    }
    modulo_estado.salvar_estado(inicial)

    recarregado = modulo_estado.carregar_estado()
    assert recarregado["erp"]["NF-2026-0101"]["id_erp"] == "ERP-123"
    assert recarregado["portal"]["FT-5001"]["protocolo"] == "PRT-123"

    modulo_estado.limpar_estado()
    assert not (tmp_path / "estado.json").exists()
    assert modulo_estado.carregar_estado() == {"erp": {}, "portal": {}}
