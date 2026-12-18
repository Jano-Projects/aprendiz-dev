"""
Proximidade (2.24): qual conhecimento da ferramenta é o mais perto de uma
parte da pergunta, e se algum é perto o bastante.

A busca do Aprendiz foi treinada para a base inteira e para perguntas
curtas. Numa pergunta complexa, dentro do addon de uma ferramenta, a conta é
outra: são poucas dezenas de conhecimentos, cada um com vários jeitos de
perguntar (linhas `P:`), e a pessoa usa as palavras dela. Aqui cada parte é
comparada com CADA jeito de perguntar, e vale o mais parecido:

    frase      o quanto a parte e o jeito de perguntar mais próximo têm em comum
    declara    o quanto do assunto da parte está nas linhas P: e A:
    tem        o quanto está em qualquer lugar do conhecimento

As palavras pesam pela raridade no addon: "seletivo" decide, "nota" quase
nada. Uma palavra casa com outra da mesma família ("exporto" e "exportação")
ou, com o addon de vetores, de sentido próximo, valendo menos. A palavra que o
addon não conhece também conta: "telefone do plantão" precisa dar longe.
"""

from __future__ import annotations

import math
from typing import Any

from aprendiz.capacidades.raciocinio import informativas
from aprendiz.core.comum import _parecida
from aprendiz.linguagem.lexico import cosseno
from aprendiz.linguagem.normalizador import normalizar
from aprendiz.memoria.banco import lista_json, teia_de

SENTIDO_MINIMO = 0.7      # cosseno a partir do qual duas palavras são "de sentido próximo"
VALE_SENTIDO = 0.6        # quanto vale um casamento pelo sentido (1 = a mesma palavra)
VALE_FAMILIA = 0.9        # e um pela família
PESO_DESCONHECIDA = 0.6   # palavra fora do addon, perto da mais rara dele
PESO_FRASE, PESO_DECLARA, PESO_TEM = 0.5, 0.3, 0.2


class Proximidade:
    """Índice dos conhecimentos de um addon (ou da base) para comparar com as partes de uma pergunta."""

    def __init__(self, docs: list[dict[str, Any]], lexico) -> None:
        self.lexico = lexico
        self.docs = {d["id"]: d for d in docs}
        self.frases: dict[str, list[set[str]]] = {}
        self.declaradas: dict[str, set[str]] = {}
        self.todas: dict[str, set[str]] = {}
        em: dict[str, int] = {}
        for d in docs:
            teia = teia_de(d) or {}
            formas = [d.get("pergunta") or "", *lista_json(d, "variacoes"), *(teia.get("assuntos") or [])]
            self.frases[d["id"]] = [f for f in (set(informativas(x)) for x in formas) if f]
            self.declaradas[d["id"]] = set().union(*self.frases[d["id"]])
            self.todas[d["id"]] = self.declaradas[d["id"]] | set(informativas(d.get("conteudo") or ""))
            for p in self.todas[d["id"]]:
                em[p] = em.get(p, 0) + 1
        self.total = max(1, len(docs))
        self.raridade = {p: math.log(1 + self.total / n) for p, n in em.items()}
        self.maxima = math.log(1 + self.total)     # a raridade de uma palavra que está num conhecimento só
        self._vetores: dict[str, list[float] | None] = {}
        self._casadas: dict[str, dict[str, float]] = {}

    def _vetor(self, palavra: str) -> list[float] | None:
        if palavra not in self._vetores:
            self._vetores[palavra] = self.lexico.vetor(palavra) if self.lexico.tem_vetores else None
        return self._vetores[palavra]

    def _casa(self, palavra: str) -> dict[str, float]:
        """As palavras do addon que casam com esta, e quanto vale cada casamento."""
        if palavra in self._casadas:
            return self._casadas[palavra]
        achadas: dict[str, float] = {}
        vetor = None if palavra.isdigit() else self._vetor(palavra)
        for outra in self.raridade:
            if outra == palavra:
                achadas[outra] = 1.0
            elif palavra.isdigit() or outra.isdigit():
                continue
            elif _parecida(palavra, {outra}, False, self.lexico):
                achadas[outra] = VALE_FAMILIA
            elif vetor is not None and (v := self._vetor(outra)) is not None:
                perto = cosseno(vetor, v)
                if perto >= SENTIDO_MINIMO:
                    achadas[outra] = VALE_SENTIDO * perto
        if len(self._casadas) > 3000:      # conversa longa: não deixa a memória crescer
            self._casadas.clear()
        self._casadas[palavra] = achadas
        return achadas

    def peso(self, palavra: str) -> float:
        """Raridade da palavra; a que só casa por família ou sentido pesa como a que ela casa."""
        if palavra in self.raridade:
            return self.raridade[palavra]
        casadas = self._casa(palavra)
        if casadas:
            return self.raridade[max(casadas, key=lambda p: casadas[p])]
        return self.maxima * PESO_DESCONHECIDA

    def notas(self, texto: str) -> dict[str, tuple[float, float, float]]:
        """Para cada conhecimento que tem algo do texto: (nota, declara, tem), de 0 a 1."""
        palavras = list(dict.fromkeys(informativas(texto)))
        if not palavras:
            return {}
        pesos = {p: self.peso(p) for p in palavras}
        soma = sum(pesos.values())
        casadas = {p: self._casa(p) for p in palavras}

        def coberto(grupo: set[str]) -> float:
            return sum(pesos[p] * max((v for o, v in casadas[p].items() if o in grupo), default=0.0)
                       for p in palavras) / soma

        resultado = {}
        for i in self.docs:
            tem = coberto(self.todas[i])
            if not tem:
                continue
            declara = coberto(self.declaradas[i])
            melhor = 0.0
            for frase in self.frases[i]:
                lembra = coberto(frase)
                if not lembra:
                    continue
                inteira = sum(self.raridade[o] for o in frase)
                usada = sum(self.raridade[o] * max((casadas[p].get(o, 0.0) for p in palavras), default=0.0)
                            for o in frase)
                precisa = usada / inteira
                melhor = max(melhor, 2 * precisa * lembra / (precisa + lembra) if precisa + lembra else 0.0)
            resultado[i] = (PESO_FRASE * melhor + PESO_DECLARA * declara + PESO_TEM * tem, declara, tem)
        return resultado
