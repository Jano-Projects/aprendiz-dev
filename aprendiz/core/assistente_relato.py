"""
Relato (2.30): a pessoa conta algo dela ("a conta de luz vence dia 10") e o
Aprendiz oferece para guardar. Só grava depois do "sim" ou do botão, pelo mesmo
caminho do "aprenda que…".

É uma parte da classe Assistente (core/assistente.py), separada para cada
arquivo tratar de um assunto. Os métodos usam self como se estivessem lá.
"""

from __future__ import annotations

import re
from typing import Any

from aprendiz.capacidades import agenda, memoria_chat, perguntas, relato
from aprendiz.core.comum import PADRAO_FATO, _capitalizar
from aprendiz.linguagem.escrita import por_extenso
from aprendiz.linguagem.normalizador import normalizar
from aprendiz.memoria.banco import lista_json
from aprendiz.memoria.cofre import protegido

GUARDAR = "Guardar isso"      # o que o botão da tela envia
_SIM = {"sim", "s", "pode", "ok", "claro", "isso", "quero", "por favor", "guarda", "guarde", "guardar", "guardar isso",
        "guarda isso", "guarde isso", "pode guardar", "sim guarda", "sim guarde", "sim pode", "sim pode guardar",
        "troca", "troque", "trocar", "pode trocar", "sim troca", "anota", "anote", "salva", "salve"}
_NAO = {"nao", "n", "nao precisa", "nao guarda", "nao guarde", "deixa", "deixa pra la", "melhor nao", "nao obrigado",
        "nao obrigada", "cancela"}


_DATA_OU_PRECO = re.compile(r"\bdia \d|\b\d{1,2}h|\b\d{1,2}:\d\d\b|\breais\b|r\$|\bde (?:janeiro|fevereiro|marco|abril|maio|"
                            r"junho|julho|agosto|setembro|outubro|novembro|dezembro)\b")


class RelatoMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    def _oferecer_guardar(self, mensagem: str, consulta: Any, busca: str,
                          etapas: Any) -> tuple[str, str, list] | None:
        """Se a mensagem conta algo pessoal, pergunta se é para guardar. Nada é gravado aqui."""
        # Por extenso, menos no que parece senha ou documento: ali cada letra conta.
        contado = relato.ler(mensagem if memoria_chat.parece_sensivel(mensagem) else por_extenso(mensagem))
        if contado is None:
            return None
        # "a entrevista é amanhã": guardado assim, seria mentira no dia seguinte (2.31).
        contado = relato.ler(agenda.fixar(contado.frase, self.hoje())) or contado
        antigo = self._mesmo_relato(contado)
        candidatos, aceitos, _ = self.buscar(consulta, busca)
        if antigo is None and self._e_do_addon(contado, consulta, aceitos):
            return None
        # "a farmácia abre no domingo": se o que a pessoa ensinou trata de tudo isso, era pergunta.
        if aceitos and not aceitos[0].conhecimento.get("addon_id") and contado.valor \
                and not any(ch.isdigit() for ch in contado.valor) and self._declara_tudo(consulta, aceitos[0]):
            return None
        etapas.marcar("Relato", {"sujeito": contado.sujeito or "—", "valor": contado.valor or "—",
                                 "já guardado": self._titulo(antigo) if antigo else "não"})

        if not contado.valor:      # "a senha do wifi mudou": falta dizer para quê
            return (f"Entendi que **{contado.sujeito}** mudou, mas não para quê. Escreva "
                    f"`a partir de agora {contado.sujeito} é …` e eu guardo o novo."), "relato", []
        if antigo and protegido(antigo["conteudo"]):
            # O valor não pode ficar escrito na conversa: vai direto pelo caminho do cofre.
            self._guardar_segredo_digitado(mensagem, contado.valor)
            return (f"**{self._titulo(antigo)}** está no cofre 🔒. Para trocar, escreva "
                    f"`a partir de agora {contado.sujeito} é …`."), "relato", []
        if antigo and " ".join(normalizar(antigo["conteudo"]).split()) == normalizar(contado.frase):
            return f"Isso eu já tenho guardado: {antigo['conteudo']}", "relato", [self._fonte(antigo)]

        troca = antigo is not None
        etapas.meta["guardar"] = {"frase": contado.frase, "troca": troca, **({"id": antigo["id"]} if antigo else {})}
        if troca:
            return (f"Sobre **{self._titulo(antigo)}**, eu tenho guardado: {antigo['conteudo']}\n\n"
                    f"Quer que eu troque por *{contado.frase}*? Responda **sim** ou **não**."), "relato", []
        texto = f"Quer que eu guarde isso? *{contado.frase}*\n\nResponda **sim** ou **não**."
        # Pode ser que a pessoa estivesse perguntando do jeito dela: mostra o que a base tem.
        opcoes = self._opcoes([c for c in aceitos if c.conhecimento.get("addon_id")])
        if opcoes:
            texto += "\n\nOu você queria saber:\n\n" + self._oferecer(opcoes, etapas)
        return texto, "relato", [self._fonte(d) for d in opcoes]

    def _mesmo_relato(self, contado: relato.Relato) -> dict[str, Any] | None:
        """
        O fato guardado que este relato atualiza: o que responde à mesma pergunta
        principal ("quando vence a conta de luz", 2.31) ou, em "X é Y", o de mesmo
        sujeito. "Minha moto está na oficina" não troca "minha moto custou 9 mil".
        """
        if contado.sujeito and (not contado.valor or PADRAO_FATO.match(f"aprenda que {contado.frase}")):
            fato = self._mesmo_fato(contado.sujeito)
            if fato and (not contado.valor or not lista_json(fato, "variacoes")):   # inclui o que está no cofre
                return fato
        principal = perguntas.gerar(contado.frase)[:1]
        if not principal:
            return None
        alvo = normalizar(principal[0])
        for c in self.banco.todos_conhecimentos():
            if not c.get("addon_id") and [normalizar(p) for p in lista_json(c, "variacoes")[:1]] == [alvo]:
                return c
        return None

    def _e_do_addon(self, contado: relato.Relato, consulta: Any, aceitos: list) -> bool:
        """
        A frase fala do assunto de um addon ("o vetor é passado por referência"), e
        não de algo da pessoa? Uma palavra só que é assunto de addon ("minha variável",
        "o join") conta uma dúvida. Com "meu/minha" e mais palavras ("minha tabela de
        preços"), só se o addon declara a frase toda. Senha, documento e
        nome de gente são sempre da pessoa.
        """
        if contado.de_gente or memoria_chat.parece_sensivel(contado.sujeito):
            return False
        if _DATA_OU_PRECO.search(normalizar(contado.valor)):   # "a consulta é dia 9 de março" não é SQL (2.31)
            return False
        sujeito = self.linguagem.processar(contado.sujeito, corrigir=False)
        if len(set(sujeito.radicais)) == 1 and sujeito.radicais[0] in self._palavras_dos_addons():
            return True
        if not aceitos or not aceitos[0].conhecimento.get("addon_id"):
            return False
        if self._declara_tudo(consulta, aceitos[0]):
            return True
        if contado.pessoal:
            return False
        return any(self._declara_tudo(sujeito, c) for c in aceitos if c.conhecimento.get("addon_id"))

    def _palavras_dos_addons(self) -> set[str]:
        """Os radicais das perguntas dos addons (sem os verbetes). Refeito quando a base muda."""
        if getattr(self, "_palavras_versao", None) != self.banco.versao_conhecimento:
            perguntas = (d.get("pergunta") or "" for d in self.banco.conhecimentos_ativos()
                         if d.get("addon_id") and d.get("tipo") != "verbete")
            self._palavras_addons = set(self.linguagem.processar(" ".join(perguntas), corrigir=False).radicais)
            self._palavras_versao = self.banco.versao_conhecimento
        return self._palavras_addons

    def _confirmar_guardar(self, mensagem: str, contexto: dict[str, Any], busca: str, resposta: str,
                           etapas: Any) -> tuple[str, str, list] | None:
        """Aplica o "sim" ou o "não" à oferta da mensagem anterior. Com outro assunto: None."""
        pendente = ((contexto.get("resposta") or {}).get("meta") or {}).get("guardar")
        if not pendente:
            return None
        texto = normalizar(mensagem).strip(" .!")
        if texto in _NAO:
            etapas.marcar("Relato", {"confirmacao": "não"})
            return "Tudo bem, não guardei nada.", "relato", []
        if texto not in _SIM:
            return None
        etapas.marcar("Relato", {"confirmacao": "sim"})
        antigo = self.banco.obter_conhecimento(pendente["id"]) if pendente.get("id") else None
        if antigo and not antigo.get("addon_id") and not protegido(antigo["conteudo"]):
            c = self.ensinar(f"{_capitalizar(pendente['frase'])}.", pergunta=antigo["pergunta"], tipo=antigo["tipo"],
                             origem="chat", id=antigo["id"])
            return (f"Atualizei! Agora tenho guardado:\n\n{c['conteudo']}\n\n*Antes era: {antigo['conteudo']}*",
                    "ensino", [self._fonte(c)])
        return self._pipeline(f"aprenda que {pendente['frase']}", busca, resposta, etapas, None, 1)
