"""
Homologação contra os addons REAIS da loja, como teste automático.

Opcional e lento (~2 min). Roda só quando a loja é informada:

    pytest --loja ../aprendiz-addons
    APRENDIZ_LOJA=../aprendiz-addons pytest

São 249 perguntas de gente de verdade (ferramentas/homologar.py). Cada busca
tem um PISO: o número de acertos da 2.5.1. Uma mudança que derrube o piso
é regressão; uma que suba, atualize o piso aqui e nos documentos.
"""

import importlib.util
import json
import random
import shutil
import unicodedata
from pathlib import Path

import pytest

from aprendiz.core import Assistente
from aprendiz.memoria import Banco

pytestmark = pytest.mark.loja

PISOS = {"hibrido": 237, "bm25": 227, "calibrado": 246, "tfidf": 211, "fuzzy": 162}
# Base pessoal (2.7, homologar.py --pessoal), na busca padrão: acertos mínimos
# e o máximo de perguntas sem resposta em que pode inventar.
PISO_PESSOAL = {"busca": "calibrado", "acertos": 41, "inventou": 1}
# Perguntas novas (2.29, homologar.py --novas): o máximo de respostas erradas dadas com
# certeza e o mínimo de certas (afirmadas ou mostradas com aviso). Só a prova 3, na 2.28: 33 e 36.
# Eram 22 e 138 com 290 perguntas; com a prova 4 (2.30) são 380.
PISO_NOVAS = {"enganou": 26, "certas": 182}
# Relatos (2.30): de 75 contos, os que ficam sem a oferta de guardar; de 75 dúvidas, as que a recebem.
# Memória pessoal (2.31): de umas 30 perguntas por grupo sobre o que a pessoa contou, as que ficam sem resposta certa.
MEMORIA_ERROS = 2
PISO_RELATOS = {"perdeu": 8, "demais": 4}

# Fração mínima de perguntas que continuam certas depois de cada transformação
# (busca Híbrida). Medido na 2.5.1: 100% em quase todas; erros de digitação, 98%.
PISOS_METAMORFICOS = {
    "maiusculas": 1.0, "pontuacao": 1.0, "por_favor": 1.0, "me_explica": 1.0,
    "espacos": 1.0, "abrev": 1.0, "sem_acento": 0.98, "digitacao": 0.97,
}


def carregar_homologar():
    caminho = Path(__file__).resolve().parent.parent / "ferramentas" / "homologar.py"
    spec = importlib.util.spec_from_file_location("homologar", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="module")
def homologar():
    return carregar_homologar()


@pytest.fixture(scope="module")
def banco_da_loja(homologar, pasta_loja, tmp_path_factory):
    """Instala os addons uma vez; cada teste recebe uma CÓPIA limpa do banco."""
    caminho = tmp_path_factory.mktemp("loja") / "base.db"
    banco = Banco(caminho)
    a = Assistente(banco)
    for id_ in homologar.ADDONS:
        a.instalar_addon((pasta_loja / "addons" / f"{id_}.aprendiz").read_bytes())
    banco.fechar()
    return caminho


@pytest.fixture
def com_loja(banco_da_loja, tmp_path):
    copia = tmp_path / "homologacao.db"
    shutil.copy(banco_da_loja, copia)
    banco = Banco(copia)
    yield Assistente(banco)
    banco.fechar()


def acertos(h, a, busca):
    certos, conversa = 0, None
    for _, pergunta, esperado in h.CASOS:
        if pergunta not in h.SEGUIR:
            conversa = None
        r = a.responder(pergunta, conversa_id=conversa, busca=busca, resposta="trabalhada")
        conversa = r["conversa_id"]
        certos += h.confere(r, esperado)
    return certos


@pytest.mark.parametrize("busca", sorted(PISOS))
def test_homologacao_nao_cai_abaixo_do_piso(homologar, com_loja, busca):
    obtido = acertos(homologar, com_loja, busca)
    assert obtido >= PISOS[busca], f"{busca}: {obtido}/{len(homologar.CASOS)} (piso {PISOS[busca]})"


# ------------------------------------------------------------ metamórficos
def _sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def _digitacao(s, rnd):
    ps = s.split()
    idx = [i for i, p in enumerate(ps) if len(p) >= 6 and p.isalpha()]
    if not idx:
        return None
    i = rnd.choice(idx)
    p = ps[i]
    j = rnd.randrange(1, len(p) - 2)
    ps[i] = p[:j] + p[j + 1] + p[j] + p[j + 2:]
    return " ".join(ps)


def _abrev(s, _):
    if not any(x in s for x in ("você", "porque", "por que", "que ")):
        return None
    return s.replace("você", "vc").replace("porque", "pq").replace("por que", "pq").replace("que ", "q ")


TRANSFORMACOES = {
    "maiusculas": lambda s, r: s.upper(),
    "sem_acento": lambda s, r: _sem_acento(s),
    "pontuacao": lambda s, r: s.rstrip("?!.") + "???",
    "por_favor": lambda s, r: "por favor, " + s,
    "me_explica": lambda s, r: "me explica " + s,
    "espacos": lambda s, r: "  " + s.replace(" ", "   ") + "  ",
    "digitacao": _digitacao,
    "abrev": _abrev,
}


