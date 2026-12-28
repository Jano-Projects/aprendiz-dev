"""Escrita rápida (2.31): "qd vence a luz", "minha moto ta na oficina", sem mexer em nomes, valores e segredos."""

from __future__ import annotations

import pytest

from aprendiz.linguagem.escrita import por_extenso


@pytest.mark.parametrize("escrito, inteiro", [
    ("oq tenho amanha", "o que tenho amanhã"),
    ("qd e o niver da minha mae", "quando é o aniversário da minha mãe"),
    ("na vdd e dia 12", "na verdade é dia 12"),
    ("minha moto n ta mais na oficina", "minha moto não está mais na oficina"),
    ("minha filha chama bia", "minha filha se chama bia"),
    ("a academia ta 120 reais", "a academia custa 120 reais"),
    ("A consulta eh dia 29 as 15h", "A consulta é dia 29 às 15h"),
])
def test_por_extenso(escrito, inteiro):
    assert por_extenso(escrito) == inteiro


@pytest.mark.parametrize("texto", [
    "a sala é a q1", "o que é um to-do?", "Moro em Curitiba", "a luz e a água", "o plano é o n_2", "",
])
def test_o_resto_fica_como_foi_escrito(texto):
    assert por_extenso(texto) == texto


@pytest.mark.parametrize("pergunta", ["qd vence a luz", "q dia vence a conta de luz", "quando vense a luz"])
def test_acha_com_abreviacao(assistente, pergunta):
    assistente.ensinar("A conta de luz vence dia 10")
    assert "dia 10" in assistente.responder(pergunta)["mensagem"]["texto"]


def test_oferece_por_extenso_e_mostra(assistente):
    r = assistente.responder("minha mae faz niver em 12 de maio")["mensagem"]
    assert r["meta"]["guardar"]["frase"] == "minha mãe faz aniversário em 12 de maio" and "aniversário" in r["texto"]


def test_a_luz_e_a_conta_de_luz_se_so_ela_serve(assistente):
    assistente.ensinar("A conta de luz vence dia 10")
    assert assistente.responder("a luz vence dia 12?")["mensagem"]["texto"].startswith("**Não é")
    assistente.ensinar("O boleto da luz vence dia 15")
    assert not assistente.responder("a luz vence dia 12?")["mensagem"]["texto"].startswith("**Não é")


@pytest.mark.parametrize("fala, digitado", [("na vdd e td agr", "td agr"), ("a frase do portão eh td agr", "td agr")])
def test_segredo_digitado_nao_fica_na_conversa(assistente, fala, digitado):
    assistente.cofre.criar("frase longa do cofre")
    assistente.ensinar("A frase do portão é abacate azul", pergunta="a frase do portão", sensivel=True)
    id_ = assistente.responder("qual a frase do portão?")["conversa_id"]
    assistente.responder(fala, id_)
    gravado = str(assistente.banco.listar_mensagens(id_)[2:])
    assert digitado not in gravado and "tudo agora" not in gravado
