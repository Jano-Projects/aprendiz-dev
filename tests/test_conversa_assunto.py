"""
O assunto da conversa desempata a busca (2.22), contra os addons REAIS da loja.
Roda só com a loja:  pytest tests/test_conversa_assunto.py --loja ../aprendiz-addons

Cada caso é uma conversa de duas perguntas. A segunda não diz o assunto
("como declarar uma variável?") e precisa seguir a primeira; quando ela nomeia
outro assunto ("... em c"), a conversa muda junto.
"""
import pytest

from aprendiz.core import Assistente
from aprendiz.memoria import Banco

pytestmark = pytest.mark.loja

ADDONS = ["compreensao-portugues", "dialogo-portugues", "vetores-portugues", "python-basico",
          "c-basico", "c-intermediario", "sql-basico", "prog-logica"]

CONVERSAS = [
    # (1ª pergunta, 2ª pergunta, trecho do título esperado na 2ª resposta)
    ("como criar uma lista em python", "como declarar uma variável?", "em python"),
    ("o que é ponteiro em c", "como declarar uma variável?", "em c"),
    ("o que é uma função em python", "como imprimir na tela?", "python"),
    ("o que é uma função em c", "como imprimir na tela?", "printf"),
    ("como criar uma lista em python", "e pegar só os 3 primeiros caracteres de um texto?", "fatiar"),
    # Mudar de assunto continua livre: a pergunta nomeia o novo assunto.
    ("como criar uma lista em python", "como declarar uma variável em c", "em c"),
    ("o que é ponteiro em c", "como criar uma lista em python", "lista em python"),
]


@pytest.fixture(scope="module")
def assistente(pasta_loja, tmp_path_factory):
    a = Assistente(Banco(tmp_path_factory.mktemp("conversa") / "base.db"))
    for id_ in ADDONS:
        a.instalar_addon((pasta_loja / "addons" / f"{id_}.aprendiz").read_bytes())
    return a


@pytest.mark.parametrize("busca", ["calibrado", "hibrido"])
@pytest.mark.parametrize("primeira, segunda, esperado", CONVERSAS)
def test_segunda_pergunta_segue_a_conversa(assistente, busca, primeira, segunda, esperado):
    r1 = assistente.responder(primeira, busca=busca)
    r2 = assistente.responder(segunda, conversa_id=r1["conversa_id"], busca=busca)
    fontes = r2["mensagem"]["meta"].get("fontes") or []
    assert fontes, r2["mensagem"]["texto"][:120]
    assert esperado in fontes[0]["titulo"].lower()


def test_sem_conversa_nada_muda(assistente):
    """Fora de uma conversa (1ª pergunta), o desempate não age."""
    r = assistente.responder("como declarar uma variável?", busca="calibrado")
    assert r["mensagem"]["meta"]["fontes"][0]["titulo"].lower().endswith("em c")
