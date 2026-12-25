"""
Dúvida que passava por certeza (2.30): o assunto exato que é só um detalhe da
pergunta, a pergunta reduzida a parte das palavras e o padrão de frase que leva a
um conhecimento quando a frase original levava a outro. E a pergunta que a base
sabe responder não é "você quer me ensinar algo".
"""

from __future__ import annotations

import pytest

from aprendiz.addons.pacote import criar_pacote
from aprendiz.algoritmos.base import Candidato
from aprendiz.core.comum import MSG_FORMATO_ENSINO, PADRAO_QUERO_ENSINAR


def _candidato(id_: str, pergunta: str, chance: float, **detalhes) -> Candidato:
    doc = {"id": id_, "addon_id": "teste", "pergunta": pergunta, "conteudo": "Texto.", "variacoes": "[]"}
    return Candidato(doc, chance, chance, detalhes)


@pytest.mark.parametrize("pergunta, duvida", [
    ("por que a divisão em c perde as casas decimais", True),   # 2 de 5 palavras: um detalhe
    ("casas decimais erradas", False),
])
def test_assunto_exato_so_basta_se_for_metade_da_pergunta(assistente, pergunta, duvida):
    topo = _candidato("1", "por que 0.1 mais 0.2 não dá 0.3", 0.38, **{"assunto exato": "casas decimais"})
    assert assistente._sem_certeza(assistente.linguagem.processar(pergunta), topo, "calibrado") is duvida


@pytest.mark.parametrize("id_, chance, busca, tem_rival", [
    ("alterar", 0.6, "calibrado", True),
    ("alterar", 0.3, "calibrado", False),   # a original também não tinha certeza
    ("apagar", 0.6, "calibrado", False),    # as duas concordam
    ("alterar", 0.6, "bm25", False),        # a nota do BM25 não é uma chance
])
def test_rival_da_frase_original(assistente, monkeypatch, id_, chance, busca, tem_rival):
    original = _candidato(id_, "como alterar a estrutura de uma tabela", chance)
    monkeypatch.setattr(assistente, "buscar", lambda *_: ([original], [original], 0.25))
    consulta = assistente.linguagem.processar("quero tirar uma coluna da minha tabela")
    rival = assistente._rival(consulta, _candidato("apagar", "como apagar dados em sql", 0.75), busca)
    assert (rival is not None) is tem_rival


def test_pergunta_que_a_base_responde_nao_e_ensino(assistente, monkeypatch):
    assistente.instalar_addon(criar_pacote(
        {"id": "banco", "nome": "Banco", "versao": "1.0.0", "autor": "Teste"},
        [{"pergunta": "o que é uma transação", "conteudo": "Ou grava tudo ou nada.",
          "variacoes": ["garante que grava tudo ou não grava nada"]}]))
    monkeypatch.setattr(assistente.classificador, "classificar",
                        lambda *_: [{"intencao": "ensinar", "probabilidade": 0.9}])
    r = assistente.responder("o que garante que ou grava tudo ou não grava nada")["mensagem"]
    assert r["texto"] != MSG_FORMATO_ENSINO and "Ou grava tudo ou nada" in r["texto"]
    assert assistente.responder("bicicleta azul da vizinha")["mensagem"]["texto"] == MSG_FORMATO_ENSINO


@pytest.mark.parametrize("frase, quer", [
    ("quero te ensinar uma coisa", True), ("quero ensinar algo novo", True), ("posso te ensinar", True),
    ("quero ensinar meu filho a programar", False), ("como ensinar uma coisa", False),
])
def test_quero_te_ensinar_continua_sendo_ensino(frase, quer):
    assert bool(PADRAO_QUERO_ENSINAR.match(frase)) is quer


def test_o_escolhido_e_sempre_uma_opcao(assistente):
    improvavel = _candidato("1", "como converter km/h para m/s", 0.01)
    outros = [_candidato("2", "como usar group by", 0.4), _candidato("3", "o que é view", 0.01)]
    assert [d["id"] for d in assistente._opcoes(outros, [improvavel])] == ["1", "2"]
