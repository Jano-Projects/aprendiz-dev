"""
Escrita rápida (2.31): "oq tenho amanha", "minha moto ta na oficina", "qd e o niver".

A busca já entende as abreviações (memoria/sementes.py), mas quem lê a FRASE inteira
(contar, conferir, corrigir, datas) precisa dela por extenso. Troca só palavras desta
lista: o resto, como nomes e valores, fica como a pessoa escreveu.
"""

from __future__ import annotations

import re

_PALAVRAS = {
    "oq": "o que", "oque": "o que", "q": "que", "vc": "você", "voce": "você", "vcs": "vocês",
    "qd": "quando", "qnd": "quando", "qdo": "quando", "vense": "vence", "ond": "onde", "aond": "onde", "aonde": "onde",
    "qto": "quanto", "qnto": "quanto", "qnt": "quanto", "qtos": "quantos", "qntos": "quantos", "qnts": "quantos",
    "eh": "é", "ta": "está", "tá": "está", "tao": "estão", "tão": "estão", "to": "estou", "tô": "estou",
    "n": "não", "ñ": "não", "nao": "não", "td": "tudo", "tds": "todos", "hj": "hoje", "amanha": "amanhã",
    "vdd": "verdade", "agr": "agora", "niver": "aniversário", "aniversario": "aniversário", "cade": "cadê",
    "pro": "para o", "pros": "para os", "d": "de", "tb": "também", "tbm": "também", "mto": "muito", "msm": "mesmo",
    "mae": "mãe", "irmao": "irmão", "irma": "irmã", "ja": "já",
}
_TOKEN = re.compile(r"(?<![\w-])[^\W\d_]+(?![\w-])")   # palavra inteira: "q1" e "to-do" ficam
_FRASES = [
    # O "e" sem acento que é verbo: "quando e o niver", "na verdade e dia 12".
    (re.compile(r"\b(quando|quanto|qual|quem|onde|verdade|agora|(?:que|q) (?:dia|horas?))\s+e\s+(?=\S)", re.I), r"\1 é "),
    (re.compile(r"\b(como)\s+(chamam?)\b", re.I), r"\1 se \2"),
    (re.compile(r"^((?:o |a |os |as )?(?:meu|minha|nosso|nossa)s?\s+(?:\S+\s+){1,3}?)(chamam?)\s+(?=\S)", re.I), r"\1se \2 "),
    (re.compile(r"\bqual\s+(?=nome\b)", re.I), "qual o "),
    (re.compile(r"\b(?:sou|estou)\s+al[ée]rgic[oa]\s+a\b", re.I), "tenho alergia a"),
    # Preço: "a academia está 120 reais", "quanto está a academia", "quanto é a internet".
    (re.compile(r"\b(?:está|estão)\s+(?=(?:r\$\s*)?\d[\d.,]*\s*(?:reais|real)\b|r\$)", re.I), "custa "),
    (re.compile(r"\b(quanto)\s+(?:está|é)\s+(?=(?:o|a|os|as|meu|minha)\s)", re.I), r"\1 custa "),
    (re.compile(r"\bas\s+(?=\d{1,2}(?:h|:\d\d))", re.I), "às "),
]


def por_extenso(texto: str) -> str:
    """A frase sem abreviações: "qd vence a luz" → "quando vence a luz". Sem nenhuma, volta igual."""
    def trocar(m: re.Match) -> str:
        inteira = _PALAVRAS.get(m[0].lower())
        if inteira is None:
            return m[0]
        return inteira[0].upper() + inteira[1:] if m[0][0].isupper() else inteira

    novo = _TOKEN.sub(trocar, texto)
    for padrao, troca in _FRASES:
        novo = padrao.sub(troca, novo)
    return novo
