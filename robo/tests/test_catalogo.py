from modules.catalogo import extrair_produtos_da_pagina, limpar_texto


def test_limpar_texto() -> None:
    assert limpar_texto("  Cadeira\n   ergonomica   Pro \n ") == "Cadeira ergonomica Pro"


def test_extrair_produtos_da_pagina_promocao_e_regular() -> None:
    html = """
    <html><body>
      <main id="lista-produtos">
        <article class="produto-card produto-card--promo">
          <h3 class="produto-nome">
            Cadeira   ergonomica
          </h3>
          <p>SKU: <span class="sku">SKU-1001</span> | Fornecedor: <span class="fornecedor">Empresa A</span></p>
          <div class="precos">
            <span class="preco preco--regular preco--riscado">R$ 1.249,90</span>
            <span class="preco preco--promocional">R$ 999,90</span>
          </div>
        </article>
        <article class="produto-card">
          <h3 class="produto-nome">Mesa simples</h3>
          <p>SKU: <span class="sku">SKU-1002</span> | Fornecedor: <span class="fornecedor">Empresa B</span></p>
          <div class="precos">
            <span class="preco preco--regular">R$ 879,00</span>
          </div>
        </article>
      </main>
      <nav class="paginacao">
        <a class="proxima" href="pagina-2.html">Proxima</a>
      </nav>
    </body></html>
    """

    produtos, proxima = extrair_produtos_da_pagina(html)
    assert len(produtos) == 2
    assert proxima == "pagina-2.html"

    assert produtos[0] == {
        "sku": "SKU-1001",
        "nome": "Cadeira ergonomica",
        "fornecedor": "Empresa A",
        "preco": "999.90",
        "em_promocao": "sim",
    }
    assert produtos[1] == {
        "sku": "SKU-1002",
        "nome": "Mesa simples",
        "fornecedor": "Empresa B",
        "preco": "879.00",
        "em_promocao": "nao",
    }
