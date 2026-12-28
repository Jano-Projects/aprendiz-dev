"""
A etapa de busca do pipeline e as regras em volta dela: assunto declarado,
folgas, prioridades (ferramenta, dono), palavras fortes e o assunto da
conversa (2.22).

É uma parte da classe Assistente (core/assistente.py), separada para cada
arquivo tratar de um assunto. Os métodos usam self como se estivessem lá.
"""

from __future__ import annotations

import math
from typing import Any
from aprendiz.algoritmos import BUSCAS, RESPOSTAS
from aprendiz.algoritmos.base import Candidato
from aprendiz.algoritmos.resposta.trabalhada import resumo
from aprendiz.memoria.banco import lista_json, teia_de
from aprendiz.linguagem.normalizador import normalizar
from aprendiz.linguagem.stemmer import radical, singular
from aprendiz.core.comum import (
    COBERTURA, Etapas, FOLGA_ASSUNTO, FOLGA_MELHOR_ASSUNTO, PALAVRAS_COMUNS_ASSUNTO, PALAVRA_FORTE,
    _SEM_ASSUNTO, _capitalizar, _parecida,
)


class BuscaMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    def _assunto_da_conversa(self, contexto: dict[str, Any]) -> dict[str, Any] | None:
        """
        De que tratou a resposta anterior da conversa (2.22): o addon e as
        palavras do assunto declarado do conhecimento que a respondeu. Serve
        só de desempate na busca (veja _seguir_a_conversa). Nada quando a
        resposta anterior não veio de um conhecimento (social, não sei...).
        """
        meta = (contexto.get("resposta") or {}).get("meta") or {}
        fontes = meta.get("fontes") or []
        if meta.get("tipo") in (None, "desconhecido", "incerto", "social") or not fontes:
            return None
        doc = self.banco.obter_conhecimento(fontes[0].get("id") or "")
        if not doc:
            return None
        return {"id": doc["id"], "addon_id": doc.get("addon_id") or None,
                "palavras": self._palavras_de_assunto(doc), "titulo": self._titulo(doc)}

    def _palavras_de_assunto(self, doc: dict) -> set[str]:
        return {p for p in self._assunto_declarado(doc) if len(p) >= 4 and p not in _SEM_ASSUNTO}

    def _segue_a_conversa(self, doc: dict) -> bool:
        """Mesmo addon da resposta anterior, ou (o que o dono ensinou) alguma palavra do assunto em comum."""
        anterior = self._assunto_anterior
        if not anterior or doc.get("id") == anterior["id"]:
            return False
        if anterior["addon_id"]:
            # Mesmo addon, ou da mesma família: "C 1 · Básico" e "C 2 · Intermediário"
            # têm a mesma marca ("c"); veja _marcas_dos_addons.
            marcas = self._marcas_dos_addons()
            return doc.get("addon_id") == anterior["addon_id"] or bool(
                marcas.get(doc.get("addon_id") or "", set()) & marcas.get(anterior["addon_id"], set()))
        return not doc.get("addon_id") and bool(self._palavras_de_assunto(doc) & anterior["palavras"])

    def _marcas_dos_addons(self) -> dict[str, set[str]]:
        """
        A "marca" de cada addon (2.22): palavras que estão em pelo menos metade
        das perguntas dele e em menos de um quarto das perguntas da base toda.
        No addon de C, "c"; no de Python, "python". É o que a pessoa escreve
        quando quer dizer de qual assunto fala. Palavras vazias (stopwords e
        as de pergunta, como "como" e "em") ficam de fora. Refeito quando a
        base muda.
        """
        if getattr(self, "_marcas_versao", None) != self.banco.versao_conhecimento:
            por_addon: dict[str, list[set[str]]] = {}
            geral: dict[str, int] = {}
            total = 0
            for doc in self.banco.conhecimentos_ativos():
                palavras = set(normalizar(doc.get("pergunta") or "").split())
                total += 1
                for p in palavras:
                    geral[p] = geral.get(p, 0) + 1
                if doc.get("addon_id"):
                    por_addon.setdefault(doc["addon_id"], []).append(palavras)
            marcas: dict[str, set[str]] = {}
            # "como", "em", "e" estão em quase toda pergunta e não dizem assunto
            vazias = set(self.banco.lista_stopwords()) | _SEM_ASSUNTO
            for addon, perguntas in por_addon.items():
                if len(perguntas) < 3:
                    continue
                conta: dict[str, int] = {}
                for palavras in perguntas:
                    for p in palavras:
                        conta[p] = conta.get(p, 0) + 1
                marcas[addon] = {p for p, n in conta.items()
                                 if n >= len(perguntas) / 2 and geral[p] < total / 4
                                 and p not in vazias and not p.isdigit()}
            self._marcas, self._marcas_versao = marcas, self.banco.versao_conhecimento
        return self._marcas

    def _nomeia_o_assunto(self, consulta, doc: dict) -> bool:
        """A pergunta traz a marca do addon do conhecimento ("... em c", "... no sql")."""
        palavras = set(consulta.tokens) | set(normalizar(consulta.original).split())
        return bool(palavras & self._marcas_dos_addons().get(doc.get("addon_id") or "", set()))

    def _seguir_a_conversa(self, consulta, aceitos: list, bate: dict[str, float]) -> None:
        """
        Desempate pelo assunto da conversa (2.22). Até a 2.21, cada pergunta
        era buscada sozinha: depois de "como criar uma lista em python",
        "como declarar uma variável?" caía no fragmento de C, que tem
        "declarar" na pergunta. Agora, quando o 1º lugar NÃO segue o assunto
        da resposta anterior e outro aceito segue (passou do limiar e cobre
        palavras da pergunta), este passa à frente, desde que a pergunta não
        nomeie o assunto do 1º lugar ("... em c" troca de assunto de
        propósito) nem declare exatamente outro conhecimento (pergunta ou
        variação idêntica). Mexe em `aceitos` no lugar.
        """
        if not self._assunto_anterior or len(aceitos) < 2:
            return
        topo = aceitos[0]
        if self._segue_a_conversa(topo.conhecimento) or self._mesmas_palavras(consulta, topo) \
                or topo.detalhes.get("verbete") == "palavra exata":
            return
        if self._nomeia_o_assunto(consulta, topo.conhecimento):
            return   # a pessoa nomeou o assunto do 1º lugar: mudou de assunto
        for i, c in enumerate(aceitos[1:4], start=1):
            if self._segue_a_conversa(c.conhecimento) and bate.get(c.id, 0) > 0:
                c.detalhes["conversa"] = f"segue o assunto de: {self._assunto_anterior['titulo']}"
                aceitos.insert(0, aceitos.pop(i))
                return

    def buscar(self, consulta, busca: str, limite: int = 5) -> tuple[list, list, float]:
        """
        Etapa de busca do pipeline, separada para ser reaproveitada (a
        recomendação de algoritmo dos addons usa este mesmo caminho).
        Devolve (candidatos, aceitos, limiar), com os aceitos já ordenados.
        """
        # Parâmetros em vigor (dono > addon ativo > padrão; ver aplicativo/configuracoes.py)
        config = self.configuracoes.efetivas()
        self.contexto.limiares = {nome: config[f"limiar.{nome}"]["valor"]
                                  for nome in BUSCAS if f"limiar.{nome}" in config}
        margem_dono = config["prioridade_dono.margem"]["valor"]

        limiar = self.contexto.limiar(busca)
        candidatos = self._filtrar_verbetes(
            consulta, BUSCAS[busca].buscar(consulta, self.contexto, limite=limite))
        # Na Calculadora, o addon do JasperLivre não responde, a não ser que a pessoa o cite (2.24).
        candidatos = [c for c in candidatos if not self._de_outra_ferramenta(c.conhecimento, consulta)]
        # Assunto declarado (2.0): quantas palavras informativas da pergunta
        # estão no que o conhecimento DECLARA tratar (pergunta, variações, A:).
        # É evidência mais forte do que a palavra solta no texto, então:
        #   • aceita um pouco abaixo do limiar quem bate no assunto
        #     ("jogar fora os pedidos cancelados" → apagar: "pedidos
        #     cancelados" é só o exemplo, a ação é que é o assunto);
        #   • entre os aceitos, quem bate em mais palavras do assunto vem antes
        #     ("adicionar um pedido NOVO" → inserir, e não ALTER TABLE).
        #   • o que bate MAIS que todos no assunto ganha folga extra ("menor
        #     caminho entre duas cidades" → Dijkstra, mesmo com nota baixa).
        por_palavra = {c.id: self._bate_por_palavra(consulta, c.conhecimento) for c in candidatos}
        bate = {cid: sum(v.values()) for cid, v in por_palavra.items()}
        maior = max(bate.values(), default=0)
        unico = sum(1 for v in bate.values() if v == maior) == 1
        # Folga exige evidência (2.3.1): DUAS palavras no assunto ("menor" +
        # "caminho" → Dijkstra) ou UMA forte, rara entre os títulos e na
        # pergunta do conhecimento ("disco" → espaço livre no disco). Uma só
        # palavra de contexto não basta: em "listar as variações da palavra
        # aldeia em português", casar só "português" (que está em vários
        # títulos) não torna "devo programar em português ou inglês" resposta.
        def forte(c) -> bool:
            valores = por_palavra[c.id].values()
            return len(valores) >= 2 or max(valores, default=0) >= PALAVRA_FORTE

        # O limiar que o DONO definiu é respeitado à risca (modo estrito).
        dono_definiu = config.get(f"limiar.{busca}", {}).get("origem") == "dono"

        # Busca aprendida (2.4, Calibrado): os sinais do assunto já entram na
        # conta dela com o peso que o treino mediu; as folgas fixas não valem.
        aprendido = getattr(BUSCAS[busca], "aprendido", False)

        def folga(c) -> float:
            if aprendido or not bate[c.id] or dono_definiu or not forte(c):
                return 1.0
            return FOLGA_MELHOR_ASSUNTO if unico and bate[c.id] == maior else FOLGA_ASSUNTO

        aceitos = [c for c in candidatos
                   if (c.confianca >= folga(c) * limiar and self._cobre_palavra_forte(consulta, c))
                   # A mesma pergunta que o dono ensinou não depende da nota (2.31).
                   or (consulta.conteudo and not dono_definiu and not c.conhecimento.get("addon_id")
                       and self._mesmas_palavras(consulta, c))]
        # Quem declarou exatamente esta pergunta (pergunta ou variação) vem antes
        # de tudo: "o que é c?" é a variação do fragmento sobre a linguagem C.
        exata = {c.id: self._mesmas_palavras(consulta, c) for c in aceitos}
        # Empate numa definição ("o que é c?"): vale o fragmento que define
        # ("o que é a linguagem c"), e não o que só usa o assunto (laço for em c).
        def define(c) -> bool:
            return bool(self._assunto_definicao) and normalizar(
                c.conhecimento.get("pergunta") or "").startswith(("o que e ", "o que sao "))
        if not aprendido:
            aceitos.sort(key=lambda c: (not exata[c.id], -bate[c.id], not define(c)))
        # Assunto exato (2.23): a pergunta traz por inteiro um assunto declarado
        # (linha A:) de um conhecimento que o 1º lugar não cobre ("meu python está
        # lento" → "python lento", e não "o que é python").
        if aprendido:
            self._preferir_assunto_exato(consulta, candidatos, aceitos, bate)
        # Assunto da conversa (2.22): desempate a favor de quem segue a resposta
        # anterior. Antes das prioridades da ferramenta e do dono, que continuam valendo.
        self._seguir_a_conversa(consulta, aceitos, bate)
        # Prioridade do dono: se o melhor resultado veio de um addon, mas há
        # algo ensinado pelo dono quase tão relevante (por padrão, até 10%
        # abaixo), vale o do dono. A margem existe porque respostas mais longas
        # pontuam um pouco menos em alguns algoritmos, mesmo respondendo a
        # mesma coisa. Ajustável em Configurações (prioridade_dono.margem).
        # Um verbete exato (dicionário) só perde para algo do dono que também
        # seja exatamente aquela palavra; senão, "nha" (Cabo Verde) seria
        # trocado por "senha do wifi", que o Fuzzy acha parecido.
        topo_verbete = bool(aceitos) and aceitos[0].detalhes.get("verbete") == "palavra exata"
        # Modo ferramenta (2.13): se o melhor veio de OUTRO addon, mas o addon da
        # ferramenta tem uma resposta aceita que cobre o assunto da pergunta tão
        # bem quanto ela (mesma pergunta exata, mesmas palavras do assunto), vale
        # a do addon da ferramenta: dentro da calculadora, "o que é o cst?" é a
        # pergunta de quem está na calculadora. Não se compara a confiança, que
        # nas buscas por posição cai só por estar em segundo. O que o dono
        # ensinou continua acima de tudo (logo abaixo).
        prioritario = getattr(self, "_addon_prioritario", None)
        if prioritario and aceitos and aceitos[0].conhecimento.get("addon_id") not in (None, "", prioritario) \
                and not topo_verbete:
            topo = aceitos[0]
            exato_topo = self._mesmas_palavras(consulta, topo)
            for i, c in enumerate(aceitos):
                if c.conhecimento.get("addon_id") == prioritario and bate[c.id] >= bate[topo.id] \
                        and (self._mesmas_palavras(consulta, c) or not exato_topo):
                    aceitos.insert(0, aceitos.pop(i))
                    break
        if aceitos and aceitos[0].conhecimento.get("addon_id"):
            for i, c in enumerate(aceitos):
                if (not c.conhecimento.get("addon_id")
                        and c.confianca >= margem_dono * aceitos[0].confianca
                        and (not topo_verbete or self._mesmas_palavras(consulta, c))):
                    aceitos.insert(0, aceitos.pop(i))
                    break
        self._revelar(candidatos)   # aceitos são os mesmos objetos
        return candidatos, aceitos, limiar

    # A Calibrada dá uma confiança de verdade (probabilidade); acima disto, o 1º
    # lugar está seguro o bastante para não ser trocado pelo assunto exato.
    CONFIANCA_SEGURA = 0.75

    @staticmethod
    def _chave(palavra: str) -> str:
        """Como comparar palavras no assunto exato: pelo radical quando ele tem 4
        letras ou mais ("salvo" = "salvar"); senão, a palavra inteira, porque
        radicais curtos se confundem ("como" e "comando" viram "com")."""
        r = radical(palavra)
        return r if len(r) >= 4 else palavra

    def _indice_de_assuntos(self) -> list[tuple[tuple[str, ...], str, str]]:
        """
        Os assuntos declarados (linhas A: dos addons) com duas palavras ou mais
        que dizem algo, na ordem: (chaves das palavras, id do conhecimento,
        assunto). "python lento" vira ("python", "lent"). Refeito quando a
        base muda.
        """
        if getattr(self, "_assuntos_versao", None) != self.banco.versao_conhecimento:
            vazias = set(self.banco.lista_stopwords()) | _SEM_ASSUNTO
            indice = []
            for doc in self.banco.conhecimentos_ativos():
                for assunto in (teia_de(doc) or {}).get("assuntos") or []:
                    chaves = tuple(dict.fromkeys(self._chave(p) for p in normalizar(assunto).split()
                                                 if p not in vazias and len(p) >= 2))
                    if len(chaves) >= 2:
                        indice.append((chaves, doc["id"], assunto))
            self._assuntos, self._assuntos_versao = indice, self.banco.versao_conhecimento
        return self._assuntos

    @staticmethod
    def _em_ordem(chaves: tuple[str, ...], frase: list[str]) -> bool:
        """As chaves aparecem na frase nessa ordem (com outras palavras no meio)."""
        i = 0
        for k in frase:
            if i < len(chaves) and k == chaves[i]:
                i += 1
        return i == len(chaves)

    def _preferir_assunto_exato(self, consulta, candidatos: list, aceitos: list,
                                bate: dict[str, float]) -> None:
        """
        Assunto exato (2.23, só na Calibrada). Os addons declaram em A: como as
        pessoas chamam um assunto ("python lento", "salvar versão", "programa
        para escrever código"). Quando as palavras de um desses assuntos estão
        na pergunta, na mesma ordem, ela fala dele, mesmo que a busca, palavra
        por palavra, prefira outro: em "meu python está lento", "python" puxa
        "o que é python", mas a pessoa quer deixar o Python mais rápido.
        A troca só acontece se:
          • o 1º lugar não está seguro (confiança abaixo de CONFIANCA_SEGURA),
            não declarou a pergunta exata, não é um verbete, não tem essas
            palavras na pergunta dele e não casou ele mesmo um assunto do
            mesmo tamanho;
          • um só conhecimento tem o assunto mais longo que casou (num empate,
            vale o de palavras mais raras entre os assuntos; se ainda empatar,
            nada muda: a pergunta é ambígua).
        Entra mesmo sem ter passado do limiar: casar o assunto inteiro já é o
        sinal. Mexe em `aceitos` (e em `candidatos`) no lugar.
        """
        if aceitos:
            topo = aceitos[0]
            if topo.confianca >= self.CONFIANCA_SEGURA or self._mesmas_palavras(consulta, topo) \
                    or topo.detalhes.get("verbete") == "palavra exata":
                return
        # As palavras da PESSOA: uma reescrita (padrão de frase, sinônimos) pode tirar
        # ou trocar palavras ("campo vazio..." vira "vazio ... nulo") e casar outro assunto.
        texto = getattr(self, "_mensagem_atual", None) or consulta.original
        frase = [self._chave(p) for p in normalizar(texto).split()]
        casados: dict[str, tuple[int, str, tuple[str, ...]]] = {}
        for chaves, id_, assunto in self._indice_de_assuntos():
            if len(chaves) > casados.get(id_, (0,))[0] and set(chaves) <= set(frase) \
                    and self._em_ordem(chaves, frase):
                casados[id_] = (len(chaves), assunto, chaves)
        if not casados:
            return
        maior = max(n for n, _, _ in casados.values())
        if aceitos and casados.get(aceitos[0].id, (0,))[0] >= maior:
            return   # o 1º lugar também declara um assunto desse tamanho na pergunta ("campo vazio")
        melhores = [i for i, (n, _, _) in casados.items() if n == maior]
        if len(melhores) > 1:
            # Empate ("dados repetidos" na normalização, "dados de duas tabelas" no
            # JOIN): vale o assunto de palavras mais raras entre os assuntos
            # declarados ("repetidos" diz mais que "tabelas", que está em muitos).
            frequencia: dict[str, int] = {}
            for ch, _, _ in self._indice_de_assuntos():
                for k in ch:
                    frequencia[k] = frequencia.get(k, 0) + 1
            pontos = {i: round(sum(1 / frequencia[k] for k in casados[i][2]), 6) for i in melhores}
            melhores = [i for i in melhores if pontos[i] == max(pontos.values())]
        if len(melhores) != 1:
            return
        id_ = melhores[0]
        _, assunto, chaves = casados[id_]
        if aceitos:
            topo = aceitos[0]
            if topo.id == id_:
                return
            propria = {self._chave(p) for p in normalizar(" ".join(
                [topo.conhecimento.get("pergunta") or "", *lista_json(topo.conhecimento, "variacoes")])).split()}
            if set(chaves) <= propria:
                return   # a pergunta do 1º lugar já fala disso ("acordo ortográfico")
        escolhido = next((c for c in candidatos if c.id == id_), None)
        if escolhido is None:
            doc = self.banco.obter_conhecimento(id_)
            if not doc:
                return
            escolhido = Candidato(conhecimento=doc, pontuacao=0.0,
                                  confianca=aceitos[0].confianca if aceitos else 0.0)
            candidatos.append(escolhido)
            bate[id_] = self._bate_no_assunto(consulta, doc)
        escolhido.detalhes["assunto exato"] = assunto
        if escolhido in aceitos:
            aceitos.remove(escolhido)
        aceitos.insert(0, escolhido)

    def _filtrar_verbetes(self, consulta, candidatos: list) -> list:
        """
        Verbetes (entradas de dicionário, vindas de addons) seguem uma regra
        própria: só valem quando a pergunta, sem as stopwords, é EXATAMENTE a
        palavra do verbete. Assim:

            "bué" · "o que significa bué?" · "qual o significado de bué" → responde
            "tem bué de gente na festa"                                 → ignora

        ("significa", "significado"… viram stopwords pelo próprio addon.)
        Um verbete exato ganha confiança 1 e vai para o topo; os outros são
        descartados, para não "sequestrar" perguntas sobre outros assuntos.
        """
        exatos, outros = [], []
        for c in candidatos:
            if c.conhecimento.get("tipo") != "verbete":
                outros.append(c)
                continue
            if self._mesmas_palavras(consulta, c):
                c.confianca = 1.0
                c.detalhes = {**c.detalhes, "verbete": "palavra exata"}
                exatos.append(c)
        return exatos + outros

    def _explicar_mais_fundo(self, meta: dict, mensagem: str,
                             etapas: Etapas) -> tuple[str, str, list] | None:
        """O próximo nível de explicação da resposta anterior, pela teia. None se não houver."""
        doc = self.banco.obter_conhecimento(meta["fontes"][0]["id"])
        if not doc or not teia_de(doc):
            return None
        consulta = self.linguagem.processar(meta.get("pergunta") or doc.get("pergunta") or "")
        self.contexto.caminho = self.teia.percorrer(doc, consulta.radicais)
        algoritmo = (meta.get("explicacao") or {}).get("algoritmo_resposta")
        if algoritmo != "trabalhada":
            gerada = RESPOSTAS["trabalhada"].responder(
                consulta, [Candidato(doc, 1.0, 1.0)], self.contexto)
            etapas.marcar("Diálogo · explicar os porquês", {"partida": teia_de(doc)["ref"]})
            return ("Vou explicar o porquê.\n\n" + gerada.texto, "conhecimento",
                    [self._fonte(doc)])
        # Já tinha os porquês: a base de cada conceito que apareceu.
        base, fontes = [], []
        for passo in self.contexto.caminho.usados if self.contexto.caminho else []:
            alvo = passo.para
            if alvo is None or alvo["id"] in {f["id"] for f in fontes}:
                continue
            # O resumo do conceito; se ele começa direto num exemplo de código,
            # vale o próprio porquê que levou até ele.
            trecho = resumo(alvo["conteudo"]) or _capitalizar(passo.texto)
            if trecho:
                base.append(f"- **{_capitalizar(alvo.get('pergunta') or '')}**: {trecho}")
                fontes.append(self._fonte(alvo))
        if not base:
            return None
        etapas.marcar("Diálogo · explicar a base", {"conceitos": len(base)})
        return ("Vou pela base. A explicação se apoia nestes conceitos:\n\n" + "\n".join(base)
                + "\n\nQuer que eu explique algum deles?"), "conhecimento", fontes

    def _sinais_assunto(self, consulta, doc: dict) -> dict[str, float]:
        """
        Os sinais do assunto declarado para a busca Calibrada (2.4): as mesmas
        medidas que as regras fixas usam, como números para o modelo pesar.
        """
        por_palavra = self._bate_por_palavra(consulta, doc)
        candidato = Candidato(doc, 0.0, 0.0)
        define = bool(self._assunto_definicao) and normalizar(
            doc.get("pergunta") or "").startswith(("o que e ", "o que sao "))
        return {
            "assunto": math.log1p(sum(por_palavra.values())),
            "palavras_assunto": min(len(por_palavra), 4) / 4,
            "palavra_forte": float(max(por_palavra.values(), default=0) >= PALAVRA_FORTE),
            "cobre_assunto": float(self._cobre_palavra_forte(consulta, candidato)),
            "pergunta_exata": float(self._mesmas_palavras(consulta, candidato)),
            "define": float(define),
        }

    def _informativas(self, consulta) -> list[str]:
        """Palavras que dizem o assunto: 4 letras ou mais e, com vetores, fora das mais comuns."""
        lexico = self.linguagem.lexico
        return [t for t in consulta.conteudo if len(t) >= 4 and not (
            lexico.tem_vetores and lexico.frequente(t, PALAVRAS_COMUNS_ASSUNTO))]

    def _assunto_declarado(self, doc: dict) -> set[str]:
        teia = teia_de(doc) or {}
        return set(normalizar(" ".join([doc.get("pergunta") or "", *lista_json(doc, "variacoes"),
                                        *(teia.get("assuntos") or [])])).split())

    def _bate_no_assunto(self, consulta, doc: dict) -> float:
        return sum(self._bate_por_palavra(consulta, doc).values())

    def _bate_por_palavra(self, consulta, doc: dict) -> dict[str, float]:
        """
        Quanto a pergunta bate no assunto declarado do conhecimento: cada palavra
        informativa vale 2 se está na PERGUNTA dele (ou nas variações) e 1 se
        está só nos assuntos relacionados (A:). "Por que usar chave
        estrangeira?" é sobre o fragmento cuja pergunta é chave estrangeira, e
        não sobre o JOIN, que só a cita entre os assuntos.
        """
        propria = set(normalizar(" ".join([doc.get("pergunta") or "",
                                           *lista_json(doc, "variacoes")])).split())
        titulo = self._assunto_declarado(doc)
        raras = self._raridade_nos_titulos()
        informativas = set(self._informativas(consulta))
        # Palavras comuns ("começa", "zero") ainda dizem algo: valem metade.
        por_palavra: dict[str, float] = {}
        for t in dict.fromkeys(consulta.conteudo):
            if len(t) < 3 or t.isdigit():
                continue
            if len(t) == 3:
                # Sigla curta ("exe", "cte", "api"): só vale igual, sem folga.
                peso = 2 if t in propria else 1 if t in titulo else 0
            else:
                tol = self._tolera(t)  # "seta" existe: não é "set" mal digitado
                peso = (2 if self._parecida(t, propria, tol) else
                        1 if self._parecida(t, titulo, tol) else 0)
            if peso:
                # Cobrir mais palavras da pergunta também conta (COBERTURA).
                por_palavra[t] = (peso * raras.get(t, 1.0) * (1.0 if t in informativas else 0.5)
                                  + COBERTURA)
        return por_palavra

    def _raridade_nos_titulos(self) -> dict[str, float]:
        """
        Peso de cada palavra pela raridade entre as PERGUNTAS da base: "banco" e
        "dados" estão na pergunta de dezenas de fragmentos e quase não
        distinguem um do outro; "estrangeira" está em poucos. Peso = 1 / (1 +
        log2 do número de perguntas que têm a palavra). Refeito quando a base muda.
        """
        if self._raras_versao != self.banco.versao_conhecimento:
            contagem: dict[str, int] = {}
            for doc in self.banco.conhecimentos_ativos():
                texto = " ".join([doc.get("pergunta") or "", *lista_json(doc, "variacoes")])
                for p in set(normalizar(texto).split()):
                    contagem[p] = contagem.get(p, 0) + 1
            self._raras = {p: 1 / (1 + math.log2(n)) for p, n in contagem.items()}
            self._raras_versao = self.banco.versao_conhecimento
        return self._raras

    def _cobre_palavra_forte(self, consulta, candidato) -> bool:
        """
        A resposta precisa falar do ASSUNTO da pergunta: ter alguma palavra
        INFORMATIVA dela. Sem isto, "o que é um ponteiro em C?" era respondido
        com SQL por causa do apelido de tabela "c" (ou do radical "pont", que
        também é de "ponto"), e "como fazer bolo de cenoura" casava pelo "fazer".

        Palavra informativa: 4 letras ou mais e, com o addon de vetores, fora
        das palavras mais comuns da língua ("fazer", "coisa", "quero"). Ela está
        coberta se aparece na resposta com folga para flexão ("índices" →
        "índice": o começo da palavra) ou para erro de digitação ("lefet" →
        "left": semelhança de 85% ou mais; "where" e "while" ficam de fora).

        Pergunta de DEFINIÇÃO ("o que é um ponteiro?"): o assunto precisa
        estar no que o conhecimento declara tratar (pergunta, variações, A:).
        Um texto sobre passagem por referência que cita ponteiros não é a
        definição de ponteiro.

        Sem palavra informativa ("o que é c?", "o que e nul"), as palavras
        curtas valem se forem o ASSUNTO declarado do conhecimento (pergunta,
        variações, assuntos A:), e não uma letra perdida no meio do texto.
        """
        doc = candidato.conhecimento
        if not consulta.conteudo:
            return True
        titulo = self._assunto_declarado(doc)
        informativas = self._informativas(consulta)
        if not informativas:
            curtas = [t for t in consulta.conteudo if len(t) >= 3]
            return bool(set(consulta.conteudo) & titulo) or any(
                self._parecida(t, titulo) for t in curtas)
        if self._assunto_definicao:
            alvo = [t for t in informativas if t in self._assunto_definicao]
            if alvo and not any(self._parecida(t, titulo) for t in alvo):
                return False
        if any(self._parecida(t, titulo, self._tolera(t)) for t in informativas):
            return True
        # Palavra de 3 letras que É o assunto declarado ("pão" → "pães da
        # padaria", "mão", "cão"): conta como as informativas (2.5.1).
        singulares = {singular(p) for p in titulo}
        if any(singular(t) in singulares for t in consulta.conteudo if len(t) == 3):
            return True
        # Fragmento com teia DECLARA o que trata: se a pergunta não bate nesse
        # assunto, citar a palavra no meio do texto não basta ("qual a capital
        # da França?" não é respondida por um tutorial que usa a frase de exemplo).
        if teia_de(doc):
            return False
        # Nenhuma palavra da pergunta no assunto declarado: aí o texto precisa
        # ter TODAS elas. "Como fazer bolo de cenoura" não é respondido por um
        # texto sobre algoritmos que usa um bolo como exemplo (sem cenoura).
        palavras = set(normalizar(doc.get("conteudo") or "").split())

        def flexao(t: str) -> bool:
            # "levo" e "levar": mesmo radical e tamanho parecido. O tamanho evita
            # que "ponteiro" e "ponto" (radical "pont") passem por flexão.
            r = radical(t)
            lexico = self.linguagem.lexico
            return any(abs(len(p) - len(t)) <= 2 and radical(p) == r
                       and not lexico.sem_relacao(t, p)
                       for p in palavras if p[:2] == t[:2])

        return all(self._parecida(t, palavras, self._tolera(t)) or flexao(t) for t in informativas)

    def _parecida(self, palavra: str, palavras: set[str], digitacao: bool = True) -> bool:
        """_parecida() com o léxico ativo: barra falsas flexões ("indicar" ≠ "índice")."""
        return _parecida(palavra, palavras, digitacao, self.linguagem.lexico)

    def _tolera(self, palavra: str) -> bool:
        """Erro de digitação só se a palavra não existe: "copa" não é "cópia" errada."""
        return not self.linguagem.lexico.conhece(palavra)

    def _dono_ensinou_exatamente(self, consulta) -> bool:
        """O dono ensinou uma pergunta com exatamente estas palavras?"""
        _, aceitos, _ = self.buscar(consulta, "bm25", limite=3)
        return any(not c.conhecimento.get("addon_id") and self._mesmas_palavras(consulta, c)
                   for c in aceitos)

    def _mesmas_palavras(self, consulta, candidato) -> bool:
        """
        A pergunta (sem stopwords) tem exatamente as palavras da 'pergunta' do
        conhecimento, ou de uma das suas variações ("busão", "buzão")?
        """
        doc = candidato.conhecimento
        desejado = set(consulta.radicais)
        for forma in [doc.get("pergunta") or ""] + lista_json(doc, "variacoes"):
            termos = set(self.linguagem.processar(forma, corrigir=False).radicais)
            if termos and termos == desejado:
                return True
        return False
