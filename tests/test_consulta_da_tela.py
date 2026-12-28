"""2.27: perguntas sobre o que está aberto na ferramenta chamam a ação que lê a tela, e nunca uma que muda."""
import json
from pathlib import Path

import pytest

from aprendiz.capacidades.ponte import Ponte, _corrigir, _e_troca_de_letras

DADOS = Path(__file__).parent / "dados" / "ponte"


@pytest.fixture
def ponte():
    return Ponte(pastas=[DADOS])


def acao(ponte, frase, ferramenta="jasperlivre"):
    pedido = ponte.interpretar(frase, ferramenta)
    return pedido and pedido.acao


def test_letras_trocadas():
    assert _e_troca_de_letras("slq", "sql")
    assert _e_troca_de_letras("conulta", "consulta")
    assert not _e_troca_de_letras("campos", "campo")      # plural não é erro
    assert not _e_troca_de_letras("iss", "ibs")           # palavra curta: só letras vizinhas trocadas
    assert not _e_troca_de_letras("paga", "apaga")
    assert _corrigir("qual o slq", {"sql"}, {"sql"}) == "qual o sql"


def test_o_valor_do_parametro_fica_como_foi_escrito(ponte):
    """A correção só escolhe a ação: um campo chamado "parametr" não vira "parametro"."""
    pedido = ponte.interpretar("remove o campo consulat", "jasperlivre")
    assert pedido.acao == "remover_campo" and pedido.parametros == {"nome": "consulat"}


def test_nome_de_um_item_vai_no_pedido(ponte):
    pedido = ponte.interpretar("qual a expressão da variável TOTAL_GERAL?", "jasperlivre")
    assert pedido.acao == "listar_variaveis" and pedido.parametros == {"nome": "TOTAL_GERAL"}


@pytest.mark.parametrize("frase", ["o relatório está em paisagem ou retrato?", "a página está em retrato?",
                                   "mostra a consulta", "quais são os campos?", "o relatório tem total?"])
def test_pergunta_nunca_muda_o_relatorio(ponte, frase):
    pedido = ponte.interpretar(frase, "jasperlivre")
    assert pedido is None or ponte.e_consulta(ponte.acao("jasperlivre", pedido.acao))


@pytest.mark.parametrize("frase", ["quais parâmetros devo criar no relatório?", "os campos estão cortando",
                                   "qual a diferença entre os campos e parâmetros do relatório?", "como mostro os parâmetros?"])
def test_duvida_que_cita_a_tela_continua_duvida(ponte, frase):
    assert acao(ponte, frase) is None


def test_mandar_mudar_nao_mostra(ponte):
    assert acao(ponte, "troca o sql do relatório") == "definir_consulta"
    assert acao(ponte, "põe o relatório em paisagem") == "mudar_orientacao"
    assert acao(ponte, "mostra o número da página") == "numerar_paginas"    # é um exemplo da ação


def test_quais_os_campos_nao_e_quais_os_comandos(ponte):
    assert ponte.o_que_posso_pedir("quais são os campos?", "jasperlivre") is None
    assert ponte.o_que_posso_pedir("quais são os comandos?", "jasperlivre")


def test_ferramenta_anterior_ao_campo_consulta(tmp_path):
    """Um JasperLivre antigo não declara `consulta`: vale o nome da ação, e a pergunta também não muda nada."""
    manifesto = {"ponte": 1, "papel": "ferramenta", "id": "antiga", "nome": "Antiga", "acoes": [
        {"nome": "descrever_relatorio", "parametros": {}, "exemplos": ["qual a consulta sql do relatório"],
         "palavras": ["sql", "relatório"], "confirmar": False},
        {"nome": "mudar_orientacao", "parametros": {"orientacao": {"tipo": "escolha", "opcoes": ["retrato", "paisagem"],
                                                                   "obrigatorio": True}},
         "exemplos": ["põe o relatório em paisagem"], "palavras": ["paisagem", "retrato"], "confirmar": False}]}
    (tmp_path / "antiga.json").write_text(json.dumps(manifesto), encoding="utf-8")
    ponte = Ponte(pastas=[tmp_path])
    pedido = ponte.interpretar("qual o slq do relatório?", "antiga")
    assert pedido.acao == "descrever_relatorio" and ponte.pergunta_da_tela("qual o slq do relatório?", pedido)
    assert acao(ponte, "o relatório está em paisagem ou retrato?", "antiga") != "mudar_orientacao"