def test_metamorficos_na_loja(homologar, com_loja):
    h, a = homologar, com_loja
    rnd = random.Random(42)
    certos = {k: 0 for k in TRANSFORMACOES}
    total = {k: 0 for k in TRANSFORMACOES}
    for grupo, pergunta, esperado in h.CASOS:
        if (pergunta in h.SEGUIR or esperado in ("fundo", "panorama")
                or esperado.startswith(("tipo:", "!q:", "texto:"))
                or grupo in ("contexto", "conversa")):
            continue
        if not h.confere(a.responder(pergunta, busca="hibrido"), esperado):
            continue
        for nome, transformar in TRANSFORMACOES.items():
            nova = transformar(pergunta, rnd)
            if not nova or nova == pergunta:
                continue
            total[nome] += 1
            certos[nome] += h.confere(a.responder(nova, busca="hibrido"), esperado)
    abaixo = {k: f"{certos[k]}/{total[k]}" for k in TRANSFORMACOES
              if total[k] and certos[k] / total[k] < PISOS_METAMORFICOS[k]}
    assert not abaixo, abaixo


def test_base_pessoal_nao_cai_abaixo_do_piso(homologar, com_loja):
    """O uso principal: o dono ensina e pergunta (ferramentas/dados/base_pessoal.json)."""
    import json
    base = json.loads(homologar.BASE_PESSOAL.read_text(encoding="utf-8"))
    for fato in base["fatos"]:
        com_loja.ensinar(fato["conteudo"], pergunta=fato["pergunta"])
    certos, inventou = 0, 0
    for grupo, pergunta, esperado in base["casos"]:
        ok = homologar.confere(com_loja.responder(pergunta, busca=PISO_PESSOAL["busca"],
                                                  resposta="trabalhada"), esperado)
        certos += ok
        inventou += grupo == "sem resposta" and not ok
    assert certos >= PISO_PESSOAL["acertos"], f"base pessoal: {certos}/{len(base['casos'])}"
    assert inventou <= PISO_PESSOAL["inventou"], f"inventou em {inventou} perguntas sem resposta"


def test_perguntas_novas_ele_sabe_quando_nao_sabe(homologar, com_loja, pasta_loja):
    """Responder errado com certeza é pior do que dizer que não sabe (perguntas_novas.json)."""
    for id_ in homologar.ADDONS_DAS_NOVAS:
        com_loja.instalar_addon((pasta_loja / "addons" / f"{id_}.aprendiz").read_bytes())
    conta = homologar.medir_novas(com_loja)
    assert conta["enganou"] <= PISO_NOVAS["enganou"], conta
    assert conta["certo"] + conta["ajudou"] >= PISO_NOVAS["certas"], conta


def test_relatos_oferece_guardar_so_o_que_e_da_pessoa(homologar, com_loja, pasta_loja):
    """Contar algo dela recebe a oferta de guardar; contar uma dúvida, a resposta (relatos.json)."""
    for id_ in homologar.ADDONS_DAS_NOVAS:
        com_loja.instalar_addon((pasta_loja / "addons" / f"{id_}.aprendiz").read_bytes())
    frases = json.loads((homologar.PERGUNTAS_NOVAS.parent / "relatos.json").read_text(encoding="utf-8"))["frases"]
    perdeu, demais = [], []
    for f in frases:
        ofereceu = com_loja.responder(f["frase"])["mensagem"]["meta"]["tipo"] == "relato"
        if ofereceu != f["conta"]:
            (perdeu if f["conta"] else demais).append(f["frase"])
    assert len(perdeu) <= PISO_RELATOS["perdeu"], perdeu
    assert len(demais) <= PISO_RELATOS["demais"], demais


@pytest.mark.parametrize("grupo", ["ajuste", "prova"])
def test_memoria_pessoal_acha_o_que_a_pessoa_contou(homologar, com_loja, pasta_loja, grupo):
    """Conta, confirma com "sim" e pergunta com outras palavras (memoria_pessoal.json)."""
    for id_ in homologar.ADDONS_DAS_NOVAS:
        com_loja.instalar_addon((pasta_loja / "addons" / f"{id_}.aprendiz").read_bytes())
    dados = json.loads((homologar.PERGUNTAS_NOVAS.parent / "memoria_pessoal.json").read_text(encoding="utf-8"))
    fatos = [f for f in dados["fatos"] if f["grupo"] == grupo]
    for f in fatos:
        com_loja.responder("sim", com_loja.responder(f["conta"])["conversa_id"])
    errou = []
    for p in (p for f in fatos for p in f["perguntas"]):
        m = com_loja.responder(p["pergunta"])["mensagem"]
        if m["meta"]["tipo"] != "conhecimento" or p["certo"].lower() not in m["texto"].lower():
            errou.append(p["pergunta"])
    assert len(errou) <= MEMORIA_ERROS, errou
    inventou = [p for p in dados["sem resposta"]
                if com_loja.responder(p)["mensagem"]["meta"]["tipo"] == "conhecimento"]
    assert not inventou, inventou


