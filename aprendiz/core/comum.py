"""
Constantes, expressões e funções que o Assistente e suas partes usam
(core/assistente*.py). Ficam aqui para cada parte poder importá-las sem
importar o Assistente inteiro.
"""

from __future__ import annotations

import re
import time
from typing import Any, Callable

from rapidfuzz import fuzz, process

from aprendiz.linguagem.normalizador import normalizar
from aprendiz.linguagem.stemmer import singular
from aprendiz.memoria.cofre import protegido

# ---------------------------------------------------------------------------
# Padrões de ensino explícito. Usamos regex (e não só o classificador) porque
# aqui precisamos EXTRAIR as partes da frase, não apenas reconhecer a intenção.
# ---------------------------------------------------------------------------
_VERBOS_ENSINO = r"(?:aprenda|aprende|memorize|memoriza|lembre(?:-se)?|anote|guarde|grave|registre)"

# Começos que dizem que algo MUDOU (2.6): o fato novo substitui o antigo.
_MUDANCA = ("a partir de agora ", "de agora em diante ", "daqui pra frente ",
            "daqui para frente ")

# "pergunta: horário da farmácia resposta: 8h às 20h"
PADRAO_PAR = re.compile(r"^\s*pergunta\s*:\s*(?P<p>.+?)\s*resposta\s*:\s*(?P<r>.+)$",
                        re.I | re.S)

# "aprenda que a senha do wifi é casa123"
PADRAO_FATO = re.compile(
    rf"^\s*{_VERBOS_ENSINO}\s+(?:que\s+)?(?P<p>.+?)\s+(?P<v>é|são|fica|ficam|custa|custam|abre|abrem)\s+(?P<r>.+?)\s*[.!]?\s*$",
    re.I | re.S,
)

# "anote: levar o carro na revisão em março"
# O \b (2.30): "guardei o passaporte" não é "guarde" + "i o passaporte".
PADRAO_NOTA = re.compile(rf"^\s*(?:{_VERBOS_ENSINO}|lembrete)\b\s*(?:(?:que|isso)\b|:)?\s*:?\s*(?P<n>.+)$",
                         re.I | re.S)

INTENCOES_SOCIAIS = {"saudacao", "despedida", "agradecimento", "ajuda"}
PROBABILIDADE_MINIMA_SOCIAL = 0.45
MARGEM_MINIMA_SOCIAL = 2.0  # a 1ª intenção precisa ser 2x mais provável que a 2ª
MAX_TOKENS_SOCIAL = 6  # frases longas provavelmente são perguntas de verdade

MSG_NAO_SEI = (
    "Ainda não fui ensinado sobre isso. Você pode me ensinar clicando em "
    "**Ensinar isso** logo abaixo, ou escrevendo algo como "
    "`aprenda que ... é ...`."
)
# Pedido composto (1.0): "qual a senha do wifi e o horário da farmácia?". A mensagem
# é dividida em "?", ";" ou num " e " seguido de artigo ou palavra de pergunta.
_DIVISOR_COMPOSTO = re.compile(
    r"\s*[?;]\s+|\s+e\s+(?=(?:o|a|os|as|qual|quais|quando|onde|como|quanto|quantos|quantas|"
    r"quem|que|do|da|dos|das)\b)", re.IGNORECASE)
_PARTE_PERGUNTA = re.compile(
    r"^(?:o que|por que|qual|quais|quando|onde|como|quanto|quantos|quantas|quem)\b", re.IGNORECASE)
MAX_PARTES_COMPOSTO = 4
MAX_ITENS_PANORAMA = 6
PALAVRAS_COMUNS_ASSUNTO = 300  # "quero FAZER um bolo": as N mais comuns saem do assunto
MAX_ELOS_VERBETE = 5     # no dicionário: até 5 equivalências (e 5 falsos amigos) por resposta
FOLGA_MELHOR_ASSUNTO = 0.6  # o único que bate MAIS que todos no assunto: até 60% do limiar
PALAVRA_FORTE = 1.5    # folga só se alguma palavra vale isto no assunto (rara e no título)
COBERTURA = 0.5        # cada palavra da pergunta coberta pelo assunto declarado soma isto
FOLGA_ASSUNTO = 0.8   # quem bate no assunto declarado é aceito até 80% do limiar
# Palavras de pergunta que não dizem assunto (não contam para "mesmo assunto da conversa").
_SEM_ASSUNTO = frozenset({"como", "qual", "quais", "quando", "onde", "porque", "para", "fazer", "faco",
                          "serve", "posso", "devo", "existe", "diferenca", "entre", "sobre", "isso"})
