"""
Relato (2.30): quem conta algo ("a conta de luz vence dia 10") recebe a oferta de
guardar. Nada é gravado sem o "sim", o que está no cofre não vaza na conversa e
uma dúvida contada ("minha consulta está lenta") continua sendo dúvida.
"""

from __future__ import annotations

import json

import pytest

from aprendiz.capacidades import relato


@pytest.fixture
def conversa(assistente):
    """Manda mensagens na mesma conversa e devolve a última resposta."""
    estado = {"id": None}

    def mandar(*mensagens, **extra):
        for m in mensagens:
            r = assistente.responder(m, estado["id"], **extra)
            estado["id"] = r["conversa_id"]
        return r["mensagem"]
    return mandar


def _guardados(assistente):
    return [c["conteudo"] for c in assistente.banco.todos_conhecimentos() if not c.get("addon_id")]


@pytest.mark.parametrize("frase, sujeito, valor", [
    ("A conta de luz vence dia 10.", "A conta de luz", "dia 10"),
    ("minha tabela de preços está na gaveta", "minha tabela de preços", "na gaveta"),
    ("a senha do wifi mudou", "a senha do wifi", ""),
    ("moro em Curitiba", "", "moro em Curitiba"),
    ("os remédios ficam na prateleira", "os remédios", "na prateleira"),   # "ficam", e não "fica" + "m"
])
def test_le_o_que_a_pessoa_conta(frase, sujeito, valor):
    lido = relato.ler(frase)
    assert (lido.sujeito, lido.valor) == (sujeito, valor)


@pytest.mark.parametrize("frase", [
    "qual a senha do wifi", "a senha do wifi é casa123?", "a consulta está muito lenta", "o que é ponteiro",
    "o relatório sai em branco", "bom dia", "a farmácia fecha que horas", "a variável é global ou local", "a senha do banco",
])
def test_pergunta_e_problema_nao_sao_relato(frase):
    assert relato.ler(frase) is None


@pytest.mark.parametrize("sim", ["sim", "Guardar isso", "pode guardar"])
def test_so_guarda_depois_do_sim(assistente, conversa, sim):
    r = conversa("a conta de luz vence dia 10")
    assert r["meta"]["tipo"] == "relato" and r["meta"]["guardar"]["troca"] is False
    assert not _guardados(assistente)
    assert conversa(sim)["meta"]["tipo"] == "ensino"
    assert "dia 10" in conversa("quando vence a conta de luz?")["texto"]


def test_se_o_dono_ja_ensinou_tudo_era_pergunta(assistente, conversa):
    assistente.ensinar("Abre das 8h às 12h.", pergunta="a farmácia abre no domingo")
    r = conversa("a farmácia abre no domingo")
    assert r["meta"]["tipo"] == "conhecimento" and "8h às 12h" in r["texto"]


def test_nao_ou_outro_assunto_nao_guarda(assistente, conversa):
    assert "não guardei" in conversa("o portão fecha às 22h", "não")["texto"]
    conversa("o portão fecha às 22h", "qual a capital da França?", "sim")
    assert not _guardados(assistente)


def test_fato_que_ja_existe_e_trocado(assistente, conversa):
    r = conversa("aprenda que a vaga da garagem é a 32", "a vaga da garagem é a 40")
    assert r["meta"]["guardar"]["troca"] and "32" in r["texto"]
    conversa("sim")
    assert _guardados(assistente) == ["A vaga da garagem é a 40."]
    assert "já tenho" in conversa("a vaga da garagem é a 40")["texto"]


def test_o_que_esta_no_cofre_nao_vaza(assistente, conversa):
    assistente.cofre.criar("frase longa do cofre")
    conversa("aprenda em segredo que a senha do banco é girafa77")
    r = conversa("a senha do banco é zebra99")
    assert "guardar" not in r["meta"] and "girafa77" not in json.dumps(r)
    gravado = " ".join(m["texto"] + json.dumps(m["meta"] or {}) for c in assistente.banco.listar_conversas()
                       for m in assistente.banco.listar_mensagens(c["id"]))
    assert "zebra99" not in gravado and "girafa77" not in gravado


@pytest.mark.parametrize("frase, guardado", [
    ("anote que o passaporte está na gaveta", "O passaporte está na gaveta"),
    ("lembrete: levar o carro na sexta", "Levar o carro na sexta"),
])
def test_nota_continua_igual(assistente, conversa, frase, guardado):
    conversa(frase)
    assert _guardados(assistente)[0].rstrip(".") == guardado


def test_guardei_nao_e_guarde(assistente, conversa):
    """Até a 2.29, "guardei o passaporte…" gravava "I o passaporte…"."""
    assert conversa("guardei o passaporte na gaveta do quarto")["meta"]["tipo"] == "relato"
    assert not _guardados(assistente)
