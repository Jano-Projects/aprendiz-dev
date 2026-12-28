"""
Raciocínio (2.24): responder uma pergunta complexa com uma resposta só.

É uma parte da classe Assistente (core/assistente.py), separada para cada
arquivo tratar de um assunto. Os métodos usam self como se estivessem lá.

O caminho, depois da leitura (capacidades/raciocinio.py):

    1. BUSCAR cada parte sozinha e junto com o resto da mensagem: "o que eu
       faço?" só tem sentido com o erro que veio antes.
    2. APLICAR as regras dos addons que valem para o caso contado.
    3. MONTAR: o que se entendeu do caso, a conclusão para ele, cada parte
       com a resposta breve, o que fazer na ferramenta e, por fim, o que
       ficou sem resposta, dito com todas as letras.

Como na resposta trabalhada, nada é inventado: cada frase vem de um addon
ou do que o dono ensinou. O trabalho é escolher, ligar e ordenar.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from rapidfuzz import fuzz

from aprendiz.capacidades import raciocinio
from aprendiz.capacidades.raciocinio import Leitura, Trecho
from aprendiz.core.comum import Etapas, _capitalizar
from aprendiz.capacidades.ponte import Pedido as PedidoPonte
from aprendiz.core.proximidade import Proximidade
from aprendiz.linguagem.normalizador import normalizar
from aprendiz.memoria.banco import teia_de

PESO_BUSCA = 0.45        # a busca de sempre soma: quando as duas contas concordam, há mais segurança
DIZ_TUDO = 2.7           # quantas palavras bem raras no addon fazem uma parte se explicar sozinha
DIZ_SOZINHA = 0.5        # a partir daqui a parte tem assunto próprio...
PROPRIA = 0.5            # ...e precisa desta nota sozinha para ser respondida
CONHECE = 0.3            # fração do assunto da parte que algum conhecimento precisa ter
CONTINUA = 0.6           # "e até quando ele existe?" diz menos do que parece
PESO_ANTERIOR = 0.25     # e tende à mesma resposta da parte anterior
PESO_REGRA = 0.2         # o conhecimento cuja regra vale para o caso vem um pouco antes
PESO_CITADO = 0.3        # e o que declara um dado dito na mensagem, quando a parte diz pouco
PERTO = 0.55             # abaixo desta nota, é melhor dizer que não tem
PERTO_SOZINHO = 0.45     # ...a não ser que passe desta e esteja bem à frente do segundo
FOLGA = 0.12
QUASE = 0.35             # sem nenhuma resposta, o que passa daqui é mostrado como dúvida
SUGERE = 0.25            # e o que passa daqui, só como sugestão de pergunta
REGRA_ASSUNTO = 0.3      # nota que liga uma regra do caso à pergunta
REPETIDA = 0.75          # frase com esta fração das palavras já ditas não é dita de novo
RESTO_MINIMO = 0.3       # sobrando menos que isto do texto, ele sai inteiro
SEMELHANCA_COMANDO = 75  # 0 a 100: o quanto uma pergunta no meio de um caso precisa parecer o comando
MAX_REGRAS_RESPOSTA = 4
MAX_PASSOS_RESPOSTA = 2
TAMANHO_INTEIRO = 420    # sem resposta breve, um texto até este tamanho entra inteiro
PREFIXO_APLICACAO = "aplicacao-"   # addons da loja que tratam de uma ferramenta


@dataclass
class _Achado:
    """O conhecimento escolhido para uma ou mais partes da pergunta."""

    doc: dict[str, Any]
    partes: list[Trecho]


class RaciocinioMixin:
    """Parte do Assistente (veja core/assistente.py). Usa os atributos criados no __init__ dele."""

    # ------------------------------------------------------------ o que os addons declaram
    def _declaracoes(self) -> tuple[list[dict[str, Any]], list[tuple[dict[str, Any], dict[str, str]]]]:
        """
        As linhas D: (dados) e S: (regras) dos addons ativos, refeitas quando a
        base muda. No modo ferramenta valem as da ferramenta aberta; fora dele, todas.
        """
        if getattr(self, "_declaracoes_versao", None) != self.banco.versao_conhecimento:
            dados, regras = [], []
            for doc in self.banco.conhecimentos_ativos():
                teia = teia_de(doc) or {}
                dados += [{**d, "addon": doc.get("addon_id"), "doc": doc["id"]} for d in teia.get("dados") or []]
                regras += [(doc, r) for r in teia.get("regras") or []]
            self._dados_declarados, self._regras_declaradas = dados, regras
            self._declaracoes_versao = self.banco.versao_conhecimento
        addon = self._addon_prioritario
        if not addon:
            return self._dados_declarados, self._regras_declaradas
        return ([d for d in self._dados_declarados if d["addon"] == addon],
                [(doc, r) for doc, r in self._regras_declaradas if doc.get("addon_id") == addon])

    def _ler_caso(self, mensagem: str, contexto: dict[str, Any]) -> tuple[Leitura, dict[str, list[str]]]:
        """
        A leitura da mensagem e os dados do caso, com os que a pessoa já tinha
        contado na conversa ("sou do Simples" dito antes continua valendo, até
        ela dizer outra coisa sobre o mesmo dado).
        """
        declarados, _ = self._declaracoes()
        leitura = raciocinio.ler(mensagem, declarados)
        anterior = ((contexto.get("resposta") or {}).get("meta") or {}).get("caso") or {}
        dados = {**{k: v for k, v in anterior.items() if k not in ("ano", "uf", "estados")}, **leitura.dados}
        return leitura, dados

    # ------------------------------------------------------------ a etapa do pipeline
    def _raciocinar(self, mensagem: str, contexto: dict[str, Any], busca: str,
                    etapas: Etapas) -> tuple[str, str, list] | None:
        """
        Responde a uma pergunta complexa; None = não é o caso, e o pipeline
        segue como sempre (Ponte, busca de uma resposta só).
        """
        ferramenta = contexto.get("ferramenta")
        anterior = (((contexto.get("resposta") or {}).get("meta") or {}).get("ponte") or {})
        if ferramenta and anterior.get("pendente") and not self.ponte.mudou_de_assunto(
                PedidoPonte.de_dict(anterior["pendente"]), mensagem, anterior.get("opcoes")):
            return None                    # a pessoa está respondendo a uma pergunta da ferramenta
        leitura, dados = self._ler_caso(mensagem, contexto)
        if dados and ferramenta:
            etapas.meta["caso"] = dados    # fica para as próximas perguntas da conversa
        if not leitura.com_papel("pergunta"):
            return None
        if ferramenta and self._tem_comando(mensagem, leitura, ferramenta, contexto):
            return None
        if ferramenta and leitura.complexa:
            contexto["duvida"] = True      # mesmo sem resposta, isto não é um comando para a Ponte
        candidatas = self._regras_do_caso(leitura, dados)
        achados, faltaram = self._buscar_partes(mensagem, leitura, busca, {doc["id"] for doc, _ in candidatas},
                                                self._do_assunto_citado(leitura))
        regras = self._regras_que_valem(leitura, candidatas, achados)
        if not leitura.complexa and not regras:
            return None
        if not ferramenta and not (len(achados) >= 2 and all(
                (a.doc.get("addon_id") or "").startswith(PREFIXO_APLICACAO) for a in achados)):
            return None                    # fora das ferramentas, vale o pedido composto de sempre
        etapas.marcar("Leitura da pergunta", leitura.como_dict())
        if not achados and not regras:
            return self._o_mais_perto(mensagem, busca, etapas)
        if regras:                         # a regra do caso já fala do que "isso" retoma
            faltaram = [p for p in faltaram if not p.continua]
        if not achados and leitura.aberta:
            faltaram = []
        texto, fontes = self._montar(leitura, dados, achados, regras, faltaram)
        if faltaram:
            etapas.meta["sem_resposta"] = [p.texto for p in faltaram]   # vira pergunta sem resposta (2.25)
        etapas.marcar("Raciocínio", {
            "partes": [f"{' + '.join(p.texto for p in a.partes)} → {self._titulo(a.doc)}" for a in achados],
            "regras": [r["se"] for _, r in regras], "sem resposta": [p.texto for p in faltaram]})
        return texto, "conhecimento", [self._fonte(d) for d in fontes]

    def _o_mais_perto(self, mensagem: str, busca: str, etapas: Etapas,
                      so_o_certo: bool = False) -> tuple[str, str, list] | None:
        """
        Nenhuma parte teve resposta segura. Antes do "não sei", mostra o assunto
        mais perto do addon da ferramenta, dito como dúvida (tipo "incerto": o
        👍/👎 ensina a busca). Se nem isso, diz que não sabe e sugere perguntas.
        A busca comum não entra: ela devolveria um chute com cara de resposta.
        `so_o_certo`: sem nada perto, devolve None (o pipeline tem o "não sei" dele).
        """
        if not self._addon_prioritario:
            return None
        _, aceitos, _ = self.buscar(self.linguagem.processar(mensagem), busca)
        if aceitos and aceitos[0].conhecimento.get("addon_id") != self._addon_prioritario:
            return None                    # é de outro assunto instalado (ou do dono): o pipeline responde
        indice = self._proximidade()
        notas = indice.notas(mensagem)
        perto = [indice.docs[i] for i in sorted(notas, key=lambda i: -notas[i][0]) if notas[i][0] >= SUGERE][:3]
        etapas.marcar("Raciocínio", {"sem resposta segura": True, "mais perto": [self._titulo(d) for d in perto]})
        if perto and notas[perto[0]["id"]][0] >= QUASE:
            texto = (f"Não tenho certeza de que entendi. O mais perto que tenho é **{self._titulo(perto[0])}**:\n\n"
                     + self._breve(perto[0]))
            if len(perto) > 1:
                texto += f"\n\n*Ou seria: {self._titulo(perto[1])}?*"
            return texto, "incerto", [self._fonte(perto[0])]
        if so_o_certo:
            return None
        texto = ("Não encontrei isso no que sei sobre esta ferramenta, e prefiro não chutar. Tente perguntar uma "
                 "coisa por vez, ou me ensine pelo botão **Ensinar isso**.")
        if perto:
            texto += "\n\nTalvez você esteja procurando:\n" + "\n".join(f"- {self._titulo(d)}" for d in perto)
        return texto, "desconhecido", []

    def _tem_comando(self, mensagem: str, leitura: Leitura, ferramenta: str,
                     contexto: dict[str, Any] | None = None) -> bool:
        """
        A mensagem pede uma ação da ferramenta? Só se todas as perguntas dela
        são comandos completos, ditos quase como a ferramenta ensina: numa
        dúvida longa, "o que muda na nota" não é "o que tem na nota".
        """
        self.ponte.frases_do_dono = self._frases_da_ponte()
        # Comando completo, sem interrogação: "compara a cerveja de SP para BA entre hoje e 01/03/2027, quem vende é
        # a indústria" tem um "quem" no meio, mas não pergunta nada (2.25).
        inteiro = self.ponte.interpretar(mensagem, ferramenta)
        if inteiro is not None and not inteiro.falta and (
                ("?" not in mensagem and self._comeca_como_a_acao(mensagem, inteiro))
                # Uma consulta só responde a mensagem toda: "de onde sai e para onde vai a nota?" (2.28).
                or self.ponte.pergunta_da_tela(mensagem, inteiro)):
            return True
        if len(leitura.trechos) == 1:
            pedido = self.ponte.interpretar(mensagem, ferramenta)
            # Lida em pedaços pela Ponte ("por que o total sai errado e os clientes se repetem?" viraria dois
            # comandos): uma pergunta que nenhum pedaço repete como exemplo é dúvida (2.26).
            varios = self.ponte.dividir(mensagem, ferramenta)
            if varios:
                consultas = [p for p in varios if self.ponte.e_consulta(self.ponte.acao(ferramenta, p.acao) or {})]
                if raciocinio._PERGUNTA.match(mensagem) and (
                        not self._comeca_como_a_acao(mensagem, varios[0])
                        # "quais os campos e os parâmetros?" lê os dois; "qual a diferença entre eles?" é dúvida (2.27).
                        or (len(consultas) == len(varios) and not self.ponte.pergunta_da_tela(mensagem, *varios))):
                    if contexto is not None:
                        contexto["duvida"] = True
                    return False
                return pedido is not None
            if pedido is not None and self._e_duvida(mensagem, pedido):
                if contexto is not None:
                    contexto["duvida"] = True      # a Ponte não pega depois: "como numerar páginas?" (2.26)
                return False
            return pedido is not None
        for trecho in leitura.com_papel("pergunta"):
            pedido = self.ponte.interpretar(trecho.texto, ferramenta)
            if pedido is None or pedido.falta or not self._dito_como_comando(trecho.texto, pedido):
                return False
        return True

    def _dito_como_comando(self, texto: str, pedido) -> bool:
        acao = self.ponte.acao(pedido.ferramenta, pedido.acao) or {}
        valores = {p for v in pedido.parametros.values() for p in normalizar(str(v)).split()}
        dito = " ".join(p for p in normalizar(texto).split() if p not in valores and not p.isdigit())
        return any(fuzz.token_sort_ratio(dito, normalizar(e)) >= SEMELHANCA_COMANDO for e in acao.get("exemplos", []))

    def _comeca_como_a_acao(self, mensagem: str, pedido) -> bool:
        """"compara o imposto…" abre como os exemplos de comparar_tributacao; "Sou do Simples…" não abre como resumir_nota."""
        acao = next((a for a in (self.ponte.manifesto(pedido.ferramenta) or {}).get("acoes", [])
                     if a.get("nome") == pedido.acao), {})
        primeira = (raciocinio.normalizar(mensagem).split() or [""])[0]
        return any((raciocinio.normalizar(e).split() or [None])[0] == primeira for e in acao.get("exemplos", []))

    def _e_duvida(self, mensagem: str, pedido) -> bool:
        """
        Um comando reconhecido pela metade que é, na verdade, uma dúvida sobre
        ele: "qual a diferença entre comparar datas e antes e depois?" parece
        "comparar datas" sem as datas. Vale a dúvida quando falta informação
        para executar e o addon da ferramenta trata exatamente do assunto.
        """
        if not raciocinio._COMECO.match(mensagem) or self._ENSINAR_FRASE.match(mensagem):
            return False
        # Pergunta o que está na tela, e a ação só lê: "qual o slq do relatório aberto?" (2.27).
        if not pedido.falta and self.ponte.pergunta_da_tela(mensagem, pedido):
            return False
        # Completo, mas perguntado com "como", "por que", "o que é"… sem abrir e soar como um exemplo da ação:
        # "como numerar páginas no jasper?" é dúvida; "por que a compilação falhou?" é o exemplo e fica comando (2.26).
        if raciocinio._PERGUNTA.match(mensagem) and not self._comeca_como_a_acao(mensagem, pedido):
            return True                    # "o que é um parâmetro?" não abre como "cria um parâmetro…"
        if not pedido.falta:
            return bool(raciocinio._PERGUNTA.match(mensagem)) and not (
                self._comeca_como_a_acao(mensagem, pedido) and self._dito_como_comando(mensagem, pedido))
        _, aceitos, _ = self.buscar(self.linguagem.processar(mensagem), self.configuracoes.valor("busca.padrao"))
        return bool(aceitos) and aceitos[0].conhecimento.get("addon_id") == self._addon_prioritario and (
            aceitos[0].confianca >= 0.8 or self._mesmas_palavras(self.linguagem.processar(mensagem), aceitos[0]))

    # ------------------------------------------------------------ busca
    def _de_outra_ferramenta(self, doc: dict[str, Any], consulta) -> bool:
        """Na Calculadora, uma resposta do addon do JasperLivre não serve, a não ser que a pessoa o cite."""
        addon = doc.get("addon_id") or ""
        return bool(self._addon_prioritario and addon != self._addon_prioritario
                    and addon.startswith(PREFIXO_APLICACAO) and not self._nomeia_o_assunto(consulta, doc))

    def _proximidade(self) -> Proximidade:
        """O índice de proximidade do addon da ferramenta (ou dos addons de aplicação), refeito quando a base muda."""
        chave = (self.banco.versao_conhecimento, self._addon_prioritario)
        if getattr(self, "_proximidade_chave", None) != chave:
            docs = [d for d in self.banco.conhecimentos_ativos() if d.get("addon_id") and (
                d["addon_id"] == self._addon_prioritario if self._addon_prioritario
                else d["addon_id"].startswith(PREFIXO_APLICACAO))]
            self._indice_proximidade, self._proximidade_chave = Proximidade(docs, self.linguagem.lexico), chave
        return self._indice_proximidade

    def _pela_busca(self, texto: str, busca: str) -> tuple[dict[str, float], dict[str, Any] | None]:
        """
        O que a busca de sempre diz desta parte: a confiança em cada conhecimento
        aceito e, se o primeiro foi o dono que ensinou, ele (vale mais do que o addon).
        """
        consulta = self.linguagem.processar(texto)
        if not consulta.conteudo:
            return {}, None
        _, aceitos, _ = self.buscar(consulta, busca)
        dono = aceitos[0].conhecimento if aceitos and not aceitos[0].conhecimento.get("addon_id") else None
        return {c.id: c.confianca for c in aceitos}, dono

    @staticmethod
    def _com_o_que_veio_antes(parte: Trecho, leitura: Leitura) -> str:
        """A parte com o último trecho antes dela que tem assunto (ou o primeiro depois, se ela abre a mensagem)."""
        ordem = [t for t in leitura.trechos if len(raciocinio.informativas(t.texto)) >= 2 or t is parte]
        i = next((i for i, t in enumerate(ordem) if t is parte), None)
        if i is None or len(ordem) < 2:
            return parte.texto
        vizinho = ordem[i - 1] if i else ordem[1]
        return f"{vizinho.texto} {parte.texto}"

    def _do_assunto_citado(self, leitura: Leitura) -> set[str]:
        """Os conhecimentos que declaram um dado dito na mensagem: quem fala de "vinho" tende ao Imposto Seletivo."""
        return {d["doc"] for d in self._declaracoes()[0] if d["valor"] in (leitura.dados.get(d["chave"]) or [])}

    def _buscar_partes(self, mensagem: str, leitura: Leitura, busca: str,
                       do_caso: set[str], citados: set[str]) -> tuple[list[_Achado], list[Trecho]]:
        """O melhor conhecimento para cada parte; partes com a mesma resposta ficam juntas."""
        indice = self._proximidade()
        geral = indice.notas(mensagem)
        confianca_geral, _ = self._pela_busca(mensagem, busca)
        achados: dict[str, _Achado] = {}
        faltaram: list[Trecho] = []
        anterior: str | None = None
        for parte in leitura.partes or leitura.com_papel("pergunta"):
            confianca, dono = self._pela_busca(parte.texto, busca)
            if dono:
                achados.setdefault(dono["id"], _Achado(dono, [])).partes.append(parte)
                anterior = dono["id"]
                continue
            notas = indice.notas(parte.texto)
            # "... e quem descobriu o Brasil?": tem assunto próprio, e o addon não conhece nada dele. O resto da
            # mensagem não pode responder por ela.
            if (parte.papel == "pergunta" and not parte.continua and len(raciocinio.informativas(parte.texto)) >= 2
                    and max((tem for _, _, tem in notas.values()), default=0.0) < CONHECE):
                faltaram.append(parte)
                continue
            # "Muda a base?" diz pouco: quanto menos a parte diz, mais vale o resto da mensagem.
            diz = min(1.0, sum(indice.peso(p) for p in set(raciocinio.informativas(parte.texto))) 
                       / (DIZ_TUDO * indice.maxima))
            if parte.continua:
                diz *= CONTINUA
            # Diz o bastante para ficar de pé e, sozinha, não chega perto de nada: o resto da mensagem não pode
            # responder por ela ("o que muda na nota e quem descobriu o Brasil?": "Brasil" está no addon, o assunto não).
            if (parte.papel == "pergunta" and diz >= DIZ_SOZINHA
                    and max((n for n, _, _ in notas.values()), default=0.0) < PROPRIA):
                faltaram.append(parte)
                continue
            # O que ela não diz costuma estar logo antes: "Nosso servidor não tem internet. Ela abre assim?"
            perto = indice.notas(self._com_o_que_veio_antes(parte, leitura)) if diz < 1 else {}
            soma = {i: diz * notas.get(i, (0.0,))[0] + (1 - diz) * perto.get(i, (0.0,))[0]
                    + PESO_BUSCA * (diz * confianca.get(i, 0.0) + (1 - diz) * confianca_geral.get(i, 0.0))
                    + (PESO_REGRA if i in do_caso else 0.0) + (PESO_CITADO * (1 - diz) if i in citados else 0.0)
                    + (PESO_ANTERIOR * (1 - diz) if i == anterior else 0.0) for i in geral}
            ordem = sorted(soma, key=lambda i: -soma[i])
            melhor = ordem[0] if ordem else None
            # Nota média só serve se nenhum outro chega perto: duas respostas parecidas são sinal de chute.
            folga = soma[melhor] - (soma[ordem[1]] if len(ordem) > 1 else 0.0) if ordem else 0.0
            if melhor is None or soma[melhor] < PERTO and not (soma[melhor] >= PERTO_SOZINHO and folga >= FOLGA):
                # Outro assunto: diz que falta. Um resto do mesmo assunto já foi respondido pela parte anterior.
                if parte.papel == "pergunta" and not (parte.continua and (anterior or do_caso)):
                    faltaram.append(parte)
                continue
            achados.setdefault(melhor, _Achado(indice.docs[melhor], [])).partes.append(parte)
            anterior = melhor
        return list(achados.values()), faltaram

    def _regras_do_caso(self, leitura: Leitura, dados: dict[str, list[str]]) -> list[tuple[dict, dict[str, str]]]:
        """As regras S: cujas condições a pessoa contou (sem olhar ainda se têm a ver com a pergunta)."""
        _, declaradas = self._declaracoes()
        return [(doc, r) for doc, r in declaradas if raciocinio.vale(raciocinio.ler_condicoes(r["se"]), dados)]

    def _regras_que_valem(self, leitura: Leitura, candidatas: list[tuple[dict, dict[str, str]]],
                          achados: list[_Achado]) -> list[tuple[dict[str, Any], dict[str, str]]]:
        """
        Das regras do caso, as de conhecimentos que têm a ver com a pergunta
        (os achados, os que a teia liga a eles e os que a busca aceitou): "sou
        do Simples" não traz tudo sobre o Simples numa dúvida de instalação.
        As mais específicas vêm antes.
        """
        if not candidatas:
            return []
        relevancia: dict[str, float] = {}
        self.teia._atualizar()
        for achado in achados:
            relevancia[achado.doc["id"]] = 2.0
            for porque in (teia_de(achado.doc) or {}).get("porques") or []:
                vizinho = porque.get("liga") and self.teia.resolver(porque["liga"], achado.doc.get("addon_id") or "")
                if vizinho:
                    relevancia.setdefault(vizinho["id"], 1.0)
        for i, (nota, declara, _) in self._proximidade().notas(" ".join(
                t.texto for t in leitura.com_papel("pergunta") + leitura.com_papel("sintoma"))).items():
            if nota >= REGRA_ASSUNTO:
                relevancia.setdefault(i, nota)
        # "O que vai mudar na nossa nota?" não diz o assunto: aí contam as regras bem específicas do caso.
        if leitura.aberta:
            for doc, r in candidatas:
                if len(raciocinio.ler_condicoes(r["se"])) >= 2:
                    relevancia.setdefault(doc["id"], 0.1)
        valem = [(doc, r) for doc, r in candidatas if doc["id"] in relevancia]
        valem.sort(key=lambda par: (-len(raciocinio.ler_condicoes(par[1]["se"])), -relevancia[par[0]["id"]]))
        unicas = {r["texto"]: (doc, r) for doc, r in reversed(valem)}    # duas condições, o mesmo texto
        return [par for par in valem if unicas[par[1]["texto"]] == par][:MAX_REGRAS_RESPOSTA]

    # ------------------------------------------------------------ montagem
    def _breve(self, doc: dict[str, Any]) -> str:
        """A resposta breve do addon (B:); sem ela, o texto inteiro se for curto, ou o primeiro parágrafo."""
        teia = teia_de(doc) or {}
        if teia.get("breve"):
            return teia["breve"]
        texto = self._visivel(doc).strip()
        if len(texto) <= TAMANHO_INTEIRO or "```" in texto:
            return texto
        linhas, tamanho = [], 0
        for linha in texto.splitlines():
            if linhas and tamanho + len(linha) > TAMANHO_INTEIRO:
                break
            linhas.append(linha)
            tamanho += len(linha)
        # "Há três jeitos:" sem a lista não diz nada: aí vai o texto inteiro.
        return texto if linhas[-1].rstrip().endswith(":") else "\n".join(linhas)

    @staticmethod
    def _sem_repetir(texto: str, ja_dito: set[str]) -> str:
        """Tira as frases que a conclusão do caso já disse (quase com as mesmas palavras)."""
        if not ja_dito or "\n" in texto or "```" in texto:
            return texto
        frases: list[str] = []
        todas = restantes = 0
        for frase in re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ú*])", texto):
            palavras = raciocinio.informativas(frase)
            todas += len(palavras)
            if not palavras or sum(p in ja_dito for p in palavras) / len(palavras) < REPETIDA:
                frases.append(frase)
                restantes += len(palavras)
        # Se sobrou só um resto, o principal já foi dito: uma frase solta confunde mais do que ajuda.
        return " ".join(frases) if restantes >= RESTO_MINIMO * todas else ""

    def _montar(self, leitura: Leitura, dados: dict[str, list[str]], achados: list[_Achado],
                regras: list, faltaram: list[Trecho]) -> tuple[str, list[dict[str, Any]]]:
        blocos: list[str] = []
        ja_dito = {p for _, r in regras for p in raciocinio.informativas(r["texto"])}
        fontes: dict[str, dict[str, Any]] = {}
        entendido = self._caso_em_palavras(leitura)
        if entendido and regras:
            blocos.append(f"*Considerando: {entendido}.*")
        if regras:
            textos = list(dict.fromkeys(r["texto"] for _, r in regras))
            blocos.append("**No seu caso:** " + textos[0] if len(textos) == 1 else
                          "**No seu caso:**\n" + "\n".join(f"- {t}" for t in textos))
        unico = len(achados) == 1 and not faltaram
        for achado in achados:
            fontes[achado.doc["id"]] = achado.doc
            if unico:
                # Uma resposta só para tudo: sem regra, vale o texto completo.
                texto = self._sem_repetir(self._breve(achado.doc), ja_dito) if regras else self._visivel(achado.doc)
                if texto:
                    blocos.append(texto)
                continue
            titulo = " / ".join(_capitalizar(re.sub(r"^(?:(?:e|mas)\s+)?(?:se\s+(?=el[ae]))?", "", p.texto, flags=re.IGNORECASE))
                                + ("?" if p.papel == "pergunta" else "") for p in achado.partes)
            texto = self._sem_repetir(self._breve(achado.doc), ja_dito)
            if texto:
                blocos.append(f"**{titulo}**\n{texto}")
        for doc, _ in regras:
            fontes.setdefault(doc["id"], doc)
        passos = list(dict.fromkeys(filter(None, ((teia_de(d) or {}).get("fazer") for d in fontes.values()))))
        if passos and not (unico and not regras):
            passos = passos[:MAX_PASSOS_RESPOSTA]
            blocos.append("**Próximo passo:** " + passos[0] if len(passos) == 1 else
                          "**Próximos passos:**\n" + "\n".join(f"- {p}" for p in passos))
        if faltaram:
            blocos.append("*Não tenho nada sobre: " + "; ".join(f"“{p.texto}”" for p in faltaram) + ".*")
        return "\n\n".join(blocos), list(fontes.values())

    @staticmethod
    def _caso_em_palavras(leitura: Leitura) -> str:
        """ "Simples Nacional; vende para empresas; 2027": a pessoa confere se foi entendida."""
        partes = list(leitura.rotulos.values())
        if leitura.dados.get("uf"):
            partes.append(" e ".join(leitura.dados["uf"]))
        if leitura.dados.get("ano"):
            partes.append(" e ".join(leitura.dados["ano"]))
        return "; ".join(partes)
