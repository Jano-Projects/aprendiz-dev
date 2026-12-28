"""Ponte Jano: descoberta de ferramentas, interpretação de comandos e chamada (docs/referencia/ponte.md)."""

import json
from pathlib import Path
import threading
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from aprendiz.capacidades.ponte import Ponte, extrair_datas, extrair_numeros

HOJE = date(2026, 12, 3)
TOKEN = "segredo-de-teste"

MANIFESTO = {
    "ponte": 1, "papel": "ferramenta", "id": "teste", "nome": "Ferramenta de teste",
    "versao": "0.1.0",
    "acoes": [
        {"nome": "somar", "descricao": "Soma dois números.",
         "parametros": {"a": {"tipo": "decimal", "obrigatorio": True, "descricao": "Primeiro número"},
                        "b": {"tipo": "decimal", "obrigatorio": True, "descricao": "Segundo número"}},
         "exemplos": ["quanto é 2 mais 3", "soma 10 com 4"]},
        {"nome": "comparar", "descricao": "Compara um item em duas datas.",
         "parametros": {"item": {"tipo": "texto", "obrigatorio": True, "descricao": "Produto"},
                        "data_1": {"tipo": "data", "obrigatorio": True},
                        "data_2": {"tipo": "data", "obrigatorio": True}},
         "exemplos": ["qual a diferença de imposto entre hoje e 01/03/2027"]},
        {"nome": "salvar", "descricao": "Salva o arquivo.", "parametros": {},
         "exemplos": ["salva o arquivo agora"], "confirmar": True},
    ],
}


class _Ferramenta(BaseHTTPRequestHandler):
    recebidos: list = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        if self.headers.get("Authorization") != f"Bearer {TOKEN}":
            return self._json(401, {"ok": False, "erro": {"codigo": "nao_autorizado", "mensagem": "x"}})
        pedido = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Ferramenta.recebidos.append(pedido)
        p = pedido["parametros"]
        if pedido["acao"] == "somar":
            return self._json(200, {"ok": True, "resultado": {"soma": p["a"] + p["b"]},
                                    "mensagem": f"Deu {p['a'] + p['b']}."})
        if pedido["acao"] == "comparar" and p["item"] == "chocolate":
            return self._json(409, {"ok": False, "erro": {
                "codigo": "ambiguo", "mensagem": "Qual chocolate?", "campo": "item",
                "opcoes": ["chocolate em barra", "bombom"]}})
        return self._json(200, {"ok": True, "mensagem": f"{pedido['acao']} feito."})

    def _json(self, status, corpo):
        dados = json.dumps(corpo).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)


@pytest.fixture
def pastas(tmp_path):
    sistema, usuario, execucao = (tmp_path / n for n in ("sistema", "usuario", "execucao"))
    for p in (sistema, usuario, execucao):
        p.mkdir()
    return sistema, usuario, execucao


@pytest.fixture
def ponte(pastas):
    sistema, usuario, execucao = pastas
    (usuario / "teste.json").write_text(json.dumps(MANIFESTO), encoding="utf-8")
    return Ponte(pastas=[sistema, usuario], execucao=execucao, hoje=lambda: HOJE)


@pytest.fixture
def aberta(pastas):
    """A ferramenta de teste aberta: servidor local + arquivo de execução."""
    servidor = HTTPServer(("127.0.0.1", 0), _Ferramenta)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    (pastas[2] / "teste.json").write_text(json.dumps(
        {"ponte": 1, "id": "teste", "porta": servidor.server_address[1], "token": TOKEN}))
    _Ferramenta.recebidos = []
    yield _Ferramenta.recebidos
    servidor.shutdown()
    servidor.server_close()


@pytest.fixture
def no_modo_ferramenta(assistente, ponte):
    assistente.ponte = ponte
    estado = {"conversa": None}

    def falar(mensagem):
        r = assistente.responder(mensagem, estado["conversa"], ferramenta="teste")
        estado["conversa"] = r["conversa_id"]
        return r["mensagem"]["texto"], r["mensagem"]["meta"]["tipo"]
    return falar


# ------------------------------------------------------------- extração
def test_datas_na_ordem_e_relativas():
    datas, resto = extrair_datas("de hoje até 01/03/2027 e 2027-05-10, amanhã", HOJE)
    assert datas == ["2026-12-03", "2027-03-01", "2027-05-10", "2026-12-04"]
    assert "2027" not in resto


