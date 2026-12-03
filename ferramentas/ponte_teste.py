#!/usr/bin/env python3
"""Ferramenta de teste da Ponte Jano (ponte 1). Só biblioteca padrão.

  python3 ferramenta_teste.py               # abre a ferramenta (Ctrl+C fecha)
  python3 ferramenta_teste.py --chamar 2 3  # faz o papel do Aprendiz: descobre e chama "somar"
  python3 ferramenta_teste.py --remover     # simula a desinstalação
"""
import hmac
import json
import os
import secrets
import signal
import sys
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ID = "ferramenta-teste"
VERSAO = "0.1.0"

MANIFESTO = {
    "ponte": 1,
    "papel": "ferramenta",
    "id": ID,
    "nome": "Ferramenta de teste",
    "versao": VERSAO,
    "descricao": "Soma dois números para validar a Ponte Jano.",
    "acoes": [{
        "nome": "somar",
        "descricao": "Soma dois números.",
        "parametros": {
            "a": {"tipo": "decimal", "obrigatorio": True, "descricao": "Primeiro número"},
            "b": {"tipo": "decimal", "obrigatorio": True, "descricao": "Segundo número"},
        },
        "exemplos": ["quanto é 2 mais 3", "soma 10 com 4"],
        "confirmar": False,
    }],
}


# ---------- caminhos (seção 2 e 4 da especificação) ----------
def pastas_ferramentas():
    """Retorna (sistema, usuario)."""
    if os.name == "nt":
        return (Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "Jano" / "ferramentas",
                Path(os.environ["LOCALAPPDATA"]) / "Jano" / "ferramentas")
    dados = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
    return Path("/usr/share/jano/ferramentas"), Path(dados) / "jano" / "ferramentas"


def pasta_execucao():
    if os.name == "nt":
        return Path(os.environ["LOCALAPPDATA"]) / "Jano" / "ponte"
    estado = os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state"
    return Path(estado) / "jano" / "ponte"


