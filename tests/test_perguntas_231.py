"""
Formas de perguntar (2.31): o que a pessoa ensina ganha outras perguntas, geradas pelo
verbo da frase, e um fato não responde sobre uma coisa ou pessoa de que ele não fala.
"""

from __future__ import annotations

import pytest

from aprendiz.capacidades import memoria_chat, perguntas
from aprendiz.core import Assistente
from aprendiz.memoria.banco import lista_json


@pytest.mark.parametrize("frase, principal, outra", [
    ("a conta de luz vence dia 10", "quando vence a conta de luz", "que dia pago a conta de luz"),
    ("moro em Curitiba", "onde eu moro", "minha cidade"),
    ("guardei o passaporte na gaveta do quarto", "onde está o passaporte", "cadê o passaporte"),
    ("a mensalidade da escola é 850 reais", "quanto custa a mensalidade da escola", "valor da mensalidade da escola"),
    ("comprei a geladeira em março de 2024", "quando comprei a geladeira", "em que ano comprei a geladeira"),
])
def test_gera_as_perguntas_da_frase(frase, principal, outra):
    geradas = perguntas.gerar(frase)
    assert geradas[0] == principal and outra in geradas


@pytest.mark.parametrize("frase", ["a senha do wifi é casa123", "o alarme é 4471", "estacionei no piso g3"])
def test_o_valor_nao_entra_nas_perguntas(frase):
    geradas = " ".join(perguntas.gerar(frase))
    assert geradas and not any(v in geradas for v in ("casa123", "4471", "g3"))


@pytest.mark.parametrize("frase", ["bom dia", "o relatório sai em branco", "levar o carro na revisão", ""])
def test_o_que_nao_e_fato_fica_sem_perguntas(frase):
    assert perguntas.gerar(frase) == []


@pytest.mark.parametrize("pergunta", ["que dia pago a luz?", "qual o vencimento da luz?", "quando vence a conta de luz?"])
def test_acha_com_outras_palavras(assistente, pergunta):
    assistente.ensinar("A conta de luz vence dia 10.")
    r = assistente.responder(pergunta)["mensagem"]
    assert r["meta"]["tipo"] == "conhecimento" and "dia 10" in r["texto"]


@pytest.mark.parametrize("fato, pergunta, falta", [
    ("Moro em Curitiba", "onde minha mãe mora?", "mãe"),
    ("O caminhão do gás passa na quarta", "que dia passa o lixo?", "lixo"),
])
def test_nao_responde_sobre_outra_coisa(assistente, fato, pergunta, falta):
    c = assistente.ensinar(fato)
    assert assistente._outra_coisa(pergunta, c)[1] == falta
    assert assistente.responder(pergunta)["mensagem"]["meta"]["tipo"] != "conhecimento"


def test_cade_nao_vira_cada_no_indice(assistente):
    c = assistente.ensinar("O passaporte fica na gaveta")
    assert "cad" not in c["texto_busca"].split()
    r = assistente.responder("cadê o passaporte?")["mensagem"]
    assert r["meta"]["tipo"] == "conhecimento" and "gaveta" in r["texto"]


def test_mesma_pergunta_com_outro_valor_e_troca(assistente):
    assistente.ensinar("A conta de luz vence dia 10")
    r = assistente.responder("a conta de luz vence dia 15")
    assert r["mensagem"]["meta"]["guardar"]["troca"]
    assistente.responder("sim", r["conversa_id"])
    assert [c["conteudo"] for c in assistente.banco.todos_conhecimentos()] == ["A conta de luz vence dia 15."]


def test_outro_fato_da_mesma_coisa_nao_e_troca(assistente):
    assistente.ensinar("Minha moto está na oficina do Beto")
    assert not assistente.responder("minha moto custa 9000 reais")["mensagem"]["meta"]["guardar"]["troca"]


def test_no_cofre_nada_e_lido(assistente):
    assistente.cofre.criar("frase longa do cofre")
    c = assistente.ensinar("A senha do banco é girafa77", pergunta="a senha do banco", sensivel=True)
    assert lista_json(c, "variacoes") == []


def test_o_que_ja_estava_guardado_ganha_as_perguntas(assistente):
    c = assistente.ensinar("A conta de luz vence dia 10")
    assistente.banco.definir_variacoes({c["id"]: []})
    assistente.banco.remover_meta(Assistente.CHAVE_PERGUNTAS)
    de_novo = Assistente(assistente.banco)
    depois = de_novo.banco.obter_conhecimento(c["id"])
    assert "quando vence a conta de luz" in lista_json(depois, "variacoes")
    assert (depois["conteudo"], depois["pergunta"]) == (c["conteudo"], c["pergunta"])


@pytest.mark.parametrize("pergunta, pessoal", [
    ("qual a senha do cartão?", True), ("me passa o cpf da Ana", True),
    ("como trocar a senha no linux?", False), ("o que é cpf?", False),
])
def test_dado_que_so_a_pessoa_sabe(pergunta, pessoal):
    assert memoria_chat.pergunta_dado_pessoal(pergunta) is pessoal
