"""
"Você quis dizer…?" (2.29): na dúvida, o Aprendiz mostra até 3 opções, e a
que a pessoa escolhe fica lembrada para a próxima vez.

Por que opções, e não a melhor resposta com um aviso? Quando ele não tem
certeza, a resposta certa muitas vezes está em 2º ou 3º lugar. Nas perguntas
novas (homologar.py --novas), olhar as 3 primeiras acha bem mais do que olhar
só a primeira, sem nenhum custo.

A escolha serve para duas coisas:
    • a MESMA pergunta passa a ser respondida direto (tabela `escolhas`);
    • vira um exemplo para o ajuste pessoal da busca (tabela `avaliacoes`).

É uma parte da classe Assistente (core/assistente.py), separada para cada
arquivo tratar de um assunto. Os métodos usam self como se estivessem lá.
"""

from __future__ import annotations

import re
from typing import Any

from aprendiz.algoritmos import RESPOSTAS
from aprendiz.algoritmos.base import Candidato
from aprendiz.linguagem.normalizador import normalizar
from aprendiz.memoria.cofre import protegido

MAX_OPCOES = 3
# Abaixo disto, a opção não tem quase nada a ver e só atrapalha a leitura.
CHANCE_MINIMA = 0.02

# "2", "a segunda", "opção 3", "o primeiro": a resposta de quem só tem o teclado.
_NUMERO = re.compile(r"^(?:(?:a|o|e a|e o|quero a|quero o) )?(?:opcao |numero )?"
                     r"(?:(?P<n>[1-3])|(?P<o>primeir|segund|terceir)[ao])(?: opcao)?$")
_NENHUMA = re.compile(r"^(?:nao,? )?nenhum[ao]?(?: (?:dess[ae]s|del[ae]s|dest[ae]s|das opcoes|das tres))?$")
_ORDEM = {"primeir": 1, "segund": 2, "terceir": 3}


class EscolhaMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    def _opcoes(self, candidatos: list[Candidato], escolhidos: list[Candidato] = ()) -> list[dict[str, Any]]:
        """
        Os conhecimentos que valem como opção, do mais provável para o menos. Os
        `escolhidos` (a resposta que seria dada) vêm antes e valem com qualquer chance:
        o assunto exato pode ter trazido um que a busca dava como improvável (2.30).
        """
        saida, titulos = [], set()
        for i, c in enumerate([*escolhidos, *candidatos]):
            doc = c.conhecimento
            titulo = self._titulo(doc)
            improvavel = i >= len(escolhidos) and c.confianca < CHANCE_MINIMA
            if (improvavel or not doc.get("pergunta") or protegido(doc["conteudo"])
                    or c.detalhes.get("verbete") or titulo.lower() in titulos):
                continue
            titulos.add(titulo.lower())
            saida.append(doc)
        return saida[:MAX_OPCOES]

    def _oferecer(self, docs: list[dict[str, Any]], etapas: Any) -> str:
        """Grava as opções no meta (a interface faz os botões) e devolve a lista numerada."""
        etapas.meta["opcoes"] = [{"id": d["id"], "titulo": self._titulo(d)} for d in docs]
        return "\n".join(f"{i}. {self._titulo(d)}" for i, d in enumerate(docs, start=1))

    # ------------------------------------------------------------------ escolher
    def _escolha_pela_mensagem(self, mensagem: str, contexto: dict[str, Any], resposta: str,
                               etapas: Any) -> tuple[str, str, list] | None:
        """A pessoa respondeu às opções da mensagem anterior ("2", "a segunda", "nenhuma")?"""
        anterior = (contexto.get("resposta") or {}).get("meta") or {}
        opcoes = anterior.get("opcoes")
        if not opcoes:
            return None
        texto = normalizar(mensagem)
        pergunta = anterior.get("pergunta") or ""
        if _NENHUMA.match(texto):
            etapas.meta["pergunta"] = pergunta      # o botão "Ensinar isso" abre com ela
            etapas.marcar("Escolha", {"nenhuma": True})
            return ("Então ainda não sei responder isso. Se você souber, clique em **Ensinar isso** e eu "
                    "passo a saber."), "desconhecido", []
        m = _NUMERO.match(texto)
        numero = int(m["n"] or _ORDEM[m["o"]]) if m else 0
        if not 1 <= numero <= len(opcoes):
            return None
        return self._escolher(pergunta, opcoes[numero - 1]["id"], resposta, etapas)

    def _escolha_pelo_botao(self, escolha: dict[str, str], resposta: str, etapas: Any) -> tuple[str, str, list]:
        """Clique numa opção. Só vale uma opção que aquela mensagem ofereceu."""
        msg = self.banco.obter_mensagem(escolha["mensagem_id"])
        meta = (msg or {}).get("meta") or {}
        if escolha["conhecimento_id"] not in {o["id"] for o in meta.get("opcoes") or []}:
            raise ValueError("Essa opção não está mais disponível. Pergunte de novo.")
        return self._escolher(meta.get("pergunta") or "", escolha["conhecimento_id"], resposta, etapas)

    def _escolher(self, pergunta: str, conhecimento_id: str, resposta: str,
                  etapas: Any) -> tuple[str, str, list]:
        doc = self.banco.obter_conhecimento(conhecimento_id)
        if doc is None:
            return ("Esse conhecimento não está mais na base (o addon pode ter sido atualizado). "
                    "Pergunte de novo, por favor."), "desconhecido", []
        self.banco.guardar_escolha(normalizar(pergunta), doc)
        self._avaliar_fonte(pergunta, doc["id"], True, "escolha")
        return self._responder_escolhido(doc, pergunta, resposta, etapas, lembrada=False)

    # ------------------------------------------------------------------ lembrar
    def _escolha_lembrada(self, mensagem: str, consulta: Any, resposta: str,
                          etapas: Any) -> tuple[str, str, list] | None:
        """A pessoa já escolheu uma opção para esta mesma pergunta? O que ela ENSINOU vem antes."""
        doc = self.banco.obter_escolha(normalizar(mensagem))
        if doc is None or self._dono_ensinou_exatamente(consulta):
            return None
        return self._responder_escolhido(doc, mensagem, resposta, etapas, lembrada=True)

    def _responder_escolhido(self, doc: dict[str, Any], pergunta: str, resposta: str, etapas: Any,
                             lembrada: bool) -> tuple[str, str, list]:
        etapas.marcar("Escolha", {"conhecimento": self._titulo(doc), "lembrada": lembrada})
        etapas.meta["pergunta"] = pergunta          # 👍, 👎 e Corrigir valem para a pergunta original
        self.contexto.caminho = None
        gerada = RESPOSTAS[resposta].responder(
            self.linguagem.processar(doc["pergunta"] or pergunta), [Candidato(doc, 1.0, 1.0)], self.contexto)
        return gerada.texto, "conhecimento", [self._fonte(doc)]
