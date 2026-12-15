"""
Assunto exato (2.23), contra os addons REAIS da loja, na busca Calibrada.
Roda só com a loja:  pytest tests/test_assunto_exato.py --loja ../aprendiz-addons

Quando a pergunta traz inteiro um assunto declarado (linha A:) de um conhecimento,
na mesma ordem, ela fala dele. Os casos de "continua igual" são os que uma regra
frouxa demais estragaria: o 1º lugar seguro, a pergunta que já fala do assunto,
radicais curtos que se confundem e reescritas que trocam palavras.
"""
import importlib.util
from pathlib import Path

import pytest

from aprendiz.core import Assistente
from aprendiz.memoria import Banco

pytestmark = pytest.mark.loja

# As perguntas aqui não são as da homologação: são outras formas de pedir o mesmo.
TROCA = [
    ("o meu python ficou lento", "mais rápido|medir desempenho"),
    ("como salvar uma versão do projeto no git", "commit"),
    ("qual programa para escrever código", "ide"),
    ("como numerar linhas numa consulta", "row_number"),
    ("tenho dados repetidos no banco", "normalização"),
    ("como transformar o script em exe", "executável"),
]

CONTINUA = [
    ("o que mudou com o acordo ortográfico", "acordo ortografico"),   # a pergunta do 1º já fala disso
    ("não repetir código", "dry"),                                    # 1º lugar seguro
    ("como fazer bolo de cenoura", None),                             # "como" ≠ "comando"
    ("pra que serve o with no sql", "cte"),                           # "serve" ≠ "server", e fora de ordem
    ("campo vazio no banco de dados", "null"),                        # a reescrita não decide
]

def _addons_da_homologacao() -> list[str]:
    caminho = Path(__file__).resolve().parent.parent / "ferramentas" / "homologar.py"
    spec = importlib.util.spec_from_file_location("homologar_assunto", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo.ADDONS


@pytest.fixture(scope="module")
def assistente(pasta_loja, tmp_path_factory):
    a = Assistente(Banco(tmp_path_factory.mktemp("assunto") / "base.db"))
    for id_ in _addons_da_homologacao():   # os mesmos addons da homologação
        a.instalar_addon((pasta_loja / "addons" / f"{id_}.aprendiz").read_bytes())
    return a


def _titulo(assistente, pergunta):
    r = assistente.responder(pergunta, busca="calibrado")
    fontes = r["mensagem"]["meta"].get("fontes") or []
    return fontes[0]["titulo"].lower() if fontes else None


@pytest.mark.parametrize("pergunta, esperado", TROCA)
def test_assunto_exato_decide(assistente, pergunta, esperado):
    titulo = _titulo(assistente, pergunta)
    assert titulo and any(e in titulo for e in esperado.split("|")), titulo


@pytest.mark.parametrize("pergunta, esperado", CONTINUA)
def test_assunto_exato_nao_atrapalha(assistente, pergunta, esperado):
    titulo = _titulo(assistente, pergunta)
    if esperado is None:
        assert titulo is None or "comando" not in titulo, titulo
    else:
        assert titulo and esperado in titulo, titulo


def test_so_na_calibrada(assistente):
    """Nas outras buscas a confiança é relativa (o 1º vale 1), então a regra não age."""
    r = assistente.responder("o meu python ficou lento", busca="bm25")
    detalhes = [c.get("detalhes") or {} for e in r["mensagem"]["meta"]["explicacao"]["etapas"]
                if isinstance(e, dict) for c in (e.get("dados") or {}).get("candidatos") or []]
    assert not any("assunto exato" in d for d in detalhes)
