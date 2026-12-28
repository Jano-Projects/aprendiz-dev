"""
Relato (2.30): a pessoa CONTA algo dela ("a conta de luz vence dia 10", "moro em
Curitiba"), sem pedir e sem dizer "aprenda que…". O Aprendiz oferece para guardar;
nada é gravado sem um "sim" (core/assistente_relato.py).

Só regras sobre a frase, sem consultar a base. Na dúvida, não é relato: contar um
problema ("o relatório sai em branco") é pedir ajuda, e pergunta é pergunta.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from aprendiz.linguagem.normalizador import normalizar


@dataclass(frozen=True)
class Relato:
    frase: str            # como a pessoa escreveu, sem o ponto final
    sujeito: str          # "a conta de luz"; vazio em "moro em Curitiba"
    valor: str            # o que se conta; vazio em "a senha do wifi mudou"
    pessoal: bool         # tem "meu", "minha", "nosso" ou é na 1ª pessoa
    de_gente: bool = False   # "se chama", "faz 80 anos": só se diz de gente e de bicho
    verbo: str = ""       # "vence", "se chama"; vazio na 1ª pessoa


_DONO = r"(?:(?:o|a|os|as)\s+)?(?:meu|minha|meus|minhas|nosso|nossa|nossos|nossas)\s+"
_VERBO = (r"é|são|fica|ficam|custa|custam|abre|abrem|fecha|fecham|vence|vencem|se\s+chamam?|mora|moram|"
          r"trabalha|trabalham|estuda|estudam|nasceu|nasceram|toma|tomam|passa|passam|atende|atendem|começa|começam|"
          r"termina|terminam|acaba|acabam|gosta|gostam|prefere|preferem|usa|usam|calça|veste|mede|pesa|"
          r"come|comem|bebe|bebem|dorme|dormem|vem|vêm|vai|vão|sai|saem|chega|chegam|dura|duram|vale|valem|gera|geram|"
          r"cobra|cobram|entrega|entregam|precisa\s+ser|pertence|fala|falam|torce|"
          r"faz\s+(?:aniversário|anos|\d+\s+anos)|tem\s+(?:alergia|consulta|reunião|prova|aula|\d+)|"
          r"(?:está|estão|tá|tão)\s+(?=(?:n[oa]s?|em|debaixo|embaixo|dentro|atrás|guardad[oa]s?|com\s+(?:o|a|meu|minha))\s)")
_COISA = re.compile(rf"^(?P<s>(?P<dono>{_DONO})?(?:(?<=\s)|(?:o|a|os|as)\s+)?(?:\S+\s+){{0,6}}?\S+)\s+(?P<v>{_VERBO})(?:\s+|(?<=\s))(?P<r>\S.*)$",
                    re.I | re.S)
_COMECA = re.compile(rf"^(?:{_DONO}|(?:o|a|os|as)\s+)(?!que\b)", re.I)
_EU = re.compile(
    r"^(?:eu\s+)?(?:moro|nasci|trabalho|estudo|prefiro|sou|calço|visto|estacionei|guardei|deixei|"
    r"comprei|vendi|paguei|recebi|marquei|agendei|emprestei|troquei|contratei|"
    r"tenho\s+(?:alergia|consulta|reunião|prova|aula|dentista|médico|viagem|\d+)|"
    r"tenho\s+(?:um|uma|dois|duas|três)\s+(?:filh|irmã|gat|cachorr|net|sobrinh)\S*)\s*\S.*$", re.I | re.S)
_MUDOU = re.compile(r"^(?P<s>.+?)\s+(?:mudou|mudaram|trocou|trocaram)$", re.I | re.S)

# Contar um problema é pedir ajuda, não algo para guardar.
_PROBLEMA = re.compile(
    r"\b(?:nao|nunca|nem|erro|erros|errad\w+|lent\w+|demora\w*|trav\w+|vazi\w+|branco|cort\w+|desalinhad\w+|"
    r"rejeitad\w+|quebr\w+|sumi\w+|repetid\w+|duplicad\w+|sozinh\w+|problema\w*|falh\w+|estranh\w+|"
    r"null?o?|none|bug\w*|demais|ordem|dificil|complicad\w+|cansad\w+|triste\w*)\b")
_PERGUNTA = re.compile(r"\b(?:qual|quais|como|quando|onde|quem|quanto|quantos|quantas|por que|porque|ou|sera|ne|"
                       r"que (?:horas?|dias?|mes|ano|lugar|lado|rua|andar|tamanho|cor|numero|nome|jeito|tipo))\b")
_QUANDO_ANTES = re.compile(r"^(?P<q>hoje|amanhã|amanha|depois de amanhã|depois de amanha|dia \d{1,2}|"
                           r"n[ao] (?:segunda|terça|quarta|quinta|sexta|sábado|domingo)(?:-feira)?)\s*,?\s+(?P<r>.+)$", re.I)
MAX_PALAVRAS = 25


def ler(mensagem: str) -> Relato | None:
    """O que a pessoa contou, ou None se a frase é outra coisa."""
    frase = " ".join(mensagem.split()).rstrip(" .!")
    m = _QUANDO_ANTES.match(frase)       # "amanhã eu tenho prova" → "eu tenho prova amanhã" (2.31)
    if m and _EU.match(f"{m['r']} {m['q']}"):
        frase = f"{m['r']} {m['q'].lower()}"
    normal = normalizar(frase)
    if "?" in mensagem or normal.endswith(" que") or ":" in frase and not re.search(r"\d:\d", frase) \
            or not 2 <= len(normal.split()) <= MAX_PALAVRAS \
            or _PROBLEMA.search(normal) or _PERGUNTA.search(normal):
        return None
    if _EU.match(frase):
        return Relato(frase, "", frase, True)
    if not _COMECA.match(frase):
        return None
    pessoal = bool(re.match(_DONO, frase, re.I))
    m = _MUDOU.match(frase)
    if m:
        return Relato(frase, m["s"], "", pessoal)
    m = _COISA.match(frase)
    if not m:
        return None
    de_gente = normalizar(m["v"]).startswith(("se chama", "faz"))
    return Relato(frase, m["s"], m["r"], pessoal, de_gente, m["v"])
