"""
Conversa sobre o que a pessoa ensinou (2.31): continuar, conferir, corrigir, dizer que
mudou, pedir tudo. E o que não pode ser tomado por isso.
"""

from __future__ import annotations

import pytest

from aprendiz.capacidades import perguntas

FATOS = ["A conta de luz vence dia 10", "A conta de água vence dia 20", "Minha filha se chama Bia",
         "Minha filha estuda na escola do centro", "Moro em Curitiba", "O mercado abre às 8h",
         "Minha filha tem alergia a amendoim", "Guardei o passaporte na gaveta", "Minha moto está na oficina"]


@pytest.fixture()
def ensinado(assistente):
    for f in FATOS:
        assistente.ensinar(f)
    return assistente


def conversa(a, *falas):
    id_ = None
    for fala in falas:
        r = a.responder(fala, id_)
        id_ = r["conversa_id"]
    return r["mensagem"]


@pytest.mark.parametrize("frase, outra, pergunta", [
    ("A conta de luz vence dia 10", "a de água", "quando vence a conta de água"),
    ("O aluguel vence dia 5", "o condomínio", "quando vence o condomínio"),
    ("Moro em Curitiba", "meu irmão", "onde mora meu irmão"),
    ("O aluguel vence dia 5", "o de casa", None),
])
def test_a_mesma_pergunta_para_outra_coisa(frase, outra, pergunta):
    assert perguntas.para_outra(frase, outra) == pergunta


@pytest.mark.parametrize("falas, tem", [
    (["quando vence a conta de luz?", "e a de água?"], "dia 20"),
    (["quando vence a conta de luz e a de água?"], "dia 20"),
    (["como se chama minha filha?", "onde ela estuda?"], "escola do centro"),
    (["onde está minha moto e meu passaporte?"], "gaveta"),
    (["quem é Bia?"], "filha"),
])
def test_continua_o_assunto(ensinado, falas, tem):
    assert tem in conversa(ensinado, *falas)["texto"]


@pytest.mark.parametrize("pergunta, comeco", [
    ("a conta de luz vence dia 10?", "**Sim.**"),
    ("a conta de luz vence dia 12?", "**Não é"),
    ("eu moro em Londrina?", "**Não é"),
    ("o mercado abre às 08:00?", "**Sim.**"),
    ("minha filha tem alergia a leite?", "**Isso eu não sei dizer."),   # pode ter as duas
])
def test_confere_sem_afirmar_o_que_nao_sabe(ensinado, pergunta, comeco):
    assert conversa(ensinado, pergunta)["texto"].startswith(comeco)


def test_corrige_so_depois_do_sim(ensinado):
    r = conversa(ensinado, "quando vence a conta de água?", "na verdade é dia 22")
    assert r["meta"]["guardar"]["troca"] and "dia 20" in conversa(ensinado, "quando vence a conta de água?")["texto"]
    conversa(ensinado, "quando vence a conta de água?", "na verdade é dia 22", "sim")
    assert "dia 22" in conversa(ensinado, "quando vence a conta de água?")["texto"]
    assert len([c for c in ensinado.banco.todos_conhecimentos() if "água" in c["conteudo"]]) == 1


@pytest.mark.parametrize("falas", [
    ["minha moto não está mais na oficina"], ["onde está minha moto?", "esquece isso"],
    ["onde está minha moto?", "pode esquecer isso"],
])
def test_esquecer_pede_confirmacao(ensinado, falas):
    antes = len(ensinado.banco.todos_conhecimentos())
    assert conversa(ensinado, *falas)["meta"]["tipo"] == "esquecer"
    assert len(ensinado.banco.todos_conhecimentos()) == antes
    conversa(ensinado, *falas, "sim")
    assert not any("moto" in c["conteudo"] for c in ensinado.banco.todos_conhecimentos())


def test_tudo_que_sei_nao_abre_o_cofre(ensinado):
    ensinado.cofre.criar("frase longa do cofre")
    ensinado.ensinar("A senha do wifi é casa123", pergunta="a senha do wifi", sensivel=True)
    texto = conversa(ensinado, "o que você sabe sobre mim?")["texto"]
    assert "Curitiba" in texto and "a senha do wifi 🔒" in texto and "casa123" not in texto


def test_corrigir_o_que_esta_no_cofre_nao_grava_aberto(ensinado):
    ensinado.cofre.criar("frase longa do cofre")
    ensinado.ensinar("A senha do wifi é casa123", pergunta="a senha do wifi", sensivel=True)
    conversa(ensinado, "qual a senha do wifi?", "na verdade é nova456", "sim")
    assert not any("nova456" in c["conteudo"] for c in ensinado.banco.todos_conhecimentos())


@pytest.mark.parametrize("fala", ["ele funciona offline?", "e o que é join?", "agora é tarde", "não, é outra coisa"])
def test_outro_assunto_nao_vira_o_fato_anterior(ensinado, fala):
    r = conversa(ensinado, "quando vence a conta de luz?", fala)
    assert "Entendi: “" not in r["texto"] and "guardar" not in r["meta"]


def test_sobre_a_pessoa_certa_mas_nao_ensinado(ensinado):
    r = conversa(ensinado, "como se chama minha filha?", "onde ela trabalha?")
    assert r["meta"]["tipo"] == "desconhecido" and "minha filha" in r["texto"]