# ---- 2.28: Calculadora RTC Fácil 2.2
def test_numero_do_item_faz_parte_da_pergunta(ponte):
    pedido = ponte.interpretar("qual o ncm do item 2?", "calculadora-rtc")
    assert pedido.acao == "listar_itens" and pedido.parametros == {"item": 2}
    assert ponte.pergunta_da_tela("qual o ncm do item 2?", pedido)
    assert not ponte.pergunta_da_tela("qual o ncm do item em 2027?", pedido)     # um ano fala da regra


def test_consulta_que_nao_cobre_a_pergunta_da_lugar_a_outra_acao(ponte):
    pedido = ponte.interpretar("qual o ncm do item café?", "calculadora-rtc")
    assert pedido.acao == "consultar_ncm" and pedido.parametros == {"termo": "café"}


@pytest.mark.parametrize("frase", ["o que é a cbs da nota?", "o que são itens?", "o que significa o total da nota?"])
def test_o_que_e_pede_o_conceito(ponte, frase):
    assert acao(ponte, frase, "calculadora-rtc") is None


def test_partes_que_pedem_a_mesma_coisa_sao_um_pedido_so(ponte):
    frase = "de onde sai e para onde vai a nota?"
    assert ponte.dividir(frase, "calculadora-rtc") is None
    assert acao(ponte, frase, "calculadora-rtc") == "mostrar_operacao"


# ------------------------------------------------ o nome em minúsculas e o campo chamado DATA
@pytest.mark.parametrize("frase, nome", [("onde o campo valor é usado?", "valor"), ("qual o tipo do campo cidade?", "cidade"),
                                         ("qual a expressão da variável margem?", "margem"), ("quem usa o parâmetro filial?", "filial")])
def test_a_palavra_depois_de_campo_e_o_nome(ponte, frase, nome):
    pedido = ponte.interpretar(frase, "jasperlivre")
    assert ponte.e_consulta(ponte.acao("jasperlivre", pedido.acao)) and pedido.parametros == {"nome": nome}


@pytest.mark.parametrize("frase", ["qual o campo certo?", "qual campo devo usar no filtro?", "qual o melhor campo para agrupar?",
                                   "o campo valor está vazio?", "o campo valor está cortando", "posso tirar um campo sem quebrar nada?",
                                   "qual a diferença entre consulta e fórmula?", "fórmula ou condição?"])
def test_o_que_vem_depois_de_campo_nem_sempre_e_nome(ponte, frase):
    assert acao(ponte, frase) is None


def test_campo_chamado_data(ponte):
    """DATA em maiúsculas é o nome do campo; "data" é uma palavra comum."""
    assert ponte.interpretar("filtra por período pelo campo DATA", "jasperlivre").parametros == {"tipo": "período", "campo": "DATA"}
    assert ponte.interpretar("cria o parâmetro data_inicial do tipo data", "jasperlivre").parametros == {"tipo": "data", "nome": "data_inicial"}


def test_quero_nao_entra_no_valor(ponte):
    assert ponte.interpretar("quero filtrar pelo campo cidade", "jasperlivre").parametros == {"campo": "cidade"}


@pytest.mark.parametrize("frase, sai", [("como criar um campo?", True), ("compila o relatório", True), ("Vendas do mês", False),
                                        ("Quanto vendemos", False), ("Compras por fornecedor", False), ("sql", False)])
def test_texto_livre_so_e_largado_por_outro_pedido_claro(ponte, frase, sai):
    pedido = ponte.interpretar("cria um relatório novo com grupos em paisagem", "jasperlivre")
    assert pedido.falta and ponte.mudou_de_assunto(pedido, frase) is sai


@pytest.mark.parametrize("frase, campo", [("quero filtrar as notas por data", "data"), ("filtra os pedidos por cliente", "cliente"),
                                          ("agrupa os clientes por cidade", "cidade"), ("filtra por período", None),
                                          ("filtra por período pelo campo DATA no Oracle", "DATA"), ("filtra as notas por data no sql server", "data")])
def test_o_campo_vem_depois_do_por(ponte, frase, campo):
    assert ponte.interpretar(frase, "jasperlivre").parametros.get("campo") == campo


def test_nome_da_acao_e_valores_para_a_pessoa(ponte):
    pedido = ponte.interpretar("filtra por período pelo campo DATA", "jasperlivre")
    assert ponte.titulo("jasperlivre", pedido.acao) == "Acrescentar uma condição à consulta"
    assert ponte.titulo("jasperlivre", "acao_sem_titulo") == "Acao sem titulo"
    assert ponte.valores(pedido) == "Como comparar: **período** · Campo da condição: **DATA**"
