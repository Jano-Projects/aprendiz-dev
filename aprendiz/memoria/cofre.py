"""
Cofre (2.20): guarda cifrado o que o dono marcar como sensível.

Senhas, PINs e códigos que o dono ensina ficavam em texto puro no SQLite:
qualquer um com o arquivo `aprendiz.db` lia tudo. O cofre cifra o CONTEÚDO
desses conhecimentos com uma senha que só o dono sabe.

Como funciona
-------------
- **Chave**: a senha do cofre passa pelo **scrypt** (função de derivação de
  chave "cara" de propósito: cada tentativa gasta tempo e memória, o que torna
  lento adivinhar a senha por força bruta) junto com um **sal** aleatório
  guardado no banco. Sai uma chave de 256 bits, que só existe na memória
  enquanto o cofre está aberto. A senha em si nunca é gravada.
- **Cifra**: **AES-GCM** (biblioteca `cryptography`). Além de esconder o texto,
  o GCM detecta qualquer alteração: um conteúdo mexido no arquivo não abre.
  Cada conteúdo tem o seu *nonce* (número usado uma vez) aleatório.
- **Conferência da senha**: o banco guarda uma frase conhecida cifrada
  (`cofre.teste`). Se ela abre, a senha está certa.
- **Formato**: `cofre:v1:<base64 de nonce + texto cifrado>`. O prefixo é o
  que marca um conhecimento como sensível; não há coluna nova no banco.
- **Fecha sozinho** depois de `MINUTOS_ABERTO` sem uso, e ao fechar o app.

O que o cofre NÃO protege: o que já está na tela, e quem usa o computador com
o cofre aberto. Esquecer a senha do cofre significa perder os itens
protegidos: não há como recuperar (é justamente isso que os protege).
"""

from __future__ import annotations

import base64
import os
import threading
import time

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

PREFIXO = "cofre:v1:"
MINUTOS_ABERTO = 5
SENHA_MINIMA = 6
# Custo do scrypt: 2^14 usa ~16 MB e leva uma fração de segundo, aceitável
# nas máquinas modestas que o Aprendiz quer atender.
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2 ** 14, 8, 1
_DADOS_ASSOCIADOS = b"aprendiz-cofre-v1"   # amarra a cifra a este uso
_TESTE = b"aprendiz: senha do cofre conferida"


class ErroCofre(Exception):
    """Senha errada, cofre fechado ou inexistente (a mensagem é para a pessoa)."""


def protegido(conteudo: str | None) -> bool:
    """O conteúdo está cifrado pelo cofre?"""
    return bool(conteudo) and conteudo.startswith(PREFIXO)


def _derivar(senha: str, sal: bytes) -> bytes:
    return Scrypt(salt=sal, length=32, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P).derive(senha.encode("utf-8"))


class Cofre:
    """O cofre do banco. Um por Banco; a chave vive só na memória."""

    def __init__(self, banco, relogio=time.monotonic) -> None:
        self.banco = banco
        self._relogio = relogio          # os testes trocam para simular o tempo
        self._chave: bytes | None = None
        self._ultimo_uso = 0.0
        self._trava = threading.Lock()

    # ----------------------------------------------------------- estado
    @property
    def existe(self) -> bool:
        return self.banco.obter_meta("cofre.sal") is not None

    @property
    def aberto(self) -> bool:
        with self._trava:
            if self._chave and self._relogio() - self._ultimo_uso > MINUTOS_ABERTO * 60:
                self._chave = None       # fechou sozinho por falta de uso
            return self._chave is not None

    def estado(self) -> dict:
        return {"existe": self.existe, "aberto": self.aberto, "minutos": MINUTOS_ABERTO}

    # ----------------------------------------------------------- criar, abrir, fechar
    def criar(self, senha: str) -> None:
        if self.existe:
            raise ErroCofre("O cofre já existe.")
        if len(senha) < SENHA_MINIMA:
            raise ErroCofre(f"A senha do cofre precisa de pelo menos {SENHA_MINIMA} caracteres.")
        sal = os.urandom(16)
        chave = _derivar(senha, sal)
        self.banco.definir_meta("cofre.sal", base64.b64encode(sal).decode())
        self.banco.definir_meta("cofre.teste", self._cifrar_com(chave, _TESTE))
        self._guardar_chave(chave)

    def abrir(self, senha: str) -> None:
        sal = self.banco.obter_meta("cofre.sal")
        if sal is None:
            raise ErroCofre("Ainda não há cofre: crie um primeiro.")
        chave = _derivar(senha, base64.b64decode(sal))
        try:
            ok = self._decifrar_com(chave, self.banco.obter_meta("cofre.teste") or "") == _TESTE
        except (InvalidTag, ValueError):
            ok = False
        if not ok:
            raise ErroCofre("Senha do cofre incorreta.")
        self._guardar_chave(chave)

    def fechar(self) -> None:
        with self._trava:
            self._chave = None

    def _guardar_chave(self, chave: bytes) -> None:
        with self._trava:
            self._chave, self._ultimo_uso = chave, self._relogio()

    def _chave_em_uso(self) -> bytes:
        if not self.aberto:
            raise ErroCofre("O cofre está fechado.")
        with self._trava:
            self._ultimo_uso = self._relogio()   # cada uso adia o fechamento
            return self._chave                   # type: ignore[return-value]

    # ----------------------------------------------------------- cifrar, decifrar
    def cifrar(self, texto: str) -> str:
        return self._cifrar_com(self._chave_em_uso(), texto.encode("utf-8"))

    def decifrar(self, conteudo: str) -> str:
        try:
            return self._decifrar_com(self._chave_em_uso(), conteudo).decode("utf-8")
        except (InvalidTag, ValueError) as erro:
            raise ErroCofre("Este item do cofre está corrompido.") from erro

    @staticmethod
    def _cifrar_com(chave: bytes, dados: bytes) -> str:
        nonce = os.urandom(12)
        cifrado = AESGCM(chave).encrypt(nonce, dados, _DADOS_ASSOCIADOS)
        return PREFIXO + base64.urlsafe_b64encode(nonce + cifrado).decode()

    @staticmethod
    def _decifrar_com(chave: bytes, conteudo: str) -> bytes:
        if not protegido(conteudo):
            raise ValueError("não é conteúdo do cofre")
        bruto = base64.urlsafe_b64decode(conteudo[len(PREFIXO):])
        return AESGCM(chave).decrypt(bruto[:12], bruto[12:], _DADOS_ASSOCIADOS)

    # ----------------------------------------------------------- recomeçar
    def redefinir(self) -> int:
        """
        Senha esquecida: apaga o cofre e TODOS os itens protegidos (sem a
        senha eles não podem ser lidos por ninguém). Devolve quantos apagou.
        """
        apagados = 0
        for c in self.banco.todos_conhecimentos():
            if protegido(c["conteudo"]) and self.banco.remover_conhecimento(c["id"]):
                apagados += 1
        self.banco.remover_meta("cofre.sal")
        self.banco.remover_meta("cofre.teste")
        self.fechar()
        return apagados