def test_data_invalida_fica_no_texto():
    datas, resto = extrair_datas("31/02/2027", HOJE)
    assert datas == [] and "31/02/2027" in resto


def test_numeros_com_virgula_e_por_extenso():
    assert extrair_numeros("some 2,5 e 3") == [2.5, 3]
    assert extrair_numeros("quanto é dois mais três") == [2, 3]


# ------------------------------------------------------------- descoberta
def test_usuario_prevalece_sobre_sistema(pastas, ponte):
    sistema = pastas[0]
    (sistema / "teste.json").write_text(json.dumps({**MANIFESTO, "versao": "9.9.9"}))
    assert ponte.ferramentas()["teste"]["versao"] == "0.1.0"


def test_ignora_manifesto_invalido_ou_com_id_trocado(pastas, ponte):
    usuario = pastas[1]
    (usuario / "quebrado.json").write_text("{nao é json")
    (usuario / "outro.json").write_text(json.dumps({**MANIFESTO, "id": "teste-2"}))
    (usuario / "aprendiz.json").write_text(json.dumps({"ponte": 1, "papel": "assistente", "id": "aprendiz"}))
    assert list(ponte.ferramentas()) == ["teste"]


def test_pasta_inexistente_nao_e_erro(tmp_path):
    assert Ponte(pastas=[tmp_path / "nada"], execucao=tmp_path).ferramentas() == {}


# ------------------------------------------------------------- interpretação
def test_reconhece_acao_e_parametros(ponte):
    pedido = ponte.interpretar("quanto é 7 mais 8?", "teste")
    assert pedido.acao == "somar" and pedido.parametros == {"a": 7, "b": 8} and not pedido.falta


def test_palavras_da_acao_separam_duvida_de_comando(pastas):
    sistema, usuario, execucao = pastas
    acao = {**MANIFESTO["acoes"][1], "palavras": ["imposto", "tributo"]}
    (usuario / "teste.json").write_text(json.dumps({**MANIFESTO, "acoes": [acao]}))
    p = Ponte(pastas=[usuario], execucao=execucao, hoje=lambda: HOJE)
    assert p.interpretar("qual a diferença entre cst e cclasstrib?", "teste") is None
    assert p.interpretar("qual a diferença de imposto do café entre hoje e 01/03/2027", "teste").acao == "comparar"
    assert p.interpretar("qual a diferença do café entre hoje e 01/03/2027", "teste").acao == "comparar"  # a data basta


def test_mensagem_fora_do_assunto_nao_vira_comando(ponte):
    assert ponte.interpretar("qual a senha do wifi?", "teste") is None
    assert ponte.interpretar("quanto é 7 mais 8", "outra-ferramenta") is None


# ------------------------------------------------------------- conversa
def test_executa_no_modo_ferramenta(no_modo_ferramenta, aberta):
    texto, tipo = no_modo_ferramenta("quanto é 7 mais 8")
    assert tipo == "ferramenta" and texto == "Deu 15."
    assert aberta[0]["parametros"] == {"a": 7, "b": 8}


def test_fora_do_modo_ferramenta_nao_chama(assistente, ponte, aberta):
    assistente.ponte = ponte
    r = assistente.responder("quanto é 7 mais 8")
    assert r["mensagem"]["meta"]["tipo"] != "ferramenta" and aberta == []


def test_pergunta_o_que_falta_e_completa(no_modo_ferramenta, aberta):
    texto, _ = no_modo_ferramenta("qual a diferença de imposto entre hoje e 01/03/2027")
    assert "Produto" in texto
    texto, _ = no_modo_ferramenta("café")
    assert texto == "comparar feito."
    assert aberta[0]["parametros"] == {"item": "café", "data_1": "2026-12-03", "data_2": "2027-03-01"}


def test_ambiguidade_vira_pergunta_com_opcoes(no_modo_ferramenta, aberta):
    no_modo_ferramenta("qual a diferença de imposto entre hoje e 01/03/2027")
    texto, _ = no_modo_ferramenta("chocolate")
    assert "Qual chocolate?" in texto and "- bombom" in texto
    texto, _ = no_modo_ferramenta("bombom")
    assert texto == "comparar feito." and aberta[-1]["parametros"]["item"] == "bombom"


