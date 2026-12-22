"""
Sem certeza (2.29): quando errar é mais provável do que acertar, a resposta do
addon sai como "incerto", com aviso, em vez de afirmada. E um pedido que ele
não atende ("a previsão do tempo") não vira resposta de outro assunto.
"""

from __future__ import annotations

import pytest

from aprendiz.algoritmos import BUSCAS
from aprendiz.algoritmos.base import Candidato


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