@pytest.mark.parametrize("grupo", ["ajuste", "prova"])
def test_conversas_sobre_o_que_a_pessoa_ensinou(homologar, com_loja, pasta_loja, grupo):
    """Continuar, conferir, corrigir, esquecer e pedir tudo (conversas_pessoais.json)."""
    for id_ in homologar.ADDONS_DAS_NOVAS:
        com_loja.instalar_addon((pasta_loja / "addons" / f"{id_}.aprendiz").read_bytes())
    dados = json.loads((homologar.PERGUNTAS_NOVAS.parent / "conversas_pessoais.json").read_text(encoding="utf-8"))
    dados = dados["grupos"][grupo]
    errou = []
    for conversa in dados["conversas"]:
        for c in com_loja.banco.todos_conhecimentos():   # cada conversa começa com os mesmos fatos
            if not c.get("addon_id"):
                com_loja.banco.remover_conhecimento(c["id"])
        for f in dados["fatos"]:
            com_loja.ensinar(f[0].upper() + f[1:])
        id_ = None
        for fala, tem, nao_tem in conversa:
            r = com_loja.responder(fala, id_)
            id_, texto = r["conversa_id"], r["mensagem"]["texto"].lower()
            certo = texto.lstrip("*").startswith(tem) if tem in ("sim", "não") else tem.lower() in texto
            if not certo or (nao_tem and nao_tem.lower() in texto):
                errou.append((fala, texto[:120]))
                break
    assert len(errou) <= 1, errou


@pytest.mark.parametrize("grupo", ["ajuste", "prova"])
def test_agenda_do_que_a_pessoa_contou(homologar, com_loja, pasta_loja, grupo):
    """ "o que vence esta semana?", "quanto falta para…?" (agenda_pessoal.json), num dia fixo."""
    from datetime import date
    for id_ in homologar.ADDONS_DAS_NOVAS:
        com_loja.instalar_addon((pasta_loja / "addons" / f"{id_}.aprendiz").read_bytes())
    dados = json.loads((homologar.PERGUNTAS_NOVAS.parent / "agenda_pessoal.json").read_text(encoding="utf-8"))
    com_loja.hoje = lambda: date.fromisoformat(dados["hoje"])
    com_loja._contado_em = lambda c: com_loja.hoje()
    for f in dados["grupos"][grupo]["fatos"]:
        com_loja.responder("sim", com_loja.responder(f)["conversa_id"])
    errou = []
    for pergunta, tem, nao_tem in dados["grupos"][grupo]["perguntas"]:
        texto = com_loja.responder(pergunta)["mensagem"]["texto"].lower()
        if not all(t in texto for t in tem) or any(t in texto for t in nao_tem):
            errou.append((pergunta, texto[:150]))
    assert not errou, errou


@pytest.mark.parametrize("grupo", ["ajuste", "prova"])
def test_escrita_rapida(homologar, com_loja, pasta_loja, grupo):
    """ "qd vence a luz", "minha moto ta na oficina" (escrita_rapida.json), num dia fixo."""
    from datetime import date
    for id_ in homologar.ADDONS_DAS_NOVAS:
        com_loja.instalar_addon((pasta_loja / "addons" / f"{id_}.aprendiz").read_bytes())
    dados = json.loads((homologar.PERGUNTAS_NOVAS.parent / "escrita_rapida.json").read_text(encoding="utf-8"))
    hoje = date.fromisoformat(dados["hoje"])
    com_loja.hoje = lambda: hoje
    com_loja._contado_em = lambda c: hoje
    dados, errou = dados["grupos"][grupo], []

    def fatos():
        return sorted(c["conteudo"] for c in com_loja.banco.todos_conhecimentos() if not c.get("addon_id"))

    inicio = None
    for conversa in dados["conversas"]:
        if inicio is None or fatos() != inicio:      # cada conversa começa com os mesmos fatos
            for c in com_loja.banco.todos_conhecimentos():
                if not c.get("addon_id"):
                    com_loja.banco.remover_conhecimento(c["id"])
            for f in dados["fatos"]:
                com_loja.responder("sim", com_loja.responder(f)["conversa_id"])
            inicio = fatos()
            assert len(inicio) == len(dados["fatos"]), inicio
        id_ = None
        for fala, tem, nao_tem in conversa:
            r = com_loja.responder(fala, id_)
            id_, texto = r["conversa_id"], r["mensagem"]["texto"].lower()
            certo = texto.lstrip("*").startswith("não é o que") if tem == ["não"] else all(t in texto for t in tem)
            if not certo or any(t in texto for t in nao_tem) or r["mensagem"]["meta"]["tipo"] == "incerto":
                errou.append((fala, texto[:120]))
                break
    assert not errou, errou