def test_confirma_antes_de_gravar(no_modo_ferramenta, aberta):
    texto, _ = no_modo_ferramenta("salva o arquivo agora")
    assert "Confirma?" in texto and aberta == []
    assert "Salva o arquivo." in texto and "()" not in texto   # diz o que vai fazer, sem parênteses vazios
    texto, _ = no_modo_ferramenta("sim")
    assert texto == "salvar feito." and aberta[0]["confirmado"] is True


def test_cancela(no_modo_ferramenta, aberta):
    no_modo_ferramenta("salva o arquivo agora")
    texto, _ = no_modo_ferramenta("não")
    assert texto == "Tudo bem, não fiz nada." and aberta == []


@pytest.mark.parametrize("pergunta", ["o que posso pedir aqui?", "quais comandos?", "o q vc faz aqui"])
def test_o_que_posso_pedir_lista_as_acoes(no_modo_ferramenta, aberta, pergunta):
    texto, tipo = no_modo_ferramenta(pergunta)
    assert tipo == "ferramenta" and "Soma dois números." in texto and "*quanto é 2 mais 3*" in texto
    assert aberta == []                                  # só lista: não executa nada


def test_ferramenta_fechada(no_modo_ferramenta):
    texto, tipo = no_modo_ferramenta("quanto é 7 mais 8")
    assert tipo == "ferramenta" and "não está aberta" in texto


# ------------------------------------------------------------- registro e modo ferramenta
def test_aprendiz_se_registra_e_nao_aparece_como_ferramenta(pastas, ponte):
    from aprendiz.capacidades.ponte import registrar_assistente
    usuario = pastas[1]
    destino = registrar_assistente("9.0.0", "/caminho/python", usuario)
    dados = json.loads(destino.read_text(encoding="utf-8"))
    assert dados["papel"] == "assistente" and dados["executavel"] == "/caminho/python"
    assert "{id}" in dados["abrir_em_ferramenta"]
    assert list(ponte.ferramentas()) == ["teste"]
    assert registrar_assistente("9.0.0", "/caminho/python", usuario) == destino  # idempotente


def test_instalador_registra_e_remove_no_nivel_da_maquina(tmp_path, monkeypatch):
    from aprendiz.capacidades import ponte as modulo
    maquina, usuario = tmp_path / "maquina", tmp_path / "usuario"
    monkeypatch.setattr(modulo, "pastas_ferramentas", lambda: [maquina, usuario])
    from aprendiz.aplicativo.desktop import main
    main(["--registrar-ponte"])
    dados = json.loads((maquina / "aprendiz.json").read_text(encoding="utf-8"))
    assert dados["papel"] == "assistente" and Path(dados["executavel"]).name.startswith("python")
    assert not usuario.exists()                      # o instalador não mexe no perfil de ninguém
    main(["--remover-ponte"])
    assert not maquina.exists()                      # pasta vazia sai junto


def test_registro_sem_permissao_nao_impede_abrir(tmp_path):
    from aprendiz.capacidades.ponte import registrar_assistente
    bloqueio = tmp_path / "arquivo"
    bloqueio.write_text("x")
    assert registrar_assistente("9.0.0", "py", bloqueio / "sub") is None


def test_opcao_ferramenta_valida_o_id():
    import argparse
    from aprendiz.aplicativo.desktop import id_de_ferramenta
    assert id_de_ferramenta("calculadora-rtc") == "calculadora-rtc"
    for ruim in ("Calc", "../x", "a b", ""):
        with pytest.raises(argparse.ArgumentTypeError):
            id_de_ferramenta(ruim)


def test_api_lista_ferramentas(tmp_path, ponte):
    from fastapi.testclient import TestClient
    from aprendiz.api import criar_app
    app = criar_app(tmp_path / "api.db")
    app.state.assistente.ponte = ponte
    lista = TestClient(app).get("/api/ferramentas").json()
    assert lista[0]["acoes"] == ["somar", "comparar", "salvar"]
    assert lista[0]["sugestoes"][0] == {"acao": "somar", "frase": "quanto é 2 mais 3",
                                        "descricao": "Soma dois números."}


