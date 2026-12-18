"""Raciocínio (2.24): leitura da pergunta complexa, dados e regras dos addons, e a resposta montada."""

import json
from datetime import date

import pytest

from aprendiz.addons.pacote import ErroAddon, criar_pacote, ler_pacote
from aprendiz.capacidades import raciocinio
from aprendiz.capacidades.ponte import Ponte

DADOS = [
    {"chave": "regime", "valor": "simples", "rotulo": "Simples", "formas": ["sou do simples"]},
    {"chave": "cliente", "valor": "empresa", "rotulo": "vende para empresas", "formas": ["vendo * para empresas"]},
]


def papeis(mensagem):
    return [(t.papel, t.texto) for t in raciocinio.ler(mensagem, DADOS).trechos]


# ------------------------------------------------------------ leitura
def test_separa_o_caso_das_perguntas():
    leitura = raciocinio.ler("Sou do Simples, vendo peças para empresas e quero saber se compensa sair, e o que "
                             "muda na minha nota", DADOS)
    assert [t.papel for t in leitura.trechos].count("pergunta") == 2
    assert leitura.trechos[0].papel == "fato"
    assert leitura.dados["regime"] == ["simples"] and leitura.dados["cliente"] == ["empresa"]


def test_sintoma_e_pergunta_vaga():
    leitura = raciocinio.ler("O item deu REG-011, o que eu faço?")
    assert [t.papel for t in leitura.trechos] == ["sintoma", "pergunta"]
    assert leitura.trechos[1].vaga and [p.texto for p in leitura.partes] == ["O item deu REG-011"]


def test_nao_corta_o_que_e_uma_pergunta_so():
    assert len(papeis("qual a diferença entre simulado e calculado?")) == 1
    assert len(papeis("Se eu abrir para a equipe, é seguro?")) == 1
    assert len(papeis("quem paga o difal e até quando ele existe?")) == 2


def test_quem_pergunta_e_outro():
    assert papeis("O fiscal quer saber de onde sai a alíquota") == [("pergunta", "de onde sai a alíquota")]


@pytest.mark.parametrize("mensagem,esperado", [
    ("vendo de São Paulo para a Bahia", ["SP", "BA"]),
    ("de SP para MS", ["SP", "MS"]),
    ("vendo para o Mato Grosso do Sul", ["MS"]),
    ("mando para o Pará", ["PA"]),
    ("vou mandar para a loja", None),
])
def test_estados(mensagem, esperado):
    assert raciocinio.ler_dados(mensagem, [])[0].get("uf") == esperado


def test_anos_negacao_e_ano_que_vem():
    assert raciocinio.ler_dados("em 2026 e em 04/01/27", [])[0]["ano"] == ["2026", "2027"]
    assert raciocinio.ler_dados("o que muda ano que vem", [])[0]["ano"] == [str(date.today().year + 1)]
    assert "regime" not in raciocinio.ler_dados("não sou do simples", DADOS)[0]


def test_condicoes():
    dados = {"regime": ["simples"], "ano": ["2026", "2027"], "estados": ["2"]}
    ler = raciocinio.ler_condicoes
    assert raciocinio.vale(ler("regime=simples; ano>=2027"), dados)
    assert raciocinio.vale(ler("estados>=2"), dados)
    assert not raciocinio.vale(ler("regime=real"), dados)
    assert not raciocinio.vale(ler("cliente!=empresa"), dados)     # não foi dito: a regra não supõe
    with pytest.raises(ValueError):
        ler("regime é simples")


# ------------------------------------------------------------ addon
def fragmento(ref, perguntas, conteudo, **teia):
    return {"pergunta": perguntas[0], "variacoes": perguntas[1:], "conteudo": conteudo, "tipo": "pergunta",
            "teia": {"ref": ref, "assuntos": [], "porques": [], **teia}}


ADDON = [
    fragmento("dentro-fora", ["recolho por dentro ou por fora do das", "compensa recolher por fora"],
              "Texto completo sobre a opção de recolher por fora do DAS.",
              breve="A opção é por semestre.", fazer="Compare na aba Antes e depois.", dados=DADOS,
              regras=[{"se": "regime=simples; cliente=empresa", "texto": "Para empresas, por fora tende a compensar."}]),
    fragmento("nota", ["o que muda na minha nota", "a nota destaca o imposto"],
              "Texto completo sobre a nota.", breve="A nota passa a destacar a CBS."),
    fragmento("rede", ["posso usar a ferramenta pela rede", "é seguro abrir para a equipe"],
              "Com o código de acesso, outros computadores entram."),
    fragmento("comparar", ["qual a diferença entre comparar datas e antes e depois"],
              "Comparar datas parte do valor líquido; antes e depois, do preço."),
]
MANIFESTO = {"id": "aplicacao-ferramenta", "nome": "Ferramenta", "versao": "1.0.0", "autor": "Teste",
             "descricao": "Teste.", "licenca": "MIT", "origem": "terceiros"}


