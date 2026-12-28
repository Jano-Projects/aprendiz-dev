"""
Cofre (2.20) e esquecer pelo chat (2.20): itens sensíveis cifrados e o
"esquece X" com confirmação.

É uma parte da classe Assistente (core/assistente.py), separada para cada
arquivo tratar de um assunto. Os métodos usam self como se estivessem lá.
"""

from __future__ import annotations

from typing import Any
from aprendiz.capacidades import memoria_chat
from aprendiz.memoria.cofre import protegido
from aprendiz.core.comum import Etapas


class CofreMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    # ================================================================ COFRE (2.20)
    MSG_PROTEGIDO = "🔒 *protegido no cofre*"

    def _visivel(self, c: dict[str, Any]) -> str:
        """O conteúdo como pode aparecer: decifrado com o cofre aberto; senão, o aviso."""
        if not protegido(c["conteudo"]):
            return c["conteudo"]
        if self.cofre.aberto:
            texto = self.cofre.decifrar(c["conteudo"])
            self._guardar_segredo(texto)
            return texto
        self._precisa_cofre = self._precisa_cofre or "abrir"
        return self.MSG_PROTEGIDO

    def _revelar(self, candidatos: list) -> None:
        """
        Troca, nos candidatos da busca, o conteúdo cifrado pelo texto (cofre
        aberto) ou pelo aviso. Copia o dicionário: o da base continua cifrado.
        """
        for c in candidatos:
            if protegido(c.conhecimento.get("conteudo")):
                c.conhecimento = {**c.conhecimento, "conteudo": self._visivel(c.conhecimento),
                                  "protegido": True}

    def _comando_cofre(self, acao: str, assunto: str | None, contexto: dict[str, Any],
                       etapas: Etapas) -> tuple[str, str, list] | None:
        """abrir/fechar o cofre, proteger/desproteger um fato do dono."""
        etapas.marcar("Cofre", {"acao": acao, **({"assunto": assunto} if assunto else {})})
        if acao == "fechar":
            self.cofre.fechar()
            return "Cofre fechado. 🔒", "cofre", []
        if acao == "abrir":
            if self.cofre.aberto:
                return "O cofre já está aberto.", "cofre", []
            self._precisa_cofre = "abrir" if self.cofre.existe else "criar"
            return ("Use o botão abaixo: a senha do cofre é digitada numa janela própria, "
                    "nunca no chat (o que vai no chat fica no histórico)."), "cofre", []
        if assunto == memoria_chat.ULTIMO:
            meta = ((contexto.get("resposta") or {}).get("meta") or {})
            ids = [f["id"] for f in meta.get("fontes") or []] if meta.get("tipo") == "ensino" else []
            alvos = [c for c in map(self.banco.obter_conhecimento, ids) if c and not c.get("addon_id")]
        else:
            exato = self._mesmo_fato(assunto)
            alvos = [exato] if exato else [c for c in self._candidatos_esquecer(assunto)[0]
                                            if c.get("pergunta")]
        if not alvos:
            return f"Não encontrei nada que você tenha me ensinado sobre **{assunto}**.", "cofre", []
        if len(alvos) > 1:
            linhas = "\n".join(f"- {c['pergunta']}" for c in alvos[:self.MAX_ESQUECER])
            return (f"Encontrei mais de um item:\n\n{linhas}\n\nDiga qual, pela pergunta "
                    "(ex.: `proteja a senha do wifi`)."), "cofre", []
        c = alvos[0]
        if not c.get("pergunta"):
            return ("Esse item não tem pergunta, e no cofre eu só o acharia por ela. Ensine de novo no "
                    "formato `aprenda em segredo que X é Y`."), "cofre", []
        if (acao == "proteger") == protegido(c["conteudo"]):
            return (f"**{c['pergunta']}** já {'está' if acao == 'proteger' else 'não está'} no cofre.",
                    "cofre", [])
        if not self.cofre.aberto:
            self._precisa_cofre = "abrir" if self.cofre.existe else "criar"
            return ("Para isso preciso do cofre aberto. Use o botão abaixo e eu faço em seguida."
                    if self.cofre.existe else
                    "Você ainda não tem um cofre. Crie um pelo botão abaixo e eu faço em seguida."), "cofre", []
        texto = self._visivel(c)
        self.ensinar(texto, pergunta=c["pergunta"], tipo=c["tipo"], origem=c["origem"], id=c["id"],
                     sensivel=acao == "proteger")
        if acao == "proteger":
            return (f"Guardei no cofre 🔒 a resposta de **{c['pergunta']}**. Ela só aparece com o cofre "
                    "aberto e não vai em exportações."), "cofre", []
        return f"Tirei **{c['pergunta']}** do cofre: agora fica em texto comum.", "cofre", []

    def _rotulo(self, c: dict[str, Any]) -> str:
        """Como um item aparece numa lista: o do cofre, pela pergunta e sem o segredo."""
        if protegido(c["conteudo"]):
            return f"{c.get('pergunta') or 'item'} 🔒"
        return c["conteudo"]

    def _mascarar(self, texto: str) -> str:
        for segredo in sorted(self._segredos, key=len, reverse=True):
            texto = texto.replace(segredo, "••••••")
        return texto

    # ================================================================ ESQUECER (2.20)
    MAX_ESQUECER = 8   # mais que isso, o pedido está vago demais: melhor afinar

    def _candidatos_esquecer(self, assunto: str) -> tuple[list[dict], list[dict]]:
        """
        (do dono, de addons) que falam do assunto: todas as palavras de
        conteúdo do assunto aparecem na pergunta ou no texto (por radical, então
        "senhas do wi-fi" acha "senha do wifi"). A pergunta igual vem primeiro.
        """
        chave = set(self.linguagem.processar(assunto, corrigir=False).radicais)
        if not chave:
            return [], []
        exato = self._mesmo_fato(assunto)
        dono, addons = [], []
        for c in self.banco.todos_conhecimentos():
            if c["tipo"] == "verbete":
                continue
            texto = f"{c.get('pergunta') or ''} {c['conteudo']}"
            if not chave <= set(self.linguagem.processar(texto, corrigir=False).radicais):
                continue
            (addons if c.get("addon_id") else dono).append(c)
        if exato:
            dono = [exato] + [c for c in dono if c["id"] != exato["id"]]
        return dono, addons

    def _esquecer(self, assunto: str, forte: bool, contexto: dict[str, Any],
                  etapas: Etapas) -> tuple[str, str, list] | None:
        """
        Mostra o que vai ser esquecido e pede confirmação; não apaga nada ainda.
        Pedido fraco ("exclua o pedido 5") sem nada do dono sobre o assunto: None,
        e a mensagem segue como pergunta comum.
        """
        if assunto == memoria_chat.ULTIMO:
            anterior = contexto.get("resposta") or {}
            meta = anterior.get("meta") or {}
            ids = [f["id"] for f in meta.get("fontes") or []] if meta.get("tipo") in ("ensino", "conhecimento") else []
            dono = [c for c in map(self.banco.obter_conhecimento, ids) if c]
            # A resposta que a pessoa acabou de ver também é "isso" (2.31), se foi ela que ensinou.
            dono = [] if any(c.get("addon_id") for c in dono) else dono
            addons: list[dict] = []
            if not dono:
                if not forte:
                    return None
                etapas.marcar("Esquecer", {"assunto": "o último ensino", "achados": 0})
                return ("Não sei a que *isso* se refere: diga o assunto, como `esquece a senha do wifi`.",
                        "esquecer", [])
        else:
            dono, addons = self._candidatos_esquecer(assunto)
            if not dono and not forte:
                return None
        etapas.marcar("Esquecer", {"assunto": assunto if assunto != memoria_chat.ULTIMO else "o último ensino",
                                   "do dono": len(dono), "de addons": len(addons)})
        if not dono:
            if addons:
                nomes = sorted({a["addon_id"] for a in addons})
                return (f"O que sei sobre **{assunto}** veio de addon ({', '.join(nomes)}), e não de você: "
                        "não apago por aqui. Para tirar, desative o addon em *Addons*."), "esquecer", []
            return (f"Não encontrei nada que você tenha me ensinado sobre **{assunto}**.", "esquecer", [])
        if len(dono) > self.MAX_ESQUECER:
            return (f"Encontrei {len(dono)} coisas sobre **{assunto}**: é muita coisa para apagar de uma vez. "
                    "Diga um assunto mais preciso, ou use a tela *Base de conhecimento*."), "esquecer", []
        etapas.meta["memoria"] = {"pendente": {"acao": "esquecer", "ids": [c["id"] for c in dono]}}
        if len(dono) == 1:
            texto = f"Vou esquecer isto:\n\n> {self._rotulo(dono[0])}\n\nConfirma? (sim/não)"
        else:
            linhas = "\n".join(f"{i}. {self._rotulo(c)}" for i, c in enumerate(dono, 1))
            texto = (f"Encontrei {len(dono)} coisas que você me ensinou sobre **{assunto}**:\n\n{linhas}\n\n"
                     "Quais eu esqueço? Diga **todos**, os números (ex.: `1 e 3`) ou **não**.")
        if addons:
            texto += "\n\n*O que veio de addons fica: só apago o que você ensinou.*"
        return texto, "esquecer", [self._fonte(c) for c in dono]

    def _confirmar_esquecer(self, mensagem: str, contexto: dict[str, Any],
                            etapas: Etapas) -> tuple[str, str, list] | None:
        """Aplica a resposta a "Confirma?". Sem pedido pendente ou com outro assunto: None."""
        meta = (contexto.get("resposta") or {}).get("meta") or {}
        pendente = (meta.get("memoria") or {}).get("pendente")
        if not pendente or pendente.get("acao") != "esquecer":
            return None
        ids = pendente["ids"]
        escolha = memoria_chat.ler_escolha(mensagem, len(ids))
        if escolha is None:
            return None   # mudou de assunto: o pedido fica para trás
        etapas.marcar("Esquecer", {"confirmacao": escolha if isinstance(escolha, str) else
                                   [i + 1 for i in escolha]})
        if escolha == "nao":
            return "Tudo bem, não apaguei nada.", "esquecer", []
        escolhidos = ids if escolha == "todos" else [ids[i] for i in escolha]
        apagados = []
        for id in escolhidos:
            c = self.banco.obter_conhecimento(id)
            if c and not c.get("addon_id") and self.banco.remover_conhecimento(id):
                apagados.append(self._rotulo(c))
        if not apagados:
            return "Isso já não estava mais guardado.", "esquecer", []
        lista = "\n".join(f"- ~~{t}~~" for t in apagados)
        return (f"Esqueci {'isto' if len(apagados) == 1 else f'estas {len(apagados)} coisas'}:\n\n{lista}"), \
            "esquecer", []