def test_comando_de_abertura_roda_da_pasta_do_projeto(tmp_path):
    """Sem a pasta de trabalho, `python -m aprendiz` não acha o pacote (o botão da ferramenta não abria)."""
    import subprocess
    from aprendiz.capacidades.ponte import comando_de_abertura, registrar_assistente
    executavel, argumentos, pasta = comando_de_abertura()
    assert (Path(pasta) / "aprendiz" / "__init__.py").is_file()
    dados = json.loads(registrar_assistente("9.0.0", executavel, tmp_path, argumentos, pasta).read_text())
    assert dados["pasta_trabalho"] == pasta
    # Rodando de outra pasta, como a ferramenta faz: com a pasta de trabalho, o pacote é achado.
    ajuda = [a for a in argumentos if a not in ("--ferramenta", "{id}")] + ["--help"]
    r = subprocess.run([executavel, *ajuda], cwd=pasta, capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and "--ferramenta" in r.stdout


# ------------------------------------------------------------- texto dito na própria frase (2.9)
@pytest.mark.parametrize("mensagem, esperado", [
    ("qual a diferença de imposto do café entre hoje e 01/03/2027", "café"),
    ("Aprendiz, qual a diferença de imposto sobre o item café torrado de hoje e 01/03/2027", "café torrado"),
    ("qual a diferença de imposto entre hoje e 01/03/2027 pra mim por favor", None),
])
def test_texto_sai_da_frase(ponte, mensagem, esperado):
    pedido = ponte.interpretar(mensagem, "teste")
    assert pedido.acao == "comparar" and pedido.parametros.get("item") == esperado


def test_depois_de_dois_pontos_o_texto_vai_como_foi_escrito():
    acao = {"exemplos": ["usa esta consulta sql", "troca a consulta do relatório"]}
    sql = "select nome, sum(valor) as total from vendas where uf = 'SP' and valor > 0 group by nome"
    assert Ponte.texto_que_sobra(f"usa esta consulta SQL: {sql}", acao) == sql
    assert Ponte.texto_que_sobra("troca a consulta do relatório para a de vendas", acao) == "vendas"


def test_produto_na_frase_executa_sem_perguntar(no_modo_ferramenta, aberta):
    texto, _ = no_modo_ferramenta("qual a diferença de imposto do café entre hoje e 01/03/2027")
    assert texto == "comparar feito."
    assert aberta[0]["parametros"] == {"item": "café", "data_1": "2026-12-03", "data_2": "2027-03-01"}


def test_produto_ambiguo_na_frase_vira_escolha(no_modo_ferramenta, aberta):
    texto, _ = no_modo_ferramenta("qual a diferença de imposto do chocolate entre hoje e 01/03/2027")
    assert "Qual chocolate?" in texto
    texto, _ = no_modo_ferramenta("bombom")
    assert texto == "comparar feito." and aberta[-1]["parametros"]["item"] == "bombom"


def test_dois_parametros_de_texto_nao_adivinha(tmp_path):
    acao = {"nome": "x", "exemplos": ["copia o arquivo para a pasta"],
            "parametros": {"origem": {"tipo": "texto", "obrigatorio": True},
                           "destino": {"tipo": "texto", "obrigatorio": True}}}
    manifesto = {**MANIFESTO, "acoes": [acao]}
    (tmp_path / "teste.json").write_text(json.dumps(manifesto))
    pedido = Ponte(pastas=[tmp_path], execucao=tmp_path).interpretar("copia o arquivo nota.txt para a pasta", "teste")
    assert pedido.parametros == {} and pedido.falta == ["origem", "destino"]


def test_codigo_com_pontos_vai_inteiro_como_texto():
    acao = {"exemplos": ["inclui o item na nota", "adiciona na nota"]}
    assert Ponte.texto_que_sobra("inclui o 0901.21.00 na nota", acao) == "0901.21.00"
    assert Ponte.texto_que_sobra("inclui o café torrado na nota", acao) == "café torrado"
    assert extrair_numeros("inclui o 0901.21.00 com valor 12,50") == [12.5]


# ------------------------------------------------------------ addon da ferramenta (2.13)
def _com_addon_recomendado(pastas, addon_id="ajuda-teste"):
    sistema, usuario, execucao = pastas
    (usuario / "teste.json").write_text(json.dumps({**MANIFESTO, "addon_recomendado": addon_id}), encoding="utf-8")
    return Ponte(pastas=[sistema, usuario], execucao=execucao, hoje=lambda: HOJE)


def _addon(id_, conteudo):
    from aprendiz.addons.pacote import criar_pacote
    return criar_pacote({"id": id_, "nome": id_, "autor": "Teste", "versao": "1.0.0"},
                        [{"pergunta": "o que é o cst", "conteudo": conteudo, "tipo": "pergunta"}], {})


def test_sem_o_addon_da_ferramenta_o_nao_sei_diz_qual_instalar(assistente, pastas):
    assistente.ponte = _com_addon_recomendado(pastas)
    texto = assistente.responder("qual a cor do cavalo branco de napoleão", ferramenta="teste")["mensagem"]["texto"]
    assert "ajuda-teste" in texto and "Instalar o addon" in texto
    fora = assistente.responder("qual a cor do cavalo branco de napoleão")["mensagem"]["texto"]
    assert "ajuda-teste" not in fora
    assert assistente.addon_da_ferramenta("teste") == {"id": "ajuda-teste", "instalado": False, "ativo": False,
                                                       "nome": "ajuda-teste"}


def test_no_modo_ferramenta_o_addon_dela_tem_prioridade(assistente, pastas):
    assistente.ponte = _com_addon_recomendado(pastas)
    assistente.instalar_addon(_addon("outro-addon", "Resposta do outro addon."))
    assistente.instalar_addon(_addon("ajuda-teste", "Resposta do addon da ferramenta."))
    dentro = assistente.responder("o que é o cst?", ferramenta="teste")["mensagem"]["texto"]
    assert "addon da ferramenta" in dentro
    assistente.banco.definir_addon_ativo("ajuda-teste", False)
    assert "outro addon" in assistente.responder("o que é o cst?", ferramenta="teste")["mensagem"]["texto"]


# ------------------------------------------------------------ outra pergunta no lugar da resposta
@pytest.mark.parametrize("frase", ["qual a diferença entre cst e ncm?", "o que é cst", "salva o arquivo agora"])
def test_mudar_de_assunto_solta_a_pergunta_com_opcoes(no_modo_ferramenta, aberta, frase):
    """"Qual chocolate?" não prende a conversa: outra pergunta ou outro comando não viram o nome do produto."""
    no_modo_ferramenta("qual a diferença de imposto do chocolate entre hoje e 01/03/2027")
    texto, _ = no_modo_ferramenta(frase)
    assert "Qual chocolate?" not in texto and len(aberta) == 1


@pytest.mark.parametrize("frase, item", [("o bombom", "bombom"), ("Bombom", "bombom"), ("em barra", "em barra"),
                                         ("arroz integral", "arroz integral")])
def test_resposta_as_opcoes_continua_valendo(no_modo_ferramenta, aberta, frase, item):
    no_modo_ferramenta("qual a diferença de imposto do chocolate entre hoje e 01/03/2027")
    no_modo_ferramenta(frase)
    assert len(aberta) == 2 and aberta[-1]["parametros"]["item"] == item


# ------------------------------------------------------------ repetir e corrigir (2.14)
def test_de_novo_e_trocar_a_data(no_modo_ferramenta, aberta):
    no_modo_ferramenta("qual a diferença de imposto do café entre hoje e 01/03/2027")
    texto, tipo = no_modo_ferramenta("agora para 01/01/2028")
    assert tipo == "ferramenta" and "Refiz" in texto and texto.endswith("comparar feito.")
    assert aberta[-1]["parametros"] == {"item": "café", "data_1": "2026-12-03", "data_2": "2028-01-01"}
    no_modo_ferramenta("de novo")
    assert aberta[-1]["parametros"] == aberta[-2]["parametros"] and len(aberta) == 3


def test_trocar_o_produto_e_o_numero(no_modo_ferramenta, aberta):
    no_modo_ferramenta("qual a diferença de imposto do café entre hoje e 01/03/2027")
    no_modo_ferramenta("e com o arroz?")
    assert aberta[-1]["parametros"]["item"] == "arroz"
    no_modo_ferramenta("quanto é 7 mais 8")
    texto, _ = no_modo_ferramenta("agora com 10 e 20")
    assert texto.endswith("Deu 30.")


def test_pergunta_depois_de_um_comando_nao_repete(no_modo_ferramenta, aberta):
    no_modo_ferramenta("qual a diferença de imposto do café entre hoje e 01/03/2027")
    _, tipo = no_modo_ferramenta("e o que é cst?")
    assert tipo != "ferramenta" and len(aberta) == 1


def test_repetir_uma_acao_que_grava_pede_confirmacao_de_novo(no_modo_ferramenta, aberta):
    no_modo_ferramenta("salva o arquivo agora")
    no_modo_ferramenta("sim")
    texto, _ = no_modo_ferramenta("de novo")
    assert "Confirma?" in texto and len(aberta) == 1


def test_datas_com_o_nome_do_mes():
    datas, _ = extrair_datas("entre hoje e 1º de março de 2027, ou 2 de janeiro", HOJE)
    assert datas == ["2026-12-03", "2027-03-01", "2026-01-02"]


# ------------------------------------------------------------ vários comandos numa frase (2.15)
def test_dois_comandos_numa_frase(no_modo_ferramenta, aberta):
    texto, tipo = no_modo_ferramenta("quanto é 2 mais 3 e depois soma 10 com 4")
    assert tipo == "ferramenta" and "**1.** Deu 5." in texto and "**2.** Deu 14." in texto
    assert [p["parametros"] for p in aberta] == [{"a": 2, "b": 3}, {"a": 10, "b": 4}]


def test_o_segundo_comando_espera_a_confirmacao(no_modo_ferramenta, aberta):
    texto, _ = no_modo_ferramenta("quanto é 2 mais 3 e salva o arquivo agora")
    assert "Deu 5." in texto and "Confirma?" in texto and len(aberta) == 1
    texto, _ = no_modo_ferramenta("sim")
    assert texto.endswith("salvar feito.") and aberta[-1]["acao"] == "salvar"


def test_a_escolha_no_meio_segura_o_resto_da_frase(no_modo_ferramenta, aberta):
    texto, _ = no_modo_ferramenta("qual a diferença de imposto do chocolate entre hoje e 01/03/2027 e depois soma 1 com 1")
    assert "Qual chocolate?" in texto and len(aberta) == 1
    texto, _ = no_modo_ferramenta("bombom")
    assert "comparar feito." in texto and "Deu 2." in texto
    assert [p["acao"] for p in aberta] == ["comparar", "comparar", "somar"]


def test_cancelar_no_meio_avisa_o_que_ficou_de_fora(no_modo_ferramenta, aberta):
    no_modo_ferramenta("salva o arquivo agora e depois soma 1 com 1")
    texto, _ = no_modo_ferramenta("não")
    assert "não fiz nada" in texto and "outro pedido" in texto and aberta == []


def test_frase_com_e_que_nao_sao_dois_comandos(ponte):
    assert ponte.dividir("qual a diferença de imposto do café entre hoje e 01/03/2027", "teste") is None
    assert ponte.dividir("quanto é 2 mais 3", "teste") is None


def test_nao_divide_o_texto_depois_dos_dois_pontos(ponte):
    assert ponte.dividir("soma: 1, soma 2 com 3", "teste") is None


# ------------------------------------------------------------ frases do dono (2.16)
def test_ensinar_uma_frase_para_um_comando(no_modo_ferramenta, aberta):
    texto, _ = no_modo_ferramenta("quando eu disser grava tudo, é salva o arquivo agora")
    assert "**Salvar**" in texto
    texto, _ = no_modo_ferramenta("grava tudo")
    assert "Confirma?" in texto
    texto, _ = no_modo_ferramenta("quais frases você aprendeu aqui?")
    assert "grava tudo" in texto
    no_modo_ferramenta("esquece a frase grava tudo")
    _, tipo = no_modo_ferramenta("grava tudo")
    assert tipo != "ferramenta"


def test_oferece_aprender_a_frase_que_nao_entendeu(no_modo_ferramenta, aberta):
    _, tipo = no_modo_ferramenta("junta sete com oito")
    assert tipo == "desconhecido"
    texto, _ = no_modo_ferramenta("quanto é 7 mais 8")
    assert "Deu 15." in texto and "junta sete com oito" in texto and "aprenda" in texto
    texto, _ = no_modo_ferramenta("aprenda")
    assert "**somar**" in texto
    texto, tipo = no_modo_ferramenta("junta 2 com 3")
    assert tipo == "ferramenta" and texto == "Deu 5."


def test_nao_oferece_aprender_uma_pergunta(no_modo_ferramenta, aberta):
    no_modo_ferramenta("qual a cor do cavalo branco?")
    texto, _ = no_modo_ferramenta("quanto é 7 mais 8")
    assert texto == "Deu 15."


def test_ensinar_com_um_comando_que_nao_existe(no_modo_ferramenta, aberta):
    texto, _ = no_modo_ferramenta("quando eu disser bora, é dança a valsa")
    assert "Não reconheci" in texto