@pytest.fixture
def na_ferramenta(assistente, tmp_path):
    pasta = tmp_path / "ferramentas"
    pasta.mkdir()
    (pasta / "ferramenta.json").write_text(json.dumps({
        "ponte": 1, "papel": "ferramenta", "id": "ferramenta", "nome": "Ferramenta", "versao": "1.0.0",
        "addon_recomendado": "aplicacao-ferramenta",
        "acoes": [{"nome": "comparar", "parametros": {"data_1": {"tipo": "data", "obrigatorio": True}},
                   "exemplos": ["comparar datas", "qual a diferença de imposto entre hoje e 01/03/2027"]},
                  {"nome": "resumir", "parametros": {}, "exemplos": ["resume a nota", "quais itens estão na nota"]}],
    }), encoding="utf-8")
    assistente.instalar_addon(criar_pacote(MANIFESTO, ADDON))
    assistente.ponte = Ponte(pastas=[pasta], execucao=tmp_path)

    def perguntar(mensagem, conversa=None):
        r = assistente.responder(mensagem, conversa, ferramenta="ferramenta")
        return r["mensagem"]["texto"], r["mensagem"]["meta"], r["conversa_id"]
    return perguntar


def test_campos_do_raciocinio_passam_pelo_pacote():
    teia = ler_pacote(criar_pacote(MANIFESTO, ADDON)).conhecimentos[0]["teia"]
    assert teia["breve"] == "A opção é por semestre." and teia["regras"][0]["se"] == "regime=simples; cliente=empresa"
    assert teia["dados"][0]["formas"] == ["sou do simples"]


def test_regra_com_condicao_invalida_e_recusada():
    ruim = [fragmento("x", ["x"], "y", regras=[{"se": "é do simples", "texto": "z"}])]
    with pytest.raises(ErroAddon):
        criar_pacote(MANIFESTO, ruim)


def test_resposta_montada_com_o_caso_as_partes_e_o_proximo_passo(na_ferramenta):
    texto, meta, _ = na_ferramenta("Sou do Simples, vendo peças para empresas e quero saber se compensa recolher por "
                                   "fora, e o que muda na minha nota")
    assert meta["tipo"] == "conhecimento" and len(meta["fontes"]) == 2
    assert texto.index("Para empresas, por fora tende a compensar") < texto.index("A opção é por semestre")
    assert "passa a destacar a CBS" in texto and "**Próximo passo:** Compare na aba" in texto


def test_a_regra_so_vale_para_quem_contou_o_caso(na_ferramenta):
    texto, _, _ = na_ferramenta("Compensa recolher por fora, e o que muda na minha nota?")
    assert "tende a compensar" not in texto


def test_o_caso_contado_antes_continua_valendo(na_ferramenta):
    _, _, conversa = na_ferramenta("Sou do Simples e vendo peças para empresas. O que muda na minha nota?")
    texto, _, _ = na_ferramenta("e compensa recolher por fora?", conversa)
    assert "Para empresas, por fora tende a compensar" in texto


def test_parte_sem_resposta_e_dita(na_ferramenta):
    texto, _, _ = na_ferramenta("O que muda na minha nota e quem descobriu o Brasil?")
    assert "A nota passa a destacar" in texto and "quem descobriu o Brasil" in texto and "Não tenho nada" in texto


def test_duvida_nao_vira_comando_e_comando_continua_comando(na_ferramenta):
    _, meta, _ = na_ferramenta("Qual a diferença entre comparar datas e antes e depois, e qual eu uso?")
    assert meta["tipo"] != "ferramenta" and meta["fontes"]
    _, meta, _ = na_ferramenta("qual a diferença de imposto entre hoje e 01/03/2027")
    assert meta["tipo"] == "ferramenta"
    _, meta, _ = na_ferramenta("quais itens estão na nota?")
    assert meta["tipo"] == "ferramenta"


def test_sem_nada_perto_diz_que_nao_sabe(na_ferramenta):
    texto, meta, _ = na_ferramenta("Minha laje está com goteira. Como conserto, e quanto cimento compro?")
    assert meta["tipo"] == "desconhecido" and not meta["fontes"] and "não chutar" in texto


def test_o_que_o_dono_ensinou_vale_mais(na_ferramenta, assistente):
    assistente.ensinar("Na nossa empresa, só com autorização da TI.", pergunta="posso usar a ferramenta pela rede")
    texto, _, _ = na_ferramenta("Posso usar a ferramenta pela rede, e o que muda na minha nota?")
    assert "autorização da TI" in texto and "código de acesso" not in texto


def test_fora_da_ferramenta_nada_muda(assistente):
    assistente.ensinar("A senha é casa123.", pergunta="senha do wifi")
    assistente.ensinar("8h às 20h.", pergunta="horário da farmácia")
    r = assistente.responder("qual a senha do wifi e qual o horário da farmácia?")["mensagem"]
    assert "casa123" in r["texto"] and "8h às 20h" in r["texto"]
