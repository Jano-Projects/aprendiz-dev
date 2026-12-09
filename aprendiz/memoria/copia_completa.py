"""
Cópia completa (2.21): levar o Aprendiz inteiro para outro aparelho.

A exportação de addon (2.x) leva só conhecimentos escolhidos. Aqui vai TUDO,
num arquivo `.aprendiz-backup`: o que o dono ensinou, conversas, addons
instalados, configurações, o ajuste pessoal da busca Calibrada e o cofre (que
continua cifrado: abre do outro lado com a mesma senha do cofre).

Formato
-------
Um .zip com dois arquivos:

- `manifesto.json`: formato, versão do app e do esquema do banco, data e as
  contagens que a tela mostra antes de restaurar;
- `aprendiz.db`: o banco inteiro, copiado pela API de backup do SQLite
  (página por página, consistente mesmo com o app em uso).

Com senha, o .zip inteiro vai cifrado (AES-GCM, chave pelo scrypt, como o
cofre): `CABECALHO_CIFRADO` + sal (16) + nonce (12) + zip cifrado. Sem a senha,
nada no arquivo é legível; sem senha, o arquivo é um .zip comum, e quem o
tiver lê tudo o que não está no cofre.

Restaurar SUBSTITUI tudo o que há no aparelho. Antes, uma cópia do banco atual
vai para `<pasta de dados>/backups/`, como no *Resetar memória*.
"""

from __future__ import annotations

import io
import json
import os
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from aprendiz.memoria.banco import ESQUEMA
from aprendiz.memoria.cofre import PREFIXO, _derivar

FORMATO = "aprendiz-backup"
VERSAO_FORMATO = 1
EXTENSAO = ".aprendiz-backup"
CABECALHO_CIFRADO = b"APRENDIZ-BACKUP-CIFRADO-1\n"
_DADOS_ASSOCIADOS = b"aprendiz-backup-v1"
MAX_BYTES = 512 * 1024 * 1024   # um banco do Aprendiz não chega perto disso


class ErroCopia(Exception):
    """Arquivo inválido, senha errada, versão nova demais (mensagem para a pessoa)."""


# ---------------------------------------------------------------- contagens
def contar(con: sqlite3.Connection) -> dict[str, int]:
    """O que há num banco, para mostrar antes de restaurar."""
    def um(sql: str) -> int:
        try:
            return con.execute(sql).fetchone()[0]
        except sqlite3.Error:
            return 0   # tabela que não existia na versão que gerou a cópia
    return {
        "conhecimentos": um("SELECT COUNT(*) FROM conhecimentos WHERE addon_id IS NULL"),
        "no_cofre": um(f"SELECT COUNT(*) FROM conhecimentos WHERE addon_id IS NULL "
                       f"AND conteudo LIKE '{PREFIXO}%'"),
        "conversas": um("SELECT COUNT(*) FROM conversas"),
        "mensagens": um("SELECT COUNT(*) FROM mensagens"),
        "addons": um("SELECT COUNT(*) FROM addons"),
        "configuracoes": um("SELECT COUNT(*) FROM configuracoes WHERE addon_id = ''"),
    }


def _versao_esquema(con: sqlite3.Connection) -> int:
    linha = con.execute("SELECT valor FROM meta WHERE chave = 'versao_esquema'").fetchone()
    return int(linha[0]) if linha else 0


# ---------------------------------------------------------------- exportar
def exportar(banco, versao_app: str, senha: str | None = None) -> bytes:
    """Os bytes do arquivo .aprendiz-backup do banco inteiro."""
    with tempfile.TemporaryDirectory() as pasta:
        caminho = banco.fazer_backup(Path(pasta) / "aprendiz.db")
        con = sqlite3.connect(caminho)
        try:
            manifesto = {
                "formato": FORMATO, "versao_formato": VERSAO_FORMATO,
                "versao_app": versao_app, "versao_esquema": _versao_esquema(con),
                "criado_em": datetime.now().isoformat(timespec="seconds"),
                "contagens": contar(con),
            }
        finally:
            con.close()
        saida = io.BytesIO()
        with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifesto.json", json.dumps(manifesto, ensure_ascii=False, indent=2))
            z.write(caminho, "aprendiz.db")
    dados = saida.getvalue()
    if senha:
        sal, nonce = os.urandom(16), os.urandom(12)
        cifrado = AESGCM(_derivar(senha, sal)).encrypt(nonce, dados, _DADOS_ASSOCIADOS)
        dados = CABECALHO_CIFRADO + sal + nonce + cifrado
    return dados


