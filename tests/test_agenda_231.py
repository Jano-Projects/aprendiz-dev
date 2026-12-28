"""
Datas do que a pessoa ensinou (2.31): quando cada fato acontece, o período da pergunta e
a conversa ("o que vence esta semana?"). O dia de hoje é fixo: segunda, 28/12/2026.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from aprendiz.capacidades import agenda, relato

HOJE = date(2026, 12, 28)


@pytest.fixture()
def em_dezembro(assistente):
    assistente.hoje = lambda: HOJE
    assistente._contado_em = lambda c: HOJE
    for f in ("A conta de luz vence dia 10", "A conta de água vence dia 30", "A reunião de pais é dia 14 às 19h",
              "O caminhão do gás passa na quarta", "Minha filha nasceu em 5 de janeiro de 2015",
              "Minha mãe faz aniversário em 12 de maio"):
        assistente.ensinar(f)
    return assistente


@pytest.mark.parametrize("frase, desde, quando", [
    ("a conta vence dia 10", date(2027, 2, 11), date(2027, 3, 10)),       # todo mês
    ("a conta vence dia 31", date(2027, 2, 1), date(2027, 2, 28)),        # o último dia do mês
    ("a prova é dia 31", date(2027, 2, 1), date(2027, 3, 31)),            # um dia 31 de verdade
    ("a feira é aos domingos", HOJE, date(2027, 1, 3)),
    ("a reunião é toda segunda", date(2026, 12, 29), date(2027, 1, 4)),
    ("minha mãe faz aniversário em 12 de maio", date(2027, 6, 1), date(2028, 5, 12)),
    ("a festa é 15/3 às 10h", HOJE, date(2027, 3, 15)),
    ("a entrevista é amanhã às 14h", HOJE, date(2026, 12, 29)),
])
def test_a_proxima_vez(frase, desde, quando):
    assert agenda.ler(frase, desde).no_periodo(desde, desde + timedelta(days=400)) == quando


@pytest.mark.parametrize("frase", [
    "moro em Curitiba", "o mercado abre no domingo", "paguei o ipva dia 5", "a consulta é 30/02",
    "meu horário de almoço é 12h", "hoje em dia moro sozinho", "meu apartamento é o 12",
])
def test_sem_data_de_compromisso(frase):
    assert agenda.ler(frase, HOJE) is None


def test_o_que_nao_se_repete_nao_volta():
    quando = agenda.ler("a reunião é dia 14", HOJE)
    assert quando.no_periodo(date(2027, 1, 14), date(2027, 1, 14))
    assert quando.no_periodo(date(2027, 2, 1), date(2027, 2, 28)) is None


@pytest.mark.parametrize("pergunta, inicio, fim", [
    ("o que tenho amanhã?", date(2026, 12, 29), date(2026, 12, 29)),
    ("o que vence esta semana?", HOJE, date(2027, 1, 3)),
    ("e semana que vem?", date(2027, 1, 4), date(2027, 1, 10)),
    ("tem algo no fim de semana?", date(2027, 1, 2), date(2027, 1, 3)),
    ("o que vence no mês que vem?", date(2027, 1, 1), date(2027, 1, 31)),
    ("o que tenho dia 14?", date(2027, 1, 14), date(2027, 1, 14)),
    ("o que tenho na sexta?", date(2027, 1, 1), date(2027, 1, 1)),
    ("o que vence em dezembro?", HOJE, date(2026, 12, 31)),
])
def test_periodo_da_pergunta(pergunta, inicio, fim):
    p = agenda.periodo(pergunta, HOJE)
    assert (p.inicio, p.fim) == (inicio, fim)


@pytest.mark.parametrize("pergunta, tem, nao_tem", [
    ("o que vence esta semana?", "água", "luz"),
    ("bom dia, o que tenho na quarta?", "gás", "luz"),
    ("o que tenho hoje?", "não tem nada hoje", "Maio"),
    ("quanto falta para a reunião de pais?", "17 dias", "luz"),
    ("quantos anos minha filha tem?", "**11 anos**", "luz"),
    ("quantos anos minha mãe tem?", "falta o ano", "anos em"),
])
def test_responde_com_as_datas(em_dezembro, pergunta, tem, nao_tem):
    texto = em_dezembro.responder(pergunta)["mensagem"]["texto"]
    assert tem in texto and nao_tem not in texto


def test_continua_e_diz_o_que_passou(em_dezembro):
    r = em_dezembro.responder("o que vence esta semana?")
    r = em_dezembro.responder("e semana que vem?", r["conversa_id"])
    assert "luz" in r["mensagem"]["texto"] and "gás" not in r["mensagem"]["texto"]   # segue só o que vence
    em_dezembro.hoje = lambda: date(2027, 1, 20)
    assert "Já passou" in em_dezembro.responder("quanto falta para a reunião de pais?")["mensagem"]["texto"]


@pytest.mark.parametrize("pergunta", ["como pegar o dia da semana em sql?", "o que é uma agenda?", "quanto falta para o natal?"])
def test_outras_perguntas_seguem_o_caminho_de_sempre(em_dezembro, pergunta):
    assert "agenda" not in em_dezembro.responder(pergunta)["mensagem"]["meta"]


def test_contar_e_conferir_nao_sao_agenda(em_dezembro):
    assert em_dezembro.responder("tenho prova de história amanhã")["mensagem"]["meta"]["tipo"] == "relato"
    assert em_dezembro.responder("a conta de luz vence dia 12?")["mensagem"]["texto"].startswith("**Não é")


def test_amanha_e_guardado_com_a_data(em_dezembro):
    r = em_dezembro.responder("a entrevista é amanhã às 14h")
    assert r["mensagem"]["meta"]["guardar"]["frase"] == "a entrevista é dia 29 de dezembro de 2026 às 14h"
    assert relato.ler("amanhã eu tenho prova").frase == "eu tenho prova amanhã"


def test_segredo_com_data_nao_entra(em_dezembro):
    em_dezembro.cofre.criar("frase longa do cofre")
    em_dezembro.ensinar("O código do cartão é dia 29", pergunta="o código do cartão", sensivel=True)
    assert "código" not in em_dezembro.responder("o que tenho amanhã?")["mensagem"]["texto"]
