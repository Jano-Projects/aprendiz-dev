"""
Sem certeza (2.29): quando errar é mais provável do que acertar, a resposta do
addon sai como "incerto", com aviso, em vez de afirmada. E um pedido que ele
não atende ("a previsão do tempo") não vira resposta de outro assunto.
"""

from __future__ import annotations

import pytest

from aprendiz.addons.pacote import criar_pacote
from aprendiz.algoritmos import BUSCAS
from aprendiz.algoritmos.base import Candidato
from aprendiz.core.comum import PADRAO_QUERO_FAZER


@pytest.fixture
def duvida(assistente):
    """Pergunta se um conhecimento, com certa chance de acerto, merece o aviso."""
    def testar(pergunta, chance, busca="calibrado", addon="teste", **detalhes):
        doc = {"id": "1", "addon_id": addon, "pergunta": "como usar join em sql",
               "conteudo": "JOIN combina tabelas.", "variacoes": "[]"}
        consulta = assistente.linguagem.processar(pergunta)
        return assistente._sem_certeza(consulta, Candidato(doc, chance, chance, detalhes), busca)
    return testar


def test_avisa_quando_errar_e_mais_provavel(duvida):
    assert duvida("como usar a impressora", 0.4)
    assert not duvida("como usar a impressora", 0.6)


def test_nao_avisa_se_o_conhecimento_declara_a_pergunta_toda(duvida):
    assert not duvida("por que usar join?", 0.3)


def test_assunto_exato_e_fato_do_dono_nao_sao_duvida(duvida):
    assert not duvida("como usar a impressora", 0.3, **{"assunto exato": "impressora"})
    assert not duvida("como usar a impressora", 0.3, addon=None)


def test_so_vale_para_a_busca_que_da_uma_chance_de_verdade(duvida):
    assert not duvida("como usar a impressora", 0.3, busca="bm25")
    assert BUSCAS["calibrado"].limiar < BUSCAS["calibrado"].limiar_seguro


# ---- Outro programa: "tabela no EXCEL" com só SQL na base
@pytest.fixture
def com_sql(assistente):
    assistente.instalar_addon(criar_pacote(
        {"id": "sql-teste", "nome": "SQL", "versao": "1.0.0"},
        [{"pergunta": "como criar uma tabela em sql", "conteudo": "Use CREATE TABLE com as colunas."},
         {"pergunta": "o que é commit no git", "conteudo": "Uma versão salva do código."}]))
    doc = next(d for d in assistente.banco.todos_conhecimentos() if "tabela" in d["pergunta"])

    def onde(pergunta):
        consulta = assistente.linguagem.processar(pergunta)
        return assistente._onde_ausente(pergunta, consulta, Candidato(doc, 0.9, 0.9))
    return onde


def test_avisa_que_o_addon_nao_fala_daquele_programa(com_sql):
    assert com_sql("como criar uma tabela no Excel") == "Excel"
    assert com_sql("como criar tabela em cobol") == "cobol"


def test_nao_avisa_do_que_o_addon_trata(com_sql):
    assert com_sql("como criar uma tabela no sql") is None
    assert com_sql("como criar uma tabela no git") is None      # assunto de outro título do mesmo addon
    assert com_sql("como criar uma tabela em várias partes") is None


def test_mostra_a_palavra_da_pessoa_e_nao_a_corrigida(assistente):
    frase = "como criar uma tabela no word"
    assert assistente._palavra_original(frase, "world", 5, 6) == "word"
    assert assistente._palavra_original("e a água", "agua", 2, 3) == "água"


# ---- "quero ver..." é pedido, não alguém ensinando
def test_quero_ver_nao_e_ensinar():
    for pedido in ("quero ver os clientes sem pedido", "preciso apagar uma linha", "eu queria listar tudo"):
        assert PADRAO_QUERO_FAZER.match(pedido), pedido
    for ensino in ("quero que voce saiba que hoje e feriado", "quero ensinar uma coisa", "quero te contar"):
        assert not PADRAO_QUERO_FAZER.match(ensino), ensino