def nome_sugerido() -> str:
    return f"aprendiz-{datetime.now():%Y-%m-%d}{EXTENSAO}"


# ---------------------------------------------------------------- ler (sem aplicar)
def cifrado(dados: bytes) -> bool:
    return dados.startswith(CABECALHO_CIFRADO)


def _abrir(dados: bytes, senha: str | None) -> zipfile.ZipFile:
    if len(dados) > MAX_BYTES:
        raise ErroCopia("Arquivo grande demais para uma cópia do Aprendiz.")
    if cifrado(dados):
        if not senha:
            raise ErroCopia("Esta cópia está protegida: informe a senha dela.")
        corpo = dados[len(CABECALHO_CIFRADO):]
        try:
            dados = AESGCM(_derivar(senha, corpo[:16])).decrypt(corpo[16:28], corpo[28:], _DADOS_ASSOCIADOS)
        except (InvalidTag, ValueError):
            raise ErroCopia("Senha da cópia incorreta (ou arquivo corrompido).") from None
    try:
        z = zipfile.ZipFile(io.BytesIO(dados))
        nomes = set(z.namelist())
    except zipfile.BadZipFile:
        raise ErroCopia("Este arquivo não é uma cópia do Aprendiz.") from None
    if not {"manifesto.json", "aprendiz.db"} <= nomes:
        raise ErroCopia("Este arquivo não é uma cópia do Aprendiz.")
    return z


def ler(dados: bytes, senha: str | None, esquema_atual: int) -> tuple[dict, Path, tempfile.TemporaryDirectory]:
    """
    Abre e confere a cópia SEM aplicar: devolve (manifesto, caminho do banco
    extraído, pasta temporária que o guarda). Quem chama limpa a pasta.
    """
    z = _abrir(dados, senha)
    try:
        manifesto = json.loads(z.read("manifesto.json"))
    except ValueError:
        raise ErroCopia("O manifesto da cópia está corrompido.") from None
    if manifesto.get("formato") != FORMATO:
        raise ErroCopia("Este arquivo não é uma cópia do Aprendiz.")
    if int(manifesto.get("versao_formato", 0)) > VERSAO_FORMATO:
        raise ErroCopia("Esta cópia foi feita por uma versão mais nova do Aprendiz: atualize este aparelho antes.")
    pasta = tempfile.TemporaryDirectory()
    caminho = Path(pasta.name) / "aprendiz.db"
    caminho.write_bytes(z.read("aprendiz.db"))
    try:
        con = sqlite3.connect(caminho)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ErroCopia("O banco dentro da cópia está corrompido.")
            esquema = _versao_esquema(con)
            manifesto["contagens"] = contar(con)   # vale o que está no banco, não o que o manifesto diz
        finally:
            con.close()
    except sqlite3.DatabaseError:
        pasta.cleanup()
        raise ErroCopia("O banco dentro da cópia está corrompido.") from None
    except ErroCopia:
        pasta.cleanup()
        raise
    if esquema > esquema_atual:
        pasta.cleanup()
        raise ErroCopia(f"Esta cópia foi feita pelo Aprendiz {manifesto.get('versao_app', '?')}, mais novo que "
                        "este: atualize este aparelho antes de restaurar.")
    manifesto["cifrado"] = cifrado(dados)
    return manifesto, caminho, pasta


# ---------------------------------------------------------------- restaurar
def restaurar(banco, caminho_copia: Path) -> Path:
    """
    Troca TODO o conteúdo do banco em uso pelo da cópia. Antes, guarda o
    atual em backups/. Devolve o caminho dessa cópia de segurança.

    A troca usa a API de backup do SQLite no sentido inverso (da cópia para
    a conexão aberta): o arquivo continua o mesmo, só o conteúdo muda, então
    o servidor não precisa reiniciar. Bancos de versões anteriores passam pelas
    migrações de sempre.
    """
    carimbo = datetime.now().strftime("%Y%m%d-%H%M%S")
    seguranca = banco.fazer_backup(Path(banco.caminho).parent / "backups" / f"aprendiz-antes-de-restaurar-{carimbo}.db")
    origem = sqlite3.connect(caminho_copia)
    try:
        with banco._trava:
            origem.backup(banco._con)
            banco._con.executescript(ESQUEMA)   # tabelas que a versão antiga não tinha
            banco._con.commit()
            banco._migrar()
    finally:
        origem.close()
    if banco.obter_meta("semeado") is None:
        banco.semear()
    banco.versao_conhecimento += 1
    banco.versao_linguagem += 1
    return seguranca