def gravar_json(caminho, dados, privado=False):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    if privado:
        try:
            os.chmod(caminho.parent, 0o700)
        except OSError:
            pass
        caminho.unlink(missing_ok=True)
        fd = os.open(caminho, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        arquivo = os.fdopen(fd, "w", encoding="utf-8")
    else:
        arquivo = open(caminho, "w", encoding="utf-8")
    with arquivo:
        json.dump(dados, arquivo, ensure_ascii=False, indent=2)


# ---------- lado da ferramenta ----------
class Ponte(BaseHTTPRequestHandler):
    token = ""

    def log_message(self, *args):
        pass

    def _responder(self, status, corpo):
        dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def _erro(self, status, codigo, mensagem, id_pedido=None, campo=None):
        erro = {"codigo": codigo, "mensagem": mensagem}
        if campo:
            erro["campo"] = campo
        self._responder(status, {"ok": False, "id_pedido": id_pedido, "erro": erro})

    def do_GET(self):
        if self.path == "/ponte/saude":
            self._responder(200, {"ok": True, "id": ID, "versao": VERSAO, "ponte": 1})
        else:
            self._erro(404, "rota_desconhecida", "Rota não existe.")

    def do_POST(self):
        if self.path != "/ponte/acao":
            return self._erro(404, "rota_desconhecida", "Rota não existe.")
        recebido = self.headers.get("Authorization", "").encode("utf-8")
        if not hmac.compare_digest(recebido, f"Bearer {self.token}".encode("utf-8")):
            return self._erro(401, "nao_autorizado", "Token ausente ou inválido.")
        try:
            tamanho = int(self.headers.get("Content-Length", 0))
            pedido = json.loads(self.rfile.read(tamanho) or b"{}")
            if not isinstance(pedido, dict):
                raise ValueError
        except ValueError:
            return self._erro(400, "pedido_invalido", "JSON inválido.")

        id_pedido = pedido.get("id_pedido")
        if pedido.get("acao") != "somar":
            return self._erro(400, "acao_desconhecida", "Ação não declarada.", id_pedido)
        parametros = pedido.get("parametros") or {}
        for campo in ("a", "b"):
            valor = parametros.get(campo)
            if valor is None:
                return self._erro(400, "parametro_ausente", f"Falta o parâmetro '{campo}'.", id_pedido, campo)
            if isinstance(valor, bool) or not isinstance(valor, (int, float)):
                return self._erro(400, "parametro_invalido", f"'{campo}' precisa ser número.", id_pedido, campo)

        soma = parametros["a"] + parametros["b"]
        print(f"[tela da ferramenta] {parametros['a']} + {parametros['b']} = {soma}")
        self._responder(200, {"ok": True, "id_pedido": id_pedido, "resultado": {"soma": soma},
                              "mensagem": f"{parametros['a']} + {parametros['b']} = {soma}"})


def abrir():
    _, usuario = pastas_ferramentas()
    gravar_json(usuario / f"{ID}.json", MANIFESTO)  # instalação (nível do usuário)

    Ponte.token = secrets.token_urlsafe(32)
    servidor = HTTPServer(("127.0.0.1", 0), Ponte)
    execucao = pasta_execucao() / f"{ID}.json"
    gravar_json(execucao, {
        "ponte": 1, "id": ID, "porta": servidor.server_address[1], "token": Ponte.token,
        "pid": os.getpid(), "iniciado_em": datetime.now().isoformat(timespec="seconds"),
    }, privado=True)

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    print(f"Ferramenta aberta na porta {servidor.server_address[1]}. Ctrl+C para fechar.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()
        execucao.unlink(missing_ok=True)
        print("Ferramenta fechada; arquivo de execução removido.")


def remover():
    _, usuario = pastas_ferramentas()
    (usuario / f"{ID}.json").unlink(missing_ok=True)
    try:
        usuario.rmdir()  # só sai se ficou vazia
    except OSError:
        pass
    print("Manifesto removido.")


# ---------- lado do assistente (o que o Aprendiz vai fazer) ----------
def descobrir():
    encontrados = {}
    for pasta in pastas_ferramentas():  # sistema primeiro, usuário sobrescreve
        if not pasta.is_dir():
            continue
        for arquivo in sorted(pasta.glob("*.json")):
            try:
                dados = json.loads(arquivo.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if dados.get("ponte") == 1 and dados.get("papel") == "ferramenta":
                encontrados[dados["id"]] = dados
    return encontrados


def chamar(a, b):
    ferramentas = descobrir()
    print("Ferramentas instaladas:", ", ".join(ferramentas) or "nenhuma")
    if ID not in ferramentas:
        return print("A ferramenta de teste não está instalada.")
    try:
        execucao = json.loads((pasta_execucao() / f"{ID}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return print("A ferramenta está instalada, mas fechada.")

    base = f"http://127.0.0.1:{execucao['porta']}"
    corpo = json.dumps({"id_pedido": secrets.token_hex(4), "acao": "somar",
                        "parametros": {"a": a, "b": b}}).encode("utf-8")
    pedido = urllib.request.Request(f"{base}/ponte/acao", data=corpo, method="POST", headers={
        "Authorization": f"Bearer {execucao['token']}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(f"{base}/ponte/saude", timeout=2):
            pass
        with urllib.request.urlopen(pedido, timeout=5) as resposta:
            print("Resposta:", json.loads(resposta.read()))
    except urllib.error.HTTPError as erro:
        print("Erro da ferramenta:", json.loads(erro.read()))
    except OSError:
        print("Arquivo de execução antigo: a ferramenta não respondeu (tratar como fechada).")


if __name__ == "__main__":
    if "--chamar" in sys.argv:
        i = sys.argv.index("--chamar")
        chamar(float(sys.argv[i + 1]), float(sys.argv[i + 2]))
    elif "--remover" in sys.argv:
        remover()
    else:
        abrir()
