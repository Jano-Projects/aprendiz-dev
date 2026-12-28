"""
Ensinar: gravar conhecimento, importar texto, reindexar e o ensino pelo chat
("aprenda que...", "a partir de agora...", fatos que substituem outros).

É uma parte da classe Assistente (core/assistente.py), separada para cada
arquivo tratar de um assunto. Os métodos usam self como se estivessem lá.
"""

from __future__ import annotations

import re
from typing import Any
from aprendiz.addons import pacote as pacotes
from aprendiz.memoria.banco import lista_json, teia_de
from aprendiz.capacidades import memoria_chat, perguntas
from aprendiz.linguagem.normalizador import normalizar
from aprendiz.memoria.cofre import ErroCofre, protegido
from aprendiz.core.comum import PADRAO_FATO, PADRAO_NOTA, PADRAO_PAR, _MUDANCA, _capitalizar, texto_indexado


class EnsinoMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    # ================================================================ ENSINO
    def ensinar(self, conteudo: str, pergunta: str | None = None,
                tipo: str | None = None, origem: str = "manual",
                id: str | None = None, sensivel: bool = False) -> dict[str, Any]:
        """
        Grava um conhecimento já calculando seu texto de busca (radicais).
        `sensivel` (2.20): o conteúdo vai cifrado para o cofre, que precisa
        estar aberto (ErroCofre se não estiver), e o índice fica só com a
        pergunta, que por isso é obrigatória.
        """
        conteudo = conteudo.strip()
        pergunta = (pergunta or "").strip() or None
        if not conteudo:
            raise ValueError("O conteúdo não pode ficar vazio.")
        tipo = tipo or ("pergunta" if pergunta else "nota")
        texto = f"{pergunta or ''} {conteudo}"
        if sensivel:
            if not pergunta:
                raise ValueError("Para ir ao cofre, o item precisa de uma pergunta (ex.: senha do banco).")
            conteudo, texto = self.cofre.cifrar(conteudo), pergunta
        # Outras formas de perguntar (2.31). No cofre, nada do conteúdo é lido.
        variacoes = [] if sensivel or tipo == "trecho" else perguntas.gerar(conteudo)
        texto_busca = self._indexar_fato(texto, variacoes)
        return self.banco.salvar_conhecimento(
            conteudo=conteudo, tipo=tipo, pergunta=pergunta, origem=origem,
            texto_busca=texto_busca, id=id, variacoes=variacoes,
        )

    def importar_texto(self, nome_arquivo: str, texto: str,
                       tamanho_maximo: int = 800) -> int:
        """Divide um arquivo de texto em trechos (por parágrafo) e ensina cada um."""
        trechos = pacotes.dividir_em_trechos(texto, tamanho_maximo)
        for trecho in trechos:
            self.ensinar(trecho, tipo="trecho", origem=f"arquivo:{nome_arquivo}")
        return len(trechos)

    def _indexar_fato(self, texto: str, variacoes: list[str]) -> str:
        """
        O texto de busca do que o dono ensinou. Das perguntas geradas (2.31) entra só o
        que falta, uma vez: "pedidos" repetido em cada uma daria ao fato um peso que ele não tem.
        """
        base = self.linguagem.processar(texto, corrigir=False).texto_busca.split()
        # "cadê" fica fora do índice: tem o mesmo radical de "cada" ("quantos pedidos CADA cliente fez").
        formas = " ".join(p for v in variacoes for p in v.split() if p != "cadê")
        extra = self.linguagem.processar(formas, corrigir=False).texto_busca.split() if formas else []
        return " ".join([*base, *dict.fromkeys(r for r in extra if r not in base)])

    def reindexar(self) -> int:
        """
        Recalcula o texto de busca de toda a base (inclusive de addons).
        Necessário quando sinônimos ou abreviações mudam, porque eles alteram
        os radicais gravados. Tudo é gravado numa única transação.
        """
        docs = self.banco.todos_conhecimentos()
        self.banco.atualizar_textos_busca([
            (doc["id"], self._indexar_fato(texto_indexado(doc["pergunta"], doc["conteudo"]),
                                           lista_json(doc, "variacoes")))
            if not doc.get("addon_id") else
            (doc["id"], self.linguagem.processar(
                texto_indexado(doc["pergunta"], doc["conteudo"],
                               lista_json(doc, "variacoes") + ((teia_de(doc) or {}).get("assuntos") or [])),
                corrigir=False).texto_busca)
            for doc in docs
        ])
        self.banco.definir_meta("assinatura_indice", self._assinatura_indice())
        return len(docs)

    CHAVE_PERGUNTAS = "perguntas_geradas"
    VERSAO_PERGUNTAS = "1"

    def _gerar_perguntas_do_que_ja_sabe(self) -> None:
        """
        O que o dono ensinou antes da 2.31 ganha as outras formas de perguntar, uma
        vez só. A pergunta e o conteúdo dele não mudam; o que está no cofre não é lido.
        """
        if self.banco.obter_meta(self.CHAVE_PERGUNTAS) == self.VERSAO_PERGUNTAS:
            return
        novas = {}
        for c in self.banco.todos_conhecimentos():
            if not c.get("addon_id") and not protegido(c["conteudo"]) and c.get("tipo") != "trecho":
                formas = perguntas.gerar(c["conteudo"])
                if formas:
                    novas[c["id"]] = (formas, self._indexar_fato(texto_indexado(c["pergunta"], c["conteudo"]), formas))
        if novas:
            self.banco.definir_variacoes({i: f for i, (f, _) in novas.items()})
            self.banco.atualizar_textos_busca([(i, t) for i, (_, t) in novas.items()])
        self.banco.definir_meta(self.CHAVE_PERGUNTAS, self.VERSAO_PERGUNTAS)

    def _ensino_explicito(self, mensagem: str) -> dict[str, Any] | None:
        """
        Reconhece frases de ensino e grava o conhecimento. Com marca de segredo
        ("aprenda em segredo que…", "segredo: …", 2.20), o conteúdo vai para o
        cofre; com o cofre fechado, nada é gravado e a resposta pede o cofre.
        """
        sem_marca = memoria_chat.tirar_marca_segredo(mensagem)
        self._ensino_sensivel = sem_marca is not None
        try:
            return self._ensino_explicito_sem_cofre(sem_marca or mensagem)
        except ErroCofre:
            self._precisa_cofre = "abrir" if self.cofre.existe else "criar"
            return {"cofre": self._precisa_cofre}
        finally:
            self._ensino_sensivel = False

    def _guardar_segredo(self, valor: str) -> None:
        """O valor digitado de um segredo: mascarado em tudo o que fica gravado."""
        if len(valor.strip(" .!")) >= 3:
            self._segredos.add(valor.strip(" .!"))

    def _guardar_segredo_digitado(self, original: str, valor: str) -> None:
        """
        O mesmo, quando `valor` foi lido da frase por extenso (2.31): esconde também o fim do que
        foi DIGITADO. Uma abreviação nunca tem mais palavras que a forma inteira, então nada escapa.
        """
        self._guardar_segredo(valor)
        palavras = list(re.finditer(r"\S+", original))
        if palavras:
            self._guardar_segredo(original[palavras[-min(len(valor.split()), len(palavras))].start():])

    def _ensino_explicito_sem_cofre(self, mensagem: str) -> dict[str, Any] | None:
        sensivel = self._ensino_sensivel
        m = PADRAO_PAR.match(mensagem)
        if m:
            if sensivel:
                self._guardar_segredo(m["r"])
            c = self.ensinar(m["r"], pergunta=m["p"], origem="chat", sensivel=sensivel)
            return {"conhecimento": c, "formato": "pergunta/resposta"}

        # 2.20: "a senha do wifi mudou, agora é casa456": corrige o fato.
        mudou = memoria_chat.frase_mudou(mensagem)
        if mudou:
            sujeito, verbo, valor = mudou
            return self._substituir_fato(sujeito, f"{_capitalizar(sujeito)} {verbo} {valor}.", valor)

        # 2.6: quando a pessoa diz que MUDOU ("a partir de agora…") ou (2.20)
        # que estava errado ("na verdade…", "corrigindo:"), o fato novo
        # substitui o antigo. Antes da 2.20 isso só valia com o addon de
        # compreensão; agora o núcleo reconhece esses começos sozinho.
        normal = normalizar(mensagem)
        mudanca = normal.startswith(_MUDANCA)
        corrige = memoria_chat.tirar_prefixo_correcao(mensagem)
        if corrige and not PADRAO_FATO.match(corrige) and not PADRAO_NOTA.match(corrige):
            corrige = f"anote que {corrige}"
        # Outros jeitos de começar um ensino, vindos do addon de compreensão
        # ("anota aí…"). Viram a forma padrão ("anote que…").
        resto = self.compreensao.resto_ensino(mensagem) if self.compreensao.ativa else None
        if resto:
            mensagem = f"anote que {resto}"
        elif corrige:
            mensagem = corrige

        m = PADRAO_FATO.match(mensagem)
        if m:
            sujeito = m["p"].strip()
            conteudo = f"{_capitalizar(sujeito)} {m['v'].lower()} {m['r'].strip()}."
            # Sem dizer que mudou, os dois convivem ("o carro é azul" e "o
            # carro é um Passat" são verdades juntas).
            if mudanca:
                return self._substituir_fato(sujeito, conteudo, m["r"])
            if corrige and not normal.startswith(_MUDANCA):
                # "na verdade…" só CORRIGE: precisa existir o fato antigo.
                # Sem ele, "na verdade eu queria saber qual é…" viraria fato.
                if not self._mesmo_fato(sujeito):
                    return None
                return self._substituir_fato(sujeito, conteudo, m["r"])
            if sensivel:
                self._guardar_segredo(m["r"])
            c = self.ensinar(conteudo, pergunta=sujeito, origem="chat", sensivel=sensivel)
            return {"conhecimento": c, "formato": "fato", "substituiu": None}
        if corrige and not resto:
            return None   # "na verdade, não sei" não é ensino

        m = PADRAO_NOTA.match(mensagem)
        if m and len(m["n"].split()) >= 2:
            if sensivel:   # uma nota no cofre não teria por onde ser achada
                self._guardar_segredo(m["n"])
                return {"aviso": "Para guardar no cofre, ensine no formato `aprenda em segredo que X é Y` "
                                 "(ex.: *a senha do banco é …*): a pergunta fica de fora do cofre, para eu achar."}
            c = self.ensinar(_capitalizar(m["n"].strip()), tipo="nota", origem="chat")
            return {"conhecimento": c, "formato": "nota"}
        return None

    def _mesmo_fato(self, pergunta: str) -> dict[str, Any] | None:
        """
        Conhecimento do DONO com a mesma pergunta (mesmas palavras de conteúdo,
        sem contar artigos, acentos e plural): "a senha do wifi" = "senha do
        wifi". Conhecimentos de addons nunca são substituídos pelo chat.
        """
        chave = self.linguagem.processar(pergunta, corrigir=False).radicais
        if not chave:
            return None
        for c in self.banco.todos_conhecimentos():
            if not c.get("addon_id") and c.get("pergunta") and \
                    self.linguagem.processar(c["pergunta"], corrigir=False).radicais == chave:
                return c
        return None

    def _substituir_fato(self, sujeito: str, conteudo: str, valor: str) -> dict[str, Any]:
        """
        Grava o fato no lugar do antigo de mesma pergunta (vale o mais recente).
        O que estava no cofre continua no cofre (2.20).
        """
        antigo = self._mesmo_fato(sujeito)
        sensivel = self._ensino_sensivel or bool(antigo and protegido(antigo["conteudo"]))
        if sensivel:
            self._guardar_segredo(valor)
        anterior = self._visivel(antigo) if antigo else None
        c = self.ensinar(conteudo, pergunta=sujeito, origem="chat",
                         id=antigo["id"] if antigo else None, sensivel=sensivel)
        return {"conhecimento": c, "formato": "fato", "substituiu": anterior, "novo": antigo is None}