MAX_PROFUNDIDADE = 2  # o diálogo pode reprocessar a mensagem (resto, continuação)

MSG_SEM_NORMA = (
    "Para revisar textos, preciso de um addon de **norma** ativo: os addons de português "
    "de cada país (Brasil, Portugal, Angola, Moçambique, Cabo Verde, Guiné-Bissau, São Tomé "
    "e Príncipe e Timor-Leste) trazem o vocabulário e as regras de gramática. Eles estão "
    "na loja oficial."
)
# "quero ver...", "preciso apagar...": pedido. "quero te ensinar" e "quero que você saiba" não.
PADRAO_QUERO_FAZER = re.compile(
    r"^(?:eu )?(?:quero|queria|preciso|gostaria de) (?!ensinar|gravar|anotar|registrar)\w+[aeio]r\b")
# "quero te ensinar uma coisa": quer ensinar, mas ainda não disse o quê (2.30).
PADRAO_QUERO_ENSINAR = re.compile(
    r"^(?:eu )?(?:quero|queria|vou|preciso|posso|gostaria de) (?:te |lhe )?ensinar"
    r"(?: (?:algo|isso|uma coisa|umas coisas|alguma coisa|uma informacao)(?: nov[ao]s?)?)?(?: (?:a|pra|para) voce)?$")
MSG_FORMATO_ENSINO = (
    "Entendi que você quer me ensinar algo, mas não consegui separar a "
    "informação. Tente um destes formatos:\n\n"
    "- `aprenda que a senha do wifi é casa123`\n"
    "- `pergunta: horário da farmácia resposta: 8h às 20h`\n"
    "- `anote: levar o carro na revisão em março`"
)


def _capitalizar(texto: str) -> str:
    return texto[:1].upper() + texto[1:] if texto else texto


class Etapas:
    """
    Pequeno cronômetro que registra cada etapa do pipeline.

    `ouvinte` (2.4) é chamado a cada etapa marcada, no momento em que ela
    termina: é assim que o Monitor da interface mostra o pipeline AO VIVO
    (rota /api/chat/fluxo). Sem ouvinte, nada muda.
    """

    def __init__(self, ouvinte: Callable[[dict[str, Any]], None] | None = None) -> None:
        self.lista: list[dict[str, Any]] = []
        self.meta: dict[str, Any] = {}  # dados extras da resposta (ex.: recomendação)
        self._inicio_total = time.perf_counter()
        self._inicio = self._inicio_total
        self.ouvinte = ouvinte

    def marcar(self, nome: str, dados: dict[str, Any]) -> None:
        agora = time.perf_counter()
        etapa = {"nome": nome, "ms": round((agora - self._inicio) * 1000, 2),
                 "inicio_ms": round((self._inicio - self._inicio_total) * 1000, 2),
                 "dados": dados}
        self.lista.append(etapa)
        self._inicio = agora
        if self.ouvinte is not None:
            self.ouvinte({**etapa, "indice": len(self.lista) - 1})

    @property
    def total_ms(self) -> float:
        return round((time.perf_counter() - self._inicio_total) * 1000, 2)


