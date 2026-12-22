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
    pedido = ponte.interpretar("qual a expressão da variável V_LOGO?", "jasperlivre")
    assert pedido.acao == "listar_variaveis" and pedido.parametros == {"nome": "V_LOGO"}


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
