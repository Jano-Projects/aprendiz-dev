"""2.25: UF na frase (origem/destino), desempate da Ponte e pedidos prontos (linhas C:) com o caso da pessoa."""
from pathlib import Path

from aprendiz.capacidades import raciocinio
from aprendiz.capacidades.ponte import Ponte, _distribuir_ufs, extrair_ufs

LADOS = [("origem", "origem"), ("destino", "destino")]


def ufs(frase):
    return _distribuir_ufs(extrair_ufs(frase)[0], LADOS)


def test_ufs_por_lado():
    assert ufs("vendo de SP para clientes de MG") == {"origem": "SP", "destino": "MG"}
    assert ufs("Vendo cerveja da minha fábrica em São Paulo para um mercado na Bahia") == {"origem": "SP", "destino": "BA"}
    assert ufs("Vendo arroz para empresas do Paraná") == {"destino": "PR"}
    assert ufs("sou de SP e vendo para consumidor final em Goiás") == {"origem": "SP", "destino": "GO"}


def test_sigla_minuscula_so_depois_de_de_ou_para():
    assert extrair_ufs("o imposto se aplica a todos")[0] == []
    assert ufs("compara de sp para ba") == {"origem": "SP", "destino": "BA"}


def test_preencher_comando():
    modelo = "compara o imposto [de {produto}] [de {origem}] [para {destino}] entre hoje e {data}[, para {cliente}]"
    assert raciocinio.preencher_comando(modelo, {"produto": "cerveja", "destino": "BA", "data": "01/07/2027"}) == \
        "compara o imposto de cerveja para BA entre hoje e 01/07/2027"
    assert raciocinio.preencher_comando("calcula {produto} em {data}", {"data": "01/07/2027"}) is None
    assert raciocinio.preencher_comando("resume a conferência da nota", {}) == "resume a conferência da nota"


def test_desempate_prefere_o_texto_mais_parecido():
    ponte = Ponte(pastas=[Path(__file__).parent / "dados" / "ponte"])
    pedido = ponte.interpretar("resume a conferência da nota", "calculadora-rtc")
    assert pedido and pedido.acao == "resumir_conferencia"
    assert ponte.interpretar("o que a conferência não pega?", "calculadora-rtc") is None


def test_linha_c_no_criar_addon(tmp_path):
    from ferramentas.criar_addon import ler_perguntas
    arq = tmp_path / "perguntas.txt"
    arq.write_text("F: difal\nA: DIFAL\nC: compara o imposto [de {origem}] [para {destino}] entre hoje e {data}\nP: quem paga o difal?\nR: O vendedor.\n",
                   encoding="utf-8")
    itens = ler_perguntas(arq)
    assert itens[0]["teia"]["comando"].startswith("compara o imposto")


def test_opcao_dita_depois_da_virgula_nao_vira_produto():
    ponte = Ponte(pastas=[Path(__file__).parent / "dados" / "ponte"])
    pedido = ponte.interpretar("compara o imposto de cerveja de SP para BA entre hoje e 01/07/2027, para consumidor "
                               "final, quem vende: indústria", "calculadora-rtc")
    assert pedido.acao == "comparar_tributacao"
    assert pedido.parametros["item"] == "cerveja"
    assert (pedido.parametros["origem"], pedido.parametros["destino"]) == ("SP", "BA")
    assert (pedido.parametros["cliente"], pedido.parametros["quem_vende"]) == ("consumidor final", "indústria")


def test_qualquer_dado_do_caso_vira_lacuna():
    valores = raciocinio.valores_do_caso("quero subtotal por vendedor", {"campo": ["vendedor"]},
                                         {"campo": "vendedor", "cliente": "vendo para empresa"})
    assert raciocinio.preencher_comando("agrupa o relatório por {campo}", valores) == "agrupa o relatório por vendedor"
    assert "cliente" not in valores          # cliente, quem e item têm nome próprio, não o que a pessoa disse