def _parecida(palavra: str, palavras: set[str], digitacao: bool = True, lexico=None) -> bool:
    """`palavra` aparece em `palavras`, com folga para flexão (mesmo começo) ou digitação."""
    # Começo comum, com folga para flexão ("índices" → "índice"); em palavra de
    # 5 letras, a folga de 2 juntava palavras diferentes ("valeu" e "vale").
    # Com o léxico (2.3.1), o começo comum precisa ser da mesma FAMÍLIA:
    # "indicar" não é flexão de "índice", só começa igual.
    raiz = palavra[:max(5, len(palavra) - 2)] if len(palavra) >= 5 else palavra
    if any(p.startswith(raiz) and not (lexico is not None and lexico.sem_relacao(palavra, p))
           for p in palavras):
        return True
    # Singular e plural ("pão" ↔ "pães", "animal" ↔ "animais"): o começo
    # comum não pega plurais que trocam a terminação (2.5.1).
    forma = singular(palavra)
    if any(singular(p) == forma and not (lexico is not None and lexico.sem_relacao(palavra, p))
           for p in palavras):
        return True
    # Gerúndio → infinitivo ("dividindo" → "dividir", "ordenando" → "ordenar").
    # Só essa flexão exata: juntar por radical misturaria "ligações" e "ligada".
    for fim, troca in (("ando", "ar"), ("endo", "er"), ("indo", "ir")):
        if palavra.endswith(fim) and len(palavra) > len(fim) + 2:
            if palavra[: -len(fim)] + troca in palavras:
                return True
    if not digitacao:
        return False
    perto = [p for p in palavras if abs(len(p) - len(palavra)) <= 2 and len(p) >= 3]
    return process.extractOne(palavra, perto, scorer=fuzz.ratio, score_cutoff=85) is not None


def texto_indexado(pergunta: str | None, conteudo: str, variacoes: list[str] | None = None) -> str:
    """
    O texto que vira índice de busca: pergunta + variações + conteúdo. O que
    está no cofre (2.20) entra só pela pergunta: o segredo não vai para o índice.
    """
    return " ".join([pergunta or "", *(variacoes or []), "" if protegido(conteudo) else conteudo])


_ATUALIZAR = re.compile(r"^(?:por favor )?(?:(?:verifi\w*|procur\w*|busc\w*)(?: (?:se ha|se tem|se existem?))?"
                        r" (?:(?:as|por) )?(?:atualizacoes|atualizacao|versao nova|novas versoes)"
                        r"(?P<e> e (?:atualiz\w*|aplic\w*|instal\w*)(?: (?:tudo|todas?|elas?|os addons|o app))?)?"
                        r"|(?P<ve>(?:verifi\w*|procur\w*) e atualiz\w*(?: (?:tudo|se|o aprendiz|os addons))?)"
                        r"|(?P<so>atualiz(?:e|ar|a)(?: (?:se|tudo|o aprendiz|os addons|seus addons|o app|voce)"
                        r"(?: e (?:os|seus) addons)?)?))(?: por favor)?$")


# Cortesia no começo ou no fim (2.5.1): "por favor, sinônimos de aldeia",
# "qual a senha do wifi, obrigado". Ela não diz nada sobre o assunto, mas
# atrapalhava as etapas que leem a frase por padrões (dicionário, padrões).
_CORTESIA = r"(?:por favor|por gentileza|porfavor|porfa|pfvr|pfv|plis|pls)"
_CORTESIA_INICIO = re.compile(rf"^\s*{_CORTESIA}\b[\s,;:!.-]*", re.IGNORECASE)
_CORTESIA_FIM = re.compile(rf"[\s,;:-]+(?:{_CORTESIA}|obrigad[oa]|obgd?|valeu|vlw)[\s!.?]*$",
                           re.IGNORECASE)


def sem_cortesia(mensagem: str) -> str:
    """
    Tira "por favor" (e parecidos) do começo, e "por favor"/"obrigado" do fim,
    se sobrarem pelo menos duas palavras. "por favor" sozinho fica como está.
    """
    limpa = _CORTESIA_FIM.sub("", _CORTESIA_INICIO.sub("", mensagem)).strip()
    return limpa if len(limpa.split()) >= 2 else mensagem


def _pedido_atualizacao(mensagem: str) -> str | None:
    """'verificar', 'aplicar' ou None. Só frases curtas e diretas viram o gatilho."""
    m = _ATUALIZAR.match(normalizar(mensagem))
    if not m:
        return None
    return "aplicar" if m["e"] or m["so"] or m["ve"] else "verificar"
