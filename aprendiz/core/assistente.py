"""
O pipeline: a classe que junta linguagem, memória e algoritmos.

Fluxo de uma mensagem (método `responder`):

    mensagem
       │
       ├─ 1. Normalização ........ linguagem.processar()
       ├─ 2. Ensino explícito? ... "aprenda que X é Y" / "pergunta: ... resposta: ..."
       ├─ 2a. Revisão de texto ... "revise: ..." / "o certo é X ou Y?" (addon de norma)
       ├─ 3. Interpretação ....... intenção (Naive Bayes) + entidades (regex)
       ├─ 4. Intenção social? .... "oi", "obrigado", "ajuda" → resposta pronta
       ├─ 4b. Compreensão ........ tipo da pergunta; perguntas sobre o Aprendiz
       ├─ 5. Busca ............... algoritmo escolhido no seletor
       ├─ 6. Modo estrito ........ nada acima do limiar → antes de desistir:
       │                           fora de alcance? busca por sentido (vetores)?
       │                           algum addon da loja trata disso?
       └─ 7. Resposta ............ algoritmo de resposta escolhido no seletor

As etapas 4b e 6 só fazem algo com um addon de compreensão ativo (0.7+);
veja capacidades/compreensao.py.

Cada etapa registra o que fez e quanto tempo levou. Esse registro vira a
"explicação" exibida no Monitor da interface.
"""

from __future__ import annotations

import json
import math
import re
import time
from typing import Any, Callable

from rapidfuzz import fuzz, process

from aprendiz.addons import pacote as pacotes
from aprendiz.algoritmos import BUSCAS, RESPOSTAS, ContextoBusca, titulo_curto
from aprendiz.algoritmos.base import Candidato
from aprendiz.algoritmos.busca import ajuste_pessoal, calibrado_pesos
from aprendiz.algoritmos.resposta.trabalhada import resumo
from aprendiz.aplicativo.configuracoes import Configuracoes
from aprendiz.capacidades.compreensao import Compreensao, FRASE_TIPO, resposta_dinamica
from aprendiz.capacidades.dialogo import SO_SEM_ASSUNTO, Dialogo
from aprendiz.capacidades.dicionario import Dicionario
from aprendiz.core import monitor
from aprendiz.capacidades import revisao
from aprendiz.capacidades.ponte import ErroPonte, Pedido as PedidoPonte, Ponte

from aprendiz.core.expressao import Expressao
from aprendiz.core.padroes import Padroes
from aprendiz.core.teia import Teia
from aprendiz.memoria.banco import agora as agora_iso, lista_json, teia_de
from aprendiz.linguagem import ClassificadorIntencoes, Linguagem, extrair_entidades
from aprendiz.capacidades import memoria_chat
from aprendiz.linguagem.intencoes import corrigir_para_exemplos
from aprendiz.linguagem.normalizador import VERSAO_NORMALIZACAO, normalizar, remover_acentos
from aprendiz.linguagem.stemmer import radical, singular
from aprendiz.memoria import Banco
from aprendiz.memoria.cofre import Cofre, ErroCofre, protegido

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
PADRAO_NOTA = re.compile(rf"^\s*{_VERBOS_ENSINO}\s*(?:que|isso|:)?\s*:?\s*(?P<n>.+)$",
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


class Assistente:
    def __init__(self, banco: Banco) -> None:
        self.banco = banco
        self.linguagem = Linguagem(banco)
        self.contexto = ContextoBusca(banco=banco, linguagem=self.linguagem)
        self.teia = Teia(banco, self.linguagem)
        self.padroes = Padroes(banco)
        self._assunto_definicao: set[str] = set()
        self.atualizador = None   # aprendiz.aplicativo.atualizacao.Atualizador (os testes trocam a rede)
        self._addon_prioritario: str | None = None   # addon da ferramenta aberta (modo ferramenta)
        self._assunto_anterior: dict[str, Any] | None = None  # 2.22: de que tratou a resposta anterior
        self._raras: dict[str, float] = {}
        self._raras_versao = -1
        self._df, self._df_total, self._df_versao = {}, 0, -1   # palavras do assunto de um "o que é X?"
        self.contexto.expressao = Expressao(banco)
        self.contexto.sinais_assunto = self._sinais_assunto
        self._carregar_ajuste()
        self.configuracoes = Configuracoes(banco)
        self.dicionario = Dicionario(banco, self.linguagem)
        self.compreensao = Compreensao(banco, self.linguagem)
        self.dialogo = Dialogo(banco, self.linguagem)
        self.revisor = revisao.Revisor(banco, self.linguagem.lexico)
        self.ponte = Ponte()   # ferramentas do Projeto Jano (docs/referencia/ponte.md)
        self.cofre = Cofre(banco)   # itens sensíveis cifrados (2.20, memoria/cofre.py)
        self._segredos: set[str] = set()        # textos a mascarar no que fica gravado (por resposta)
        self._precisa_cofre: str | None = None  # "criar"/"abrir": a resposta pede o cofre
        self._ensino_sensivel = False
        self.classificador = ClassificadorIntencoes()
        self._versao_classificador = -1
        self._frases_exatas: dict[str, str] = {}  # frase normalizada → intenção

        # Se as regras de normalização mudaram desde a última vez que este
        # banco foi aberto (atualização do app), refaz os textos de busca.
        self._garantir_indice()

    def recarregar(self) -> None:
        """
        Refaz todas as partes a partir do banco, como ao abrir o app. Usado
        depois de restaurar uma cópia completa (2.21), que troca o banco inteiro
        por baixo: caches, ajuste pessoal, addons de compreensão e o cofre
        (que volta fechado) precisam ser relidos.
        """
        atualizador = self.atualizador
        self.__init__(self.banco)   # type: ignore[misc]
        self.atualizador = atualizador

    def _assinatura_indice(self) -> str:
        """
        O que define como os textos de busca foram calculados: as regras de
        normalização e os addons de compreensão ativos (lemas e expressões
        mudam os radicais). Se a assinatura muda, a base é reindexada.
        """
        recursos = sorted(f"{a['id']}@{a['versao']}" for a in self.banco.listar_addons()
                          if a["ativo"] and a["total_recursos"])
        return "|".join([str(VERSAO_NORMALIZACAO), *recursos])

    def _garantir_indice(self, forcar: bool = False) -> None:
        if forcar or self.banco.obter_meta("assinatura_indice") != self._assinatura_indice():
            self.reindexar()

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
        texto_busca = self.linguagem.processar(texto, corrigir=False).texto_busca
        return self.banco.salvar_conhecimento(
            conteudo=conteudo, tipo=tipo, pergunta=pergunta, origem=origem,
            texto_busca=texto_busca, id=id,
        )

    def importar_texto(self, nome_arquivo: str, texto: str,
                       tamanho_maximo: int = 800) -> int:
        """Divide um arquivo de texto em trechos (por parágrafo) e ensina cada um."""
        trechos = pacotes.dividir_em_trechos(texto, tamanho_maximo)
        for trecho in trechos:
            self.ensinar(trecho, tipo="trecho", origem=f"arquivo:{nome_arquivo}")
        return len(trechos)

    def reindexar(self) -> int:
        """
        Recalcula o texto de busca de toda a base (inclusive de addons).
        Necessário quando sinônimos ou abreviações mudam, porque eles alteram
        os radicais gravados. Tudo é gravado numa única transação.
        """
        docs = self.banco.todos_conhecimentos()
        self.banco.atualizar_textos_busca([
            (doc["id"], self.linguagem.processar(
                texto_indexado(doc["pergunta"], doc["conteudo"],
                               lista_json(doc, "variacoes") + ((teia_de(doc) or {}).get("assuntos") or [])),
                corrigir=False).texto_busca)
            for doc in docs
        ])
        self.banco.definir_meta("assinatura_indice", self._assinatura_indice())
        return len(docs)

    # ================================================================ ADDONS
    def inspecionar_addon(self, dados: bytes) -> dict[str, Any]:
        """
        Lê e valida um .aprendiz SEM instalar: é o que a tela de confirmação
        mostra (origem, classificação, totais, dependências, versão do app).
        """
        pacote = pacotes.ler_pacote(dados)  # lança ErroAddon se for inválido
        instalados = {a["id"]: a for a in self.banco.listar_addons()}
        dependencias = []
        for dep in pacote.manifesto["dependencias"]:
            atual = instalados.get(dep["id"])
            if not atual:
                situacao = "ausente"
            elif pacotes.comparar_versoes(atual["versao"], dep["versao"]) < 0:
                situacao = "desatualizado"
            elif not atual["ativo"]:
                situacao = "desativado"
            else:
                situacao = "instalado"
            dependencias.append({**dep, "situacao": situacao,
                                 "versao_instalada": atual["versao"] if atual else None})
        # Configurações que o dono já definiu continuam valendo (dono > addon).
        do_dono = {k for k, v in self.configuracoes.efetivas().items() if v["origem"] == "dono"}
        resumo = pacotes.resumo(pacote)
        for item in resumo["configuracoes"]:
            item["dono_ja_definiu"] = item["chave"] in do_dono
        anterior = instalados.get(pacote.manifesto["id"])

        # Recomendação de algoritmos e o GRUPO de addons que pedem o mesmo padrão.
        chave = (pacotes.chave_de_grupo(pacote.manifesto, pacote.parametros)
                 or self._chaves_de_grupo(pacote.manifesto)[pacote.manifesto["id"]][0])
        grupo = next((g for g in self.grupos_de_addons() if g["chave"] == chave), None)
        rec = pacote.manifesto.get("recomendado")
        if rec:
            config = self.configuracoes.efetivas()
            em_uso = (config["busca.padrao"]["valor"], config["resposta.padrao"]["valor"])
            ativos_outro_padrao = [
                g["titulo"] for g in self.grupos_de_addons()
                if g["chave"] != chave and any(a["ativo"] for a in g["addons"])]
            resumo["recomendado"] = {
                **rec,
                "titulo_busca": self._titulo_algoritmo(BUSCAS, rec["busca"]),
                "titulo_resposta": self._titulo_algoritmo(RESPOSTAS, rec["resposta"]),
                "disponivel": rec["busca"] in BUSCAS and rec["resposta"] in RESPOSTAS,
                "ja_em_uso": em_uso == (rec["busca"], rec["resposta"]),
                "outros_padroes_ativos": ativos_outro_padrao,
            }
        else:
            resumo["recomendado"] = None
        resumo["grupo"] = {
            "chave": chave,
            "titulo": grupo["titulo"] if grupo else None,
            "inativos": [{"id": a["id"], "nome": a["nome"]} for a in (grupo["addons"] if grupo else [])
                         if not a["ativo"] and a["id"] != pacote.manifesto["id"]],
            "ativos": sum(1 for a in (grupo["addons"] if grupo else [])
                          if a["ativo"] and a["id"] != pacote.manifesto["id"]),
        } if chave else None
        return {**resumo, "dependencias": dependencias,
                "versao_anterior": anterior["versao"] if anterior else None}

    def inspecionar_pacote(self, dados: bytes) -> dict[str, Any]:
        """Um pacote de addons (2.2), SEM instalar: o que vem e o que já está instalado."""
        instalados = {a["id"]: a["versao"] for a in self.banco.listar_addons()}
        addons = []
        for nome, bruto in pacotes.ler_pacote_de_addons(dados):
            m = pacotes.ler_pacote(bruto).manifesto
            addons.append({"arquivo": nome, "id": m["id"], "nome": m["nome"], "versao": m["versao"],
                           "origem": m.get("origem"), "versao_anterior": instalados.get(m["id"])})
        return {"addons": addons}

    def instalar_pacote(self, dados: bytes) -> list[dict[str, Any]]:
        """Instala os addons de um pacote, na ordem; um que falhe não impede os outros."""
        resultado = []
        for nome, bruto in pacotes.ler_pacote_de_addons(dados):
            try:
                r = self.instalar_addon(bruto)
                resultado.append({"arquivo": nome, "ok": True, "nome": r["addon"]["nome"],
                                  "versao": r["addon"]["versao"],
                                  "versao_anterior": r.get("versao_anterior")})
            except pacotes.ErroAddon as erro:
                resultado.append({"arquivo": nome, "ok": False, "erro": str(erro)})
        return resultado

    def instalar_addon(self, dados: bytes) -> dict[str, Any]:
        """
        Lê, valida e instala um arquivo .aprendiz. Se um addon com o mesmo id
        já estiver instalado, ele é substituído (atualização).
        Devolve o addon instalado e, se for o caso, a versão anterior.
        """
        pacote = pacotes.ler_pacote(dados)  # lança ErroAddon se for inválido
        anterior = self.banco.obter_addon(pacote.manifesto["id"])

        conhecimentos = [
            {**k, "texto_busca": self.linguagem.processar(
                texto_indexado(k["pergunta"], k["conteudo"],
                               (k.get("variacoes") or []) + (k.get("teia") or {}).get("assuntos", [])),
                corrigir=False).texto_busca}
            for k in pacote.conhecimentos
        ]
        self.banco.instalar_addon(
            pacote.manifesto, conhecimentos, pacote.linguagem, pacote.hash,
            pacote.configuracoes,
            {"compreensao": pacote.compreensao, "lemas": pacote.lemas,
             "vetores": pacote.vetores, "norma": pacote.norma,
             "vocabulario": pacote.vocabulario, "ajuste": pacote.ajuste})
        self._carregar_ajuste()

        # Sinônimos/abreviações novos (ou removidos na atualização) mudam os
        # radicais de TODA a base, não só os do addon. Lemas e expressões de
        # um addon de compreensão também (a assinatura do índice detecta).
        self._garantir_indice(
            forcar=bool(pacote.linguagem or (anterior and anterior["total_linguagem"])))

        return {
            "addon": self.banco.obter_addon(pacote.manifesto["id"]),
            "versao_anterior": anterior["versao"] if anterior else None,
        }

    @staticmethod
    def _titulo_algoritmo(registro: dict, nome: str) -> str:
        return titulo_curto(registro, nome)

    def _chaves_de_grupo(self, extra: dict[str, Any] | None = None) -> dict[str, tuple[str | None, bool]]:
        """
        id → (chave do grupo, herdada?) de cada addon instalado (e de `extra`,
        o manifesto de um addon que ainda vai ser instalado).

        A chave PRÓPRIA vem da recomendação do addon (addons.chave_de_grupo).
        Addons de apoio não têm recomendação: compreensão, diálogo e vetores
        não trazem conhecimentos para testar, e personalização só muda a
        aparência. Eles HERDAM o grupo dos addons relacionados:

            1. os de que dependem e os que declaram em "complementa";
            2. se nenhum desses tiver grupo, os que dependem DELES.

        Vale a chave mais comum entre os relacionados. A herança se propaga:
        Vetores depende de Compreensão, que complementa os addons de
        português → os três ficam no grupo do português. Sem nenhum
        relacionado com grupo, o addon continua sem grupo (ex.: temas).
        """
        manifestos = {a["id"]: (a["manifesto"] or {}, self.banco.configuracoes_do_addon(a["id"]))
                      for a in self.banco.listar_addons()}
        if extra:
            manifestos[extra["id"]] = (extra, {})
        chaves = {i: pacotes.chave_de_grupo(m, p) for i, (m, p) in manifestos.items()}
        herdadas: set[str] = set()
        relacionados = {i: [r for r in pacotes.relacionados_do_grupo(m) if r in manifestos]
                        for i, (m, _) in manifestos.items()}
        dependentes: dict[str, list[str]] = {i: [] for i in manifestos}
        for i, rels in relacionados.items():
            for r in rels:
                dependentes[r].append(i)

        def mais_comum(ids: list[str]) -> str | None:
            contagem: dict[str, int] = {}
            for r in ids:
                if chaves.get(r):
                    contagem[chaves[r]] = contagem.get(chaves[r], 0) + 1
            return max(contagem, key=lambda c: (contagem[c], c)) if contagem else None

        mudou = True
        while mudou:  # cada volta resolve mais um "elo" (vetores → compreensão → português)
            mudou = False
            for i in manifestos:
                if chaves[i]:
                    continue
                chave = mais_comum(relacionados[i]) or mais_comum(dependentes[i])
                if chave:
                    chaves[i] = chave
                    herdadas.add(i)
                    mudou = True
        return {i: (chaves[i], i in herdadas) for i in manifestos}

    def grupos_de_addons(self) -> list[dict[str, Any]]:
        """
        Addons instalados agrupados pelo padrão de busca e resposta que pedem
        (ver _chaves_de_grupo). Addons sem grupo próprio nem herdado ficam
        num grupo à parte, com chave None. Cada grupo diz se o padrão dele
        está em uso.
        """
        config = self.configuracoes.efetivas()
        em_uso = f"{config['busca.padrao']['valor']}+{config['resposta.padrao']['valor']}"
        chaves = self._chaves_de_grupo()
        grupos: dict[str | None, dict[str, Any]] = {}
        for a in self.banco.listar_addons():
            chave, herdada = chaves[a["id"]]
            if chave not in grupos:
                busca, _, resposta = (chave or "+").partition("+")
                grupos[chave] = {
                    "chave": chave, "busca": busca or None, "resposta": resposta or None,
                    "titulo": (f"{self._titulo_algoritmo(BUSCAS, busca)} · "
                               f"{self._titulo_algoritmo(RESPOSTAS, resposta)}"
                               if chave else "Sem recomendação"),
                    "em_uso": chave == em_uso,
                    "addons": [],
                }
            grupos[chave]["addons"].append(
                {"id": a["id"], "nome": a["nome"], "ativo": bool(a["ativo"]), "apoio": herdada})
        # Grupos com recomendação primeiro (o em uso no topo); "sem recomendação" por último.
        return sorted(grupos.values(),
                      key=lambda g: (g["chave"] is None, not g["em_uso"], g["titulo"]))

    def definir_addons_ativos(self, ids: list[str], ativo: bool) -> int:
        """Ativa ou desativa vários addons de uma vez (reindexa uma vez só)."""
        existentes = {a["id"]: a for a in self.banco.listar_addons()}
        alterados = [i for i in ids if i in existentes and bool(existentes[i]["ativo"]) != ativo]
        for addon_id in alterados:
            self.banco.definir_addon_ativo(addon_id, ativo)
        self._garantir_indice(forcar=any(existentes[i]["total_linguagem"] for i in alterados))
        return len(alterados)

    def usar_padrao(self, busca: str, resposta: str) -> None:
        """Define (como escolha do dono) os algoritmos padrão de busca e resposta."""
        self.configuracoes.definir("busca.padrao", busca)
        self.configuracoes.definir("resposta.padrao", resposta)

    def definir_addon_ativo(self, addon_id: str, ativo: bool) -> dict[str, Any]:
        addon = self.banco.obter_addon(addon_id)
        if not addon:
            raise ValueError("Addon não encontrado.")
        self.banco.definir_addon_ativo(addon_id, ativo)
        self._garantir_indice(forcar=bool(addon["total_linguagem"]))
        self._carregar_ajuste()
        return self.banco.obter_addon(addon_id)

    def remover_addon(self, addon_id: str) -> bool:
        addon = self.banco.obter_addon(addon_id)
        if not addon:
            return False
        self.banco.remover_addon(addon_id)
        self._garantir_indice(forcar=bool(addon["total_linguagem"]))
        self._carregar_ajuste()
        return True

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
            ids = [f["id"] for f in meta.get("fontes") or []] if meta.get("tipo") == "ensino" else []
            dono = [c for c in map(self.banco.obter_conhecimento, ids) if c and not c.get("addon_id")]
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

    # ================================================================ INTENÇÕES
    def _treinar_classificador(self) -> None:
        """(Re)treina o Naive Bayes quando o banco de linguagem muda."""
        if self._versao_classificador == self.banco.versao_linguagem:
            return
        exemplos = []
        self._frases_exatas = {}
        self._vocabulario_intencoes: dict[str, str] = {}   # palavra → radical (2.6)
        for e in self.banco.exemplos_intencoes(incluir_addons=True):
            processado = self.linguagem.processar(e["frase"], corrigir=False)
            exemplos.append((e["intencao"], processado.radicais_todos))
            if len(processado.tokens) == len(processado.radicais_todos):
                self._vocabulario_intencoes.update(zip(processado.tokens,
                                                       processado.radicais_todos))
            self._frases_exatas[" ".join(processado.tokens)] = e["intencao"]
        self.classificador.treinar(exemplos)
        self._versao_classificador = self.banco.versao_linguagem

    # ================================================================ CONVERSA
    def responder(self, mensagem: str, conversa_id: str | None = None,
                  busca: str | None = None, resposta: str | None = None,
                  ouvinte: Callable[[dict[str, Any]], None] | None = None,
                  ferramenta: str | None = None) -> dict[str, Any]:
        """
        `ferramenta`: id da ferramenta de onde a conversa foi aberta (modo
        ferramenta). Só nesse modo o Aprendiz executa ações da Ponte Jano.
        """
        mensagem = mensagem.strip()
        if not mensagem:
            raise ValueError("Mensagem vazia.")
        # Sem escolha explícita, valem os algoritmos padrão das Configurações.
        busca = busca or self.configuracoes.valor("busca.padrao")
        resposta = resposta or self.configuracoes.valor("resposta.padrao")
        if busca not in BUSCAS:
            raise ValueError(f"Algoritmo de busca desconhecido: {busca}")
        if resposta not in RESPOSTAS:
            raise ValueError(f"Algoritmo de resposta desconhecido: {resposta}")

        # Conversa: cria uma nova se não vier id (ou se o id não existir).
        if not conversa_id or not self.banco.obter_conversa(conversa_id):
            titulo = mensagem[:48] + ("…" if len(mensagem) > 48 else "")
            conversa_id = self.banco.criar_conversa(titulo)["id"]
        contexto = self._contexto(conversa_id)
        if ferramenta:
            contexto["ferramenta"] = ferramenta
        # No modo ferramenta, as respostas do addon da ferramenta passam à frente
        # das de outros addons (ver buscar()); fora dele, ninguém tem prioridade.
        self._addon_prioritario = self.ponte.addon_da_ferramenta(ferramenta)
        self._assunto_anterior = self._assunto_da_conversa(contexto)
        msg_usuario = self.banco.adicionar_mensagem(conversa_id, "usuario", mensagem)

        etapas = Etapas(ouvinte)
        self._segredos, self._precisa_cofre = set(), None
        try:
            texto_resposta, tipo, fontes = self._pipeline(mensagem, busca, resposta, etapas,
                                                          contexto)
        finally:
            self._assunto_anterior = None   # buscar() fora de uma conversa não herda nada
        dica = self._dica_do_addon(ferramenta, tipo)
        if dica:
            texto_resposta += "\n\n" + dica

        meta = {
            "tipo": tipo,
            "pergunta": mensagem,
            "fontes": fontes,
            **etapas.meta,
            "explicacao": {
                "etapas": etapas.lista,
                "algoritmo_busca": busca,
                "algoritmo_resposta": resposta,
                "total_ms": etapas.total_ms,
                # 2.4: memória do processo ao terminar (Monitor → Desempenho).
                "memoria_mb": monitor.memoria_mb(),
            },
        }
        if self._precisa_cofre:
            # A interface mostra o botão do cofre e, depois de aberto, repete a mensagem.
            meta["cofre"] = {"acao": self._precisa_cofre,
                             "repetir": (memoria_chat.pedido_cofre(mensagem) or ("",))[0] != "abrir"}
        if self._segredos:
            # Cofre (2.20): o que fica GRAVADO (histórico, meta do Monitor, título da
            # conversa) leva o segredo mascarado; só a resposta ao vivo o mostra.
            meta = json.loads(self._mascarar(json.dumps(meta, ensure_ascii=False)))
            mascarada = self._mascarar(mensagem)
            if mascarada != mensagem:
                self.banco.atualizar_texto_mensagem(msg_usuario["id"], mascarada)
                msg_usuario = {**msg_usuario, "texto": mascarada}
                conversa = self.banco.obter_conversa(conversa_id) or {}
                if self._mascarar(conversa.get("titulo") or "") != conversa.get("titulo"):
                    self.banco.renomear_conversa(conversa_id, self._mascarar(conversa["titulo"]))
        msg_assistente = self.banco.adicionar_mensagem(conversa_id, "assistente",
                                                       self._mascarar(texto_resposta), meta)
        if self._segredos:
            msg_assistente = {**msg_assistente, "texto": texto_resposta}   # ao vivo, sem máscara
        return {
            "conversa_id": conversa_id,
            "mensagem_usuario": msg_usuario,
            "mensagem": msg_assistente,
        }

    def addon_da_ferramenta(self, ferramenta: str | None) -> dict[str, Any] | None:
        """O addon recomendado pela ferramenta e se ele está instalado e ativo (para a tela do modo ferramenta)."""
        addon_id = self.ponte.addon_da_ferramenta(ferramenta)
        if not addon_id:
            return None
        instalado = self.banco.obter_addon(addon_id)
        return {"id": addon_id, "instalado": bool(instalado),
                "ativo": bool(instalado and instalado.get("ativo")),
                "nome": (instalado or {}).get("nome") or addon_id}

    def _dica_do_addon(self, ferramenta: str | None, tipo: str) -> str | None:
        """
        Sem resposta no modo ferramenta e sem o addon da ferramenta: diz qual
        addon tira esse tipo de dúvida, em vez de deixar só o "não sei".
        """
        if not ferramenta or tipo != "desconhecido":
            return None
        addon = self.addon_da_ferramenta(ferramenta)
        if not addon or addon["ativo"]:
            return None
        nome = (self.ponte.manifesto(ferramenta) or {}).get("nome", ferramenta)
        if addon["instalado"]:
            return f"O addon **{addon['nome']}**, que tira dúvidas sobre {nome}, está desativado: ative-o em *Addons*."
        return (f"Dúvidas sobre {nome} ficam no addon **{addon['id']}** da loja oficial. Use o botão "
                "**Instalar o addon** acima da caixa de mensagem (precisa de internet só para baixar).")

    def _contexto(self, conversa_id: str) -> dict[str, Any]:
        """
        A última troca da conversa: a pergunta da pessoa e a resposta (com o
        meta: tipo, fontes, candidatos da busca, recomendação). É o que o
        diálogo usa para "não entendi", "não era isso", "sim" e "e em...?".
        """
        anterior: dict[str, Any] = {"pergunta": None, "resposta": None}
        for m in reversed(self.banco.listar_mensagens(conversa_id)[-6:]):
            if m["papel"] == "assistente" and anterior["resposta"] is None:
                anterior["resposta"] = m
            elif m["papel"] == "usuario" and anterior["resposta"] is not None:
                # A pergunta "de verdade" é a que a resposta tratou (uma
                # continuação já reescrita fica no meta da resposta).
                meta = anterior["resposta"].get("meta") or {}
                anterior["pergunta"] = meta.get("entendida") or m["texto"]
                break
        return anterior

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

    def _pipeline(self, mensagem: str, busca: str, resposta: str, etapas: Etapas,
                  contexto: dict[str, Any] | None = None,
                  profundidade: int = 0) -> tuple[str, str, list[dict]]:
        """Executa as etapas e devolve (texto, tipo, fontes)."""
        contexto = contexto or {"pergunta": None, "resposta": None}
        cortesia = None
        if profundidade == 0:
            limpa = sem_cortesia(mensagem)
            if limpa != mensagem:
                cortesia, mensagem = mensagem, limpa
        # 1. Normalização ----------------------------------------------------
        consulta = self.linguagem.processar(mensagem)
        etapas.marcar("Normalização", {**consulta.como_dict(),
                                       **({"sem cortesia": mensagem} if cortesia else {})})

        # 2. Ensino explícito -------------------------------------------------
        # 1b. Atualização sob pedido (2.2): "verifique e atualize" ----------------
        pedido_atualizacao = _pedido_atualizacao(mensagem)
        if pedido_atualizacao:
            etapas.marcar("Atualização", {"pedido": pedido_atualizacao})
            return self._atualizar_pelo_chat(pedido_atualizacao == "aplicar"), "atualizacao", []

        # 1c. Confirmação de um "esquece…" (2.20) --------------------------
        if profundidade == 0:
            respondido = self._confirmar_esquecer(mensagem, contexto, etapas)
            if respondido:
                return respondido

        ensino = self._ensino_explicito(mensagem)
        if ensino and ensino.get("cofre"):
            etapas.marcar("Ensino", {"cofre": ensino["cofre"]})
            return (("Para guardar em segredo, abra o cofre pelo botão abaixo: eu guardo em seguida."
                     if ensino["cofre"] == "abrir" else
                     "Para guardar em segredo, primeiro crie o seu cofre pelo botão abaixo: eu guardo em "
                     "seguida. Nada foi gravado ainda."), "cofre", [])
        if ensino and ensino.get("aviso"):
            return ensino["aviso"], "cofre", []
        if ensino:
            c = ensino["conhecimento"]
            etapas.marcar("Ensino", {"formato": ensino["formato"], "id": c["id"],
                                     **({"substituiu": ensino["substituiu"]}
                                        if ensino.get("substituiu") else {})})
            if protegido(c["conteudo"]):
                texto = (f"Guardei no cofre 🔒 a resposta de **{c['pergunta']}**. Ela só aparece com o "
                         "cofre aberto e não vai em exportações.")
                if ensino.get("substituiu"):
                    texto = "Atualizei! " + texto
            elif ensino.get("substituiu") and ensino["substituiu"] != c["conteudo"]:
                texto = (f"Atualizei! Sobre **{c['pergunta']}**, agora vou responder:\n\n"
                         f"{c['conteudo']}\n\n*Antes era: {ensino['substituiu']}*")
            elif ensino.get("novo"):
                texto = (f"Não tinha nada guardado sobre **{c['pergunta']}**; aprendi como novo:\n\n"
                         f"{c['conteudo']}")
            elif c["pergunta"]:
                texto = f"Aprendi! Quando perguntarem sobre **{c['pergunta']}**, vou responder:\n\n{c['conteudo']}"
                if memoria_chat.parece_sensivel(c["pergunta"]):
                    texto += ("\n\n*Parece sensível: diga **proteja isso** e eu guardo no cofre, cifrado "
                              "e fora das exportações.*")
            else:
                texto = f"Anotado! Guardei esta informação:\n\n{c['conteudo']}"
            return texto, "ensino", [self._fonte(c)]

        # 2a0. Ponte Jano (modo ferramenta) ---------------------------------
        # "quanto é 7 mais 8" dentro de uma ferramenta vira uma ação dela.
        # Fora do modo ferramenta, esta etapa não existe.
        if profundidade == 0 and contexto.get("ferramenta"):
            respondido = self._ponte(mensagem, contexto, etapas)
            if respondido:
                return respondido

        # 2a1. Esquecer pelo chat (2.20) ------------------------------------
        # Depois da Ponte: "apaga o campo valor" dentro do JasperLivre é dela.
        if profundidade == 0:
            pedido_cofre = memoria_chat.pedido_cofre(mensagem)
            if pedido_cofre:
                return self._comando_cofre(*pedido_cofre, contexto, etapas)
            pedido_esquecer = memoria_chat.pedido_esquecer(mensagem)
            if pedido_esquecer:
                respondido = self._esquecer(*pedido_esquecer, contexto, etapas)
                if respondido:
                    return respondido

        # 2a. Revisão de texto (addon de norma) ------------------------------
        # "revise: ...", "o certo é exceção ou excessão?", "como se escreve
        # económico no Brasil?". Pedidos com "revise:" são sempre atendidos;
        # as perguntas curtas cedem a vez ao que o dono ensinou.
        pedido_revisao = revisao.interpretar(mensagem)
        if pedido_revisao:
            respondido = self._revisao(pedido_revisao, consulta, etapas)
            if respondido:
                return respondido

        # 2b. Dicionário ------------------------------------------------------
        # "como se diz aldeia em Guiné?", "o que é kota em Angola?"... Vem
        # antes das intenções porque "como se diz obrigado em Timor" não é um
        # agradecimento. Se o dono ensinou exatamente essa pergunta, vale a dele.
        pedido = self.dicionario.interpretar(mensagem, consulta.reescrito)
        if pedido:
            resposta_dic = self.dicionario.responder(pedido)
            etapas.marcar("Dicionário", {**pedido.como_dict(), "encontrou": bool(resposta_dic)})
            if resposta_dic and not self._dono_ensinou_exatamente(consulta):
                texto, verbetes = resposta_dic
                # A teia só no sentido direto ("o que é grana"): "como se diz X" já lista os lugares.
                texto, ligados = (self._teia_dos_verbetes(texto, verbetes, consulta, resposta)
                                  if pedido.sentido == "direto" else (texto, []))
                return texto, "conhecimento", [self._fonte(v) for v in [*verbetes, *ligados]]
            # Pedido claramente sobre a palavra ("sinônimos de vilarejo") que
            # nenhum dicionário tem: a busca comum acharia só textos que citam
            # "sinônimos" (2.3.1). Melhor dizer que não sabe.
            if not resposta_dic and pedido.lexico and not self._dono_ensinou_exatamente(consulta):
                return (f"Não encontrei *{pedido.termo}* nos dicionários instalados. "
                        "Os addons de gírias e expressões trazem as palavras de cada país; "
                        "se algum estiver desativado, ative-o e pergunte de novo."), "desconhecido", []

        # 2c. Diálogo (addon de diálogo) -------------------------------------
        # O QUE a pessoa faz com a frase: cumprimenta e pede algo, desabafa,
        # pede opinião, reage à resposta anterior, continua a pergunta.
        leitura = None
        if self.dialogo.ativo and profundidade < MAX_PROFUNDIDADE:
            respondido, leitura = self._dialogo(mensagem, consulta, busca, resposta, etapas,
                                                contexto, profundidade)
            if respondido:
                return respondido

        # 3. Interpretação ----------------------------------------------------
        self._treinar_classificador()
        # Atalho: se a mensagem é IGUAL a uma frase de exemplo, não há dúvida.
        exata = self._frases_exatas.get(" ".join(consulta.tokens))
        if exata:
            intencoes = [{"intencao": exata, "probabilidade": 1.0, "exata": True}]
        else:
            intencoes = self.classificador.classificar(corrigir_para_exemplos(
                consulta.tokens, consulta.radicais_todos, self._vocabulario_intencoes,
                self.linguagem.stopwords))
        entidades = extrair_entidades(mensagem)
        etapas.marcar("Interpretação", {"intencoes": intencoes[:4], "entidades": entidades})

        principal = intencoes[0] if intencoes else {"intencao": "desconhecida", "probabilidade": 0}

        # 4. Intenções sociais -----------------------------------------------
        # Só responde socialmente se a mensagem for curta e a intenção for
        # clara: probabilidade alta E bem à frente da segunda colocada.
        # Conta as palavras ESCRITAS (antes de expressões virarem uma palavra só).
        curta = len(consulta.normalizado.split()) <= MAX_TOKENS_SOCIAL
        segunda = intencoes[1]["probabilidade"] if len(intencoes) > 1 else 0.0
        clara = (principal["probabilidade"] >= PROBABILIDADE_MINIMA_SOCIAL
                 and principal["probabilidade"] >= MARGEM_MINIMA_SOCIAL * segunda)
        # Com o addon de compreensão: uma frase que COMEÇA como pergunta ("como
        # selecionar tudo no windows") e tem assunto não é cumprimento, mesmo
        # que o classificador ache ("tudo" lembra "tudo bem").
        analise = self.compreensao.analisar(consulta, mensagem) if self.compreensao.ativa else None
        self._assunto_definicao = (set(normalizar(analise.assunto).split())
                                   if analise and analise.tipo == "definicao" and analise.assunto
                                   else set())
        if analise and analise.tipo and analise.tipo != "pedido" and not principal.get("exata"):
            assunto = [t for t in consulta.tokens[analise.inicio_assunto:]
                       if t not in self.linguagem.stopwords]
            if len(assunto) >= 2:
                clara = False
        if analise and analise.necessidades:  # "tô com fome" pede algo, não cumprimenta
            clara = False
        # Pergunta sobre o próprio Aprendiz não é cumprimento ("como você se chama?").
        if clara and analise is not None and self.compreensao.autoconhecimento(consulta):
            clara = False
        # Assunto que a base conhece não é conversa social: "me fala de banco
        # de dados" pede o banco de dados, mesmo que o classificador ache que é
        # um pedido de ajuda. Vale para qualquer jeito de pedir, não só para os
        # gatilhos da compreensão.
        if principal["intencao"] in INTENCOES_SOCIAIS and curta and clara \
                and len(consulta.conteudo) >= 2 and any(
                    self._bate_no_assunto(consulta, c.conhecimento)
                    for c in self.buscar(consulta, busca)[1]):
            clara = False
            etapas.marcar("Assunto conhecido", {"palavras": ", ".join(consulta.conteudo),
                                                "intencao ignorada": principal["intencao"]})
        if principal["intencao"] in INTENCOES_SOCIAIS and curta and clara:
            texto = self.banco.resposta_padrao(principal["intencao"]) or "Certo!"
            etapas.marcar("Resposta social", {"intencao": principal["intencao"]})
            return texto, "social", []

        if principal["intencao"] == "ensinar" and principal["probabilidade"] >= 0.6:
            etapas.marcar("Resposta social", {"intencao": "ensinar (formato não reconhecido)"})
            return MSG_FORMATO_ENSINO, "social", []

        # 4b. Compreensão (addon de compreensão) ------------------------------
        if analise is not None:
            sobre_mim = self.compreensao.autoconhecimento(consulta)
            dados = analise.como_dict()
            if sobre_mim:
                dados["sobre o Aprendiz"] = f"{sobre_mim['id']} ({sobre_mim['semelhanca']}%)"
            etapas.marcar("Compreensão", dados)
            if sobre_mim and not self._dono_ensinou_exatamente(consulta):
                texto = (resposta_dinamica(sobre_mim["funcao"], self)
                         if sobre_mim.get("funcao") else sobre_mim["resposta"])
                etapas.marcar("Resposta · Autoconhecimento", {"item": sobre_mim["id"]})
                return texto, "autoconhecimento", []

        # 4c. Sem assunto (addon de diálogo) --------------------------------
        # "consegue fazer isso?", "me explica?": só palavras de conversa. Buscar
        # "fazer" ou "explicar" na base só traria respostas sem relação.
        if leitura is not None and not self.dialogo.assunto_real(consulta.tokens) \
                and not self._dono_ensinou_exatamente(consulta):
            texto = self.dialogo.sem_assunto(mensagem)
            if texto:
                etapas.marcar("Diálogo · sem assunto", {"palavras": ", ".join(consulta.tokens)})
                return texto, "dialogo", []

        # 4d. Padrões de frase (2.0) -------------------------------------------
        # "quantos pedidos cada cliente fez" → agrupar e contar; "pedidos" e
        # "cliente" são o exemplo, não o assunto (core/padroes.py). Só troca a
        # pergunta se a reescrita achar resposta.
        # 2.5.1: a frase já corrigida ("quanots pedidos cada" → "quantos pedidos cada").
        frase = self.padroes.ler(consulta.reescrito or consulta.normalizado)
        if frase is not None:
            reescrita = self.linguagem.processar(frase.texto)
            _, achou, _ = self.buscar(reescrita, busca)
            # 2.7: a original vence se o 1º lugar dela é SOBRE uma palavra da
            # pergunta que o 1º da reescrita não tem. "os 3 primeiros
            # caracteres de uma STRING": "fatiar string" ganha de "limitar
            # resultados em sql", que o padrão "<n> primeiros" puxaria.
            fica = self._original_vence(consulta, achou, busca) if achou else None
            etapas.marcar("Padrão de frase", {**frase.como_dict(), "encontrou": len(achou),
                                              **({"ficou a original por": fica} if fica else {})})
            if achou and not fica:
                consulta = reescrita

        # 5. Busca -------------------------------------------------------------
        algoritmo_busca = BUSCAS[busca]
        candidatos, aceitos, limiar = self.buscar(consulta, busca)
        ids_aceitos = {c.id for c in aceitos}
        etapas.marcar(f"Busca · {algoritmo_busca.titulo}", {
            "limiar": limiar,
            "candidatos": [
                # "aceito" = passou de verdade (limiar, folgas e regra do
                # assunto), e não só "confiança ≥ limiar" (2.4, para o Monitor).
                {"id": c.id, "titulo": self._titulo(c.conhecimento),
                 "confianca": c.confianca, "pontuacao": c.pontuacao,
                 "aceito": c.id in ids_aceitos, "detalhes": c.detalhes}
                for c in candidatos
            ],
        })

        # 5b. Juntar e reinterpretar (1.0) ------------------------------------
        # "o que você sabe sobre o carro?" → tudo sobre carro, numa lista;
        # "qual a senha do wifi e o horário da farmácia?" → as duas respostas;
        # "quero fazer um bolo" → procura só o assunto ("bolo").
        if analise is not None and analise.tipo == "panorama" and analise.assunto:
            junto = self._panorama(analise.assunto, etapas)
            if junto:
                return junto
        composto = self._composto(mensagem, busca, etapas)
        if composto:
            return composto
        if not aceitos and analise is not None and analise.assunto:
            so_assunto = self._so_o_assunto(analise.assunto, enxugar=True)
            if so_assunto is not None and so_assunto.radicais != consulta.radicais:
                c2, a2, _ = self.buscar(so_assunto, busca)
                etapas.marcar("Busca · só o assunto", {
                    "assunto": " ".join(so_assunto.conteudo), "encontrou": len(a2)})
                if a2:
                    candidatos, aceitos, consulta = c2, a2, so_assunto

        # 6. Modo estrito -----------------------------------------------------
        nota_sentido = ""
        if not aceitos and analise is not None:
            # 6a. Pedido que um assistente offline não atende?
            limite = self.compreensao.fora_de_alcance(consulta)
            if limite:
                etapas.marcar("Fora de alcance", {"tema": limite["tema"]})
                return limite["resposta"], "limite", []
            # 6b. Busca por sentido: palavras de significado próximo (vetores).
            trocas = self.compreensao.expandir(consulta)
            if trocas:
                ampliada = self.linguagem.processar(
                    " ".join([consulta.normalizado, *(t["para"] for t in trocas)]), corrigir=False)
                candidatos2, aceitos2, _ = self.buscar(ampliada, busca)
                etapas.marcar("Busca por sentido", {
                    "trocas": [f"{t['de']} → {t['para']} ({t['semelhanca']})" for t in trocas],
                    "encontrou": len(aceitos2)})
                # A troca precisa levar ao ASSUNTO de um conhecimento, não a uma
                # palavra solta no texto ("ganhou" → "trouxe" achava SQL).
                novas = [t["para"] for t in trocas]
                aceitos2 = [c for c in aceitos2
                            if any(self._parecida(n, self._assunto_declarado(c.conhecimento), False)
                                   for n in novas)]
                if aceitos2:
                    candidatos, aceitos, consulta = candidatos2, aceitos2, ampliada
                    usadas = {}
                    for t in trocas:
                        usadas.setdefault(t["de"], []).append(t["para"])
                    nota_sentido = ("*Não encontrei exatamente essas palavras; procurei pelo "
                                    "sentido (" + "; ".join(
                                        f"{de} → {', '.join(para)}" for de, para in usadas.items())
                                    + ").*\n\n")

        # Pergunta reflexiva ("qual o sentido da vida?"): só vale o que a base
        # traz se o conhecimento fala de TODAS as palavras do assunto ("sentido"
        # sozinho, numa regra de gramática, não responde ao sentido da vida).
        if aceitos and leitura and leitura.ato and leitura.ato["acao"] == "refletir" and not any(
                self.dialogo.cobre(self.dialogo.assunto_real(consulta.tokens),
                                   c.conhecimento.get("texto_busca") or "") for c in aceitos[:1]):
            aceitos = []
        if not aceitos and leitura and leitura.ato and leitura.ato["acao"] == "refletir":
            etapas.marcar("Diálogo · reflexão", {"ato": leitura.ato["id"]})
            return self.dialogo.texto(leitura.ato, mensagem, leitura.assunto), "dialogo", []

        if not aceitos:
            texto = MSG_NAO_SEI
            if analise and analise.tipo in FRASE_TIPO and analise.assunto:
                texto = (f"Entendi que você quer saber {FRASE_TIPO[analise.tipo]} "
                         f"**{analise.assunto}**, mas ainda não fui ensinado sobre isso. "
                         + MSG_NAO_SEI.split(". ", 1)[1])
            # Só sugere o que tem pelo menos uma palavra em comum com a pergunta:
            # "o que é um animal?" não deve sugerir "me empresta ou empresta-me".
            parecidos = [c for c in candidatos
                         if set(consulta.radicais)
                         & set((c.conhecimento.get("texto_busca") or "").split())
                         and self._cobre_palavra_forte(consulta, c)]
            if parecidos:
                sugestoes = "\n".join(f"- {self._titulo(c.conhecimento)}" for c in parecidos[:3])
                texto += f"\n\nTalvez você esteja procurando algo parecido com:\n{sugestoes}"
            # 6c. Algum addon da loja oficial trata disso?
            rec = self.compreensao.recomendar(consulta, analise) if analise is not None else None
            if rec:
                if rec["acao"] == "ativar":
                    texto += (f"\n\nVocê tem o addon **{rec['nome']}** instalado, mas ele está "
                              "desativado. Ele deve saber responder isso: quer ativá-lo?")
                else:
                    texto += (f"\n\nNa loja oficial há um addon que trata disso: "
                              f"**{rec['nome']}** — {rec['descricao']}")
                etapas.meta["recomendacao"] = rec
                etapas.marcar("Recomendação de addon", {
                    "addon": rec["nome"], "ação": rec["acao"],
                    "palavras": ", ".join(rec["motivo"]) or "—", "pontuação": rec["pontuacao"]})
            etapas.marcar("Modo estrito", {"motivo": "nenhum candidato acima do limiar"})
            return texto, "desconhecido", []

        # 6b. Especificador que falta (2.7) -------------------------------------
        # "senha do BANCO" com só "senha do wifi" na base: o núcleo ("senha")
        # está no conhecimento, mas o que diferencia a pergunta ("banco") não.
        # Em vez de responder como se fosse a mesma coisa, avisa e mostra o
        # mais perto, marcado como "incerto" (o 👍/👎 nele ensina a busca).
        faltou = self._especificador_ausente(mensagem, aceitos[0].conhecimento)
        if faltou:
            etapas.marcar("Incerteza", {"faltou": faltou[1], "trecho": faltou[0],
                                        "conhecimento": self._titulo(aceitos[0].conhecimento)})

        # 7. Resposta ----------------------------------------------------------
        # Dicionário: se a pergunta é exatamente uma palavra com verbete, a
        # resposta junta TODOS os verbetes dessa palavra (ex.: "bué" em
        # Portugal e em Angola), um por parágrafo.
        verbetes = [c for c in aceitos if c.detalhes.get("verbete") == "palavra exata"]
        if verbetes and aceitos[0] in verbetes:
            etapas.marcar("Resposta · Dicionário", {"verbetes": len(verbetes)})
            docs = [c.conhecimento for c in verbetes]
            texto, ligados = self._teia_dos_verbetes(
                "\n\n".join(d["conteudo"] for d in docs), docs, consulta, resposta)
            return (nota_sentido + texto, "conhecimento",
                    [self._fonte(d) for d in [*docs, *ligados]])

        # Teia de porquês (2.0): o caminho a partir do melhor candidato.
        self.contexto.caminho = self.teia.percorrer(aceitos[0].conhecimento, consulta.radicais)
        if self.contexto.caminho is not None:
            etapas.marcar("Teia de porquês", self.contexto.caminho.explicacao())

        algoritmo_resposta = RESPOSTAS[resposta]
        gerada = algoritmo_resposta.responder(consulta, aceitos, self.contexto)
        etapas.marcar(f"Resposta · {algoritmo_resposta.titulo}", gerada.detalhes)

        por_id = {c.id: c.conhecimento for c in aceitos}
        if self.contexto.caminho is not None:   # fragmentos ligados pela teia também são fontes
            por_id.update({p.para["id"]: p.para for p in self.contexto.caminho.passos if p.para})
        fontes = [self._fonte(por_id[i]) for i in gerada.fontes if i in por_id]
        if faltou:
            aviso = (f"Não tenho nada sobre **{faltou[1]}**. O mais perto que tenho é sobre "
                     f"**{self._titulo(aceitos[0].conhecimento)}**:\n\n")
            return aviso + gerada.texto, "incerto", fontes
        return nota_sentido + gerada.texto, "conhecimento", fontes

    def _original_vence(self, consulta: Any, achou_reescrita: list[Candidato],
                        busca: str) -> str | None:
        """
        Palavras da pergunta que estão no título do 1º lugar da busca ORIGINAL
        e não estão no título do 1º da reescrita (ou None se não há, ou se as
        duas buscas concordam). Ver o passo 4d do _pipeline.
        """
        _, achou, _ = self.buscar(consulta, busca)
        if not achou or achou[0].id == achou_reescrita[0].id:
            return None
        # 2.22: a original segue o assunto da conversa e a reescrita foi para outro
        # (depois de uma lista em Python, "pegar os 3 primeiros caracteres" é fatiar
        # string, e não o LIMIT do SQL que o padrão "<n> primeiros" puxa).
        if self._assunto_anterior and self._segue_a_conversa(achou[0].conhecimento) \
                and not self._segue_a_conversa(achou_reescrita[0].conhecimento) \
                and not self._nomeia_o_assunto(consulta, achou_reescrita[0].conhecimento):
            return "assunto da conversa"
        if achou[0].confianca <= achou_reescrita[0].confianca:
            return None

        def do_titulo(c: Candidato) -> set[str]:
            return set(self.linguagem.processar(self._titulo(c.conhecimento),
                                                corrigir=False).radicais)
        so_da_original = (set(consulta.radicais) & do_titulo(achou[0])) - do_titulo(achou_reescrita[0])
        return ", ".join(sorted(so_da_original)) or None

    # Preposições que ligam um núcleo ao que o especifica: "senha DO banco".
    _LIGA_ESPECIFICADOR = {"de", "do", "da", "dos", "das"}
    # Palavras que vêm depois da preposição mas não especificam nada.
    _NAO_ESPECIFICA = {"cada", "outro", "outra", "outros", "outras", "todo", "toda", "todos",
                       "todas", "mesmo", "mesma", "algum", "alguma", "qualquer", "nenhum", "nenhuma",
                       # tempo: "sábado DE MANHÃ" diz quando, não qual
                       "manha", "tarde", "noite", "madrugada", "hoje", "ontem", "amanha"}

    def _especificador_ausente(self, mensagem: str, doc: dict[str, Any]) -> tuple[str, str] | None:
        """
        Procura na pergunta um "núcleo + de/do/da + especificador" ("conta de
        água", "placa da moto") em que o NÚCLEO está no conhecimento escolhido
        e o ESPECIFICADOR não. Devolve (trecho, especificador) ou None.

        "senha do banco" contra "A senha do wifi é…": senha ✓, banco ✗ → aviso.
        "senha do wifi" contra o mesmo: os dois estão → None (responde normal).
        Compara radicais, já com sinônimos e correções; artigo entre a
        preposição e o especificador é pulado ("preço de UM produto").

        Fato do dono: vale sempre. Conhecimento de addon: só se o núcleo
        está no TÍTULO (o conhecimento é sobre ele). Num conteúdo didático, o
        exemplo da pergunta ("tabela de PRODUTOS") não precisa estar no texto;
        já "código do ALARME" contra "o que é código limpo" merece o aviso.
        """
        proc = self.linguagem.processar(mensagem)
        tokens, radicais = proc.tokens, proc.radicais_todos
        if len(tokens) != len(radicais):
            return None
        texto = f"{doc.get('pergunta') or ''} {doc['conteudo']}"
        do_doc = set(self.linguagem.processar(texto, corrigir=False).radicais_todos)
        do_doc.update((doc.get("texto_busca") or "").split())
        vazias = self.linguagem.stopwords
        titulo = None
        if doc.get("addon_id"):
            titulo = set(self.linguagem.processar(self._titulo(doc), corrigir=False).radicais_todos)
        for i, t in enumerate(tokens[1:-1], start=1):
            if t not in self._LIGA_ESPECIFICADOR or tokens[i - 1] in vazias:
                continue
            j = i + 1
            while j < len(tokens) - 1 and tokens[j] in vazias:
                j += 1
            esp = tokens[j]
            if esp in vazias or esp in self._NAO_ESPECIFICA or len(esp) < 3 or esp.isdigit():
                continue
            if titulo is not None and radicais[i - 1] not in titulo:
                continue
            if radicais[i - 1] in do_doc and radicais[j] not in do_doc:
                return (" ".join(tokens[i - 1:j + 1]), self._palavra_original(mensagem, esp))
        return None

    @staticmethod
    def _palavra_original(mensagem: str, token: str) -> str:
        """A palavra como o dono escreveu ("água"), a partir do token normalizado ("agua")."""
        for palavra in re.findall(r"[\w-]+", mensagem):
            if remover_acentos(palavra.lower()) == token:
                return palavra
        return token

    def _atualizar_pelo_chat(self, aplicar: bool) -> str:
        """Verifica (e, se pedido, aplica) as atualizações do app e dos addons oficiais."""
        from aprendiz.aplicativo.atualizacao import Atualizador, ErroAtualizacao
        atualizador = Atualizador(self) if self.atualizador is None else self.atualizador
        try:
            achado = atualizador.verificar()
        except ErroAtualizacao as erro:
            return f"{erro} Confira a internet e tente de novo."
        app, addons = achado["app"], achado["addons"]
        linhas = []
        if not aplicar:
            if addons:
                linhas.append("Addons com versão nova na loja oficial:")
                linhas += [f"- **{a['nome']}**: {a['de']} → {a['para']}" for a in addons]
            else:
                linhas.append("Seus addons estão em dia com a loja oficial.")
            linhas.append(f"\nAprendiz: você está na **{app['atual']}**"
                          + (f"; a última é a **{app['ultima']}**." if app["nova"] else ", a mais recente."))
            if addons or app["nova"]:
                linhas.append("\nDiga **atualize** para eu aplicar.")
            return "\n".join(linhas)
        if addons:
            linhas.append("Addons:")
            for r in atualizador.atualizar_addons():
                linhas.append(f"- **{r['nome']}** {r['de']} → {r['para']}: "
                              + ("atualizado." if r["ok"] else f"não atualizei ({r['erro']})."))
        else:
            linhas.append("Seus addons já estavam em dia.")
        if app["nova"]:
            r = atualizador.atualizar_app()
            linhas.append(f"\nAprendiz {app['atual']} → {app['ultima']}: {r['mensagem']}")
            if not r["ok"] and r.get("pagina"):
                linhas.append(f"Página da versão nova: {r['pagina']}")
        else:
            linhas.append(f"\nO Aprendiz já está na versão mais recente ({app['atual']}).")
        return "\n".join(linhas)

    def _teia_dos_verbetes(self, texto: str, verbetes: list[dict], consulta,
                           resposta: str) -> tuple[str, list[dict]]:
        """
        Na resposta Trabalhada, o dicionário também segue a teia (2.0): a mesma
        ideia em outras variedades ("equivale") e a mesma palavra com outro
        sentido ("diferente-de"). Só os elos diretos (um verbete não tem cadeia
        de causas, tem vizinhos), e nada que já esteja na resposta ou que venha
        de um addon desativado.
        """
        if resposta != "trabalhada":
            return texto, []
        presentes = {v["id"] for v in verbetes}
        # Uma frase por verbete e relação, com os elos juntos. Com mais de um
        # sentido ("mina": moça no Brasil, filho em São Tomé), cada frase diz de qual.
        por_relacao: dict[tuple[int, str], list[str]] = {}
        ligados = []
        for i, doc in enumerate(verbetes):
            caminho = self.teia.percorrer(doc, consulta.radicais)
            for passo in (caminho.usados if caminho else []):
                if (passo.nivel != 1 or not passo.texto or passo.cortado == "fora"
                        or (passo.para is not None and passo.para["id"] in presentes)):
                    continue
                elos = por_relacao.setdefault((i, passo.relacao), [])
                if len(elos) >= MAX_ELOS_VERBETE:
                    continue
                elos.append(passo.texto)
                if passo.para is not None:
                    presentes.add(passo.para["id"])
                    ligados.append(passo.para)
        sentidos = [(lista_json(v, "traducoes") or [""])[0] for v in verbetes]
        varios = len(set(sentidos)) > 1
        frases = []
        for (i, relacao), elos in por_relacao.items():
            if varios and relacao == "equivale" and sentidos[i]:
                frases.append(f"No sentido de {sentidos[i]}: " + "; ".join(elos) + ".")
            else:
                frases.append(self.contexto.expressao.dizer(relacao, "; ".join(elos)))
        if not frases:
            return texto, []
        return texto + "\n\n" + " ".join(frases), ligados

    # ================================================================ JUNTAR (1.0)
    def _so_o_assunto(self, assunto: str, enxugar: bool = False):
        """
        O assunto processado. Com enxugar=True (e o addon de vetores), sem as
        palavras mais comuns da língua: "fazer um bolo" → "bolo".
        """
        proc = self.linguagem.processar(assunto)
        lexico = self.linguagem.lexico
        if enxugar and lexico.tem_vetores:
            fortes = [p for p in proc.conteudo if not lexico.frequente(p, PALAVRAS_COMUNS_ASSUNTO)]
            if fortes and len(fortes) < len(proc.conteudo):
                proc = self.linguagem.processar(" ".join(fortes))
        return proc if proc.radicais else None

    def _panorama(self, assunto: str, etapas: Etapas) -> tuple[str, str, list] | None:
        """
        Tudo o que a base sabe sobre um assunto, numa lista: os conhecimentos
        que têm TODAS as palavras do assunto. O que o dono ensinou vem primeiro.
        """
        # 1º o assunto inteiro ("acordo ortográfico"); se nada tiver TODAS as
        # palavras, o assunto enxuto ("o que tenho que fazer com o carro" → "carro").
        docs, proc = [], None
        for enxugar in (False, True):
            proc = self._so_o_assunto(assunto, enxugar)
            if proc is None:
                return None
            alvo = set(proc.radicais)
            for linha in self.banco.buscar_fts(" OR ".join(f'"{r}"' for r in alvo), 40):
                doc = self.banco.obter_conhecimento(linha["id"])
                if doc and doc.get("tipo") != "verbete" and alvo <= set(doc["texto_busca"].split()):
                    docs.append(doc)
            if docs:
                break
        docs = [{**d, "conteudo": self._visivel(d)} if protegido(d["conteudo"]) else d for d in docs]
        docs.sort(key=lambda d: bool(d.get("addon_id")))  # do dono primeiro (sort estável)
        etapas.marcar("Panorama", {"assunto": " ".join(proc.conteudo), "encontrou": len(docs)})
        if not docs:
            return None
        mostrados = docs[:MAX_ITENS_PANORAMA]
        # Como a pessoa escreveu (com acentos), sem o artigo do começo.
        nome = re.sub(r"^(?:o|a|os|as|um|uma|uns|umas)\s+", "", assunto.strip(" ?!.,"), flags=re.I)
        cabeca = (f"Sobre **{nome}**, encontrei isto:" if len(mostrados) > 1
                  else f"Sobre **{nome}**, encontrei uma coisa:")
        itens = [f"- **{_capitalizar(d['pergunta'])}:** {d['conteudo']}" if d.get("pergunta")
                 else f"- {d['conteudo']}" for d in mostrados]
        resto = len(docs) - len(mostrados)
        rodape = f"\n\n*E mais {resto}. Pergunte algo mais específico para ver.*" if resto else ""
        return cabeca + "\n\n" + "\n".join(itens) + rodape, "conhecimento", [self._fonte(d) for d in mostrados]

    def _composto(self, mensagem: str, busca: str, etapas: Etapas) -> tuple[str, str, list] | None:
        """
        Várias perguntas numa mensagem só. Cada parte é buscada sozinha; se
        pelo menos duas acham respostas DIFERENTES, a resposta junta todas.
        Se só uma acha, mas outra parte é claramente uma PERGUNTA ("qual…",
        "quando…"), entrega o que existe e diz o que faltou.
        """
        partes = [p.strip(" ?!.,") for p in _DIVISOR_COMPOSTO.split(mensagem)]
        partes = [p for p in partes if p][:MAX_PARTES_COMPOSTO]
        if len(partes) < 2:
            return None
        achados, faltaram, vistos = [], [], set()
        for parte in partes:
            proc = self.linguagem.processar(parte)
            if not proc.conteudo:
                continue
            _, aceitos, _ = self.buscar(proc, busca)
            if aceitos and aceitos[0].id not in vistos:
                vistos.add(aceitos[0].id)
                achados.append((parte, aceitos[0].conhecimento))
            elif not aceitos and _PARTE_PERGUNTA.match(normalizar(parte)):
                faltaram.append(parte)
        if len(achados) < (1 if faltaram else 2):
            return None
        etapas.marcar("Pedido composto", {"partes": [p for p, _ in achados], "faltaram": faltaram})
        texto = "\n\n".join(f"**{_capitalizar(p)}?**\n{d['conteudo']}" for p, d in achados)
        if faltaram:
            texto += "\n\n*Ainda não fui ensinado sobre: " + "; ".join(faltaram) + ".*"
        return texto, "conhecimento", [self._fonte(d) for _, d in achados]

    # ================================================================ DIÁLOGO
    def _dialogo(self, mensagem: str, consulta, busca: str, resposta: str, etapas: Etapas,
                 contexto: dict[str, Any], profundidade: int):
        """
        Etapa de diálogo. Devolve ((texto, tipo, fontes) ou None, leitura).
        Quando a mensagem tem um cumprimento na frente ou é a continuação da
        pergunta anterior, o pipeline roda de novo com a mensagem tratada, e
        a resposta ganha o cumprimento na frente.
        """
        if self._dono_ensinou_exatamente(consulta):
            return None, None  # o que o dono ensinou vale mais
        leitura = self.dialogo.ler(mensagem, consulta.tokens)
        anterior = contexto.get("pergunta")
        tokens_resto = self.linguagem.processar(leitura.resto).tokens if leitura.abertura else consulta.tokens
        leitura.continuacao = self.dialogo.continuar(tokens_resto, leitura.resto, anterior,
                                                     self.compreensao)
        etapas.marcar("Diálogo", leitura.como_dict())

        def com_abertura(resultado):
            texto, tipo, fontes = resultado
            return (f"{leitura.abertura} {texto}" if leitura.abertura else texto), tipo, fontes

        # Continuação: "e em Portugal?" → a pergunta anterior reescrita.
        if leitura.continuacao:
            etapas.meta["entendida"] = leitura.continuacao
            texto, tipo, fontes = self._pipeline(leitura.continuacao, busca, resposta, etapas,
                                                 contexto, profundidade + 1)
            return com_abertura((f"*Entendi: “{leitura.continuacao}”.*\n\n{texto}", tipo, fontes)), leitura

        ato = leitura.ato
        acao = ato["acao"] if ato else None
        tem_assunto = bool(leitura.assunto_real)
        if acao in ("crise", "acolher"):
            etapas.marcar(f"Diálogo · {ato['id']}", {"ação": acao})
            return (self.dialogo.texto(ato, mensagem, leitura.assunto), "dialogo", []), leitura
        if acao == "convidar" and not tem_assunto:
            etapas.marcar(f"Diálogo · {ato['id']}", {"ação": acao})
            return com_abertura((self.dialogo.texto(ato, mensagem), "dialogo", [])), leitura
        if acao in SO_SEM_ASSUNTO and not tem_assunto:
            return com_abertura(self._ato_de_contexto(ato, mensagem, busca, resposta, etapas,
                                                      contexto, profundidade)), leitura
        if acao == "opinar":
            return com_abertura(self._opinar(ato, mensagem, leitura, busca, resposta, etapas,
                                             contexto, profundidade)), leitura

        # Pedido COM assunto ("consegue me ajudar com a senha do wifi?") ou
        # cumprimento + pergunta: segue com o que interessa.
        if acao == "convidar" and leitura.assunto and leitura.vago and ato.get("assunto_vago"):
            etapas.marcar(f"Diálogo · {ato['id']}", {"ação": acao, "assunto vago": leitura.assunto})
            return com_abertura((self.dialogo.texto(ato, mensagem, leitura.assunto, vago=True),
                                 "dialogo", [])), leitura
        if acao == "convidar" and leitura.assunto:
            return com_abertura(self._pipeline(leitura.pergunta or leitura.assunto, busca,
                                               resposta, etapas, contexto, profundidade + 1)), leitura
        if leitura.abertura and leitura.resto:
            etapas.meta.setdefault("entendida", leitura.resto)
            return com_abertura(self._pipeline(leitura.resto, busca, resposta, etapas,
                                               contexto, profundidade + 1)), leitura
        return None, leitura

    def _ato_de_contexto(self, ato: dict, mensagem: str, busca: str, resposta: str,
                         etapas: Etapas, contexto: dict[str, Any], profundidade: int):
        """Atos que reagem à resposta anterior: não entendi, não era isso, sim, não."""
        acao = ato["acao"]
        anterior = contexto.get("resposta") or {}
        meta = anterior.get("meta") or {}
        etapas.marcar(f"Diálogo · {ato['id']}", {
            "ação": acao, "resposta anterior": meta.get("tipo") or "nenhuma"})
        padrao = (self.dialogo.texto(ato, mensagem), "dialogo", [])

        # 2.0: com teia, "não entendi" vai mais FUNDO em vez de repetir o texto.
        # Se a resposta anterior não explicou os porquês, explica; se já
        # explicou, desce até a BASE: o que é cada conceito em que ela se apoiou.
        if acao == "reformular" and meta.get("tipo") == "conhecimento" and meta.get("fontes"):
            fundo = self._explicar_mais_fundo(meta, mensagem, etapas)
            if fundo:
                return fundo
        if acao == "reformular" and meta.get("tipo") == "conhecimento" and meta.get("fontes"):
            # A resposta anterior pode ter sido um resumo (Direta/Extrativa):
            # mostra o texto inteiro de onde ela saiu, se ele trouxer algo a mais.
            ja_dito = anterior.get("texto") or ""
            partes, fontes, origem = [], [], []
            for f in meta["fontes"][:2]:
                c = self.banco.obter_conhecimento(f["id"])
                if not c:
                    continue
                fontes.append(self._fonte(c))
                origem.append(f"**{f['titulo']}**" + (f" (addon {f['addon']})" if f.get("addon") else ""))
                visivel = self._visivel(c)
                if visivel.strip() not in ja_dito:
                    partes.append(visivel)
            if partes:
                texto = ("Vou mostrar de outro jeito: este é o texto completo de onde tirei a "
                         "resposta.\n\n" + "\n\n".join(partes)
                         + "\n\nSe ainda não ficou claro, me diga qual parte e eu procuro de novo.")
                return texto, "conhecimento", fontes
            if origem:
                return (self.dialogo.texto(ato, mensagem) + "\n\nA resposta anterior já era o "
                        "texto inteiro que eu tenho, e veio de " + ", ".join(origem) + "."), \
                    "dialogo", fontes
        if acao == "reformular" and meta.get("tipo") == "desconhecido":
            return ("Eu quis dizer que ainda não aprendi nada sobre isso: não está no que você "
                    "me ensinou nem nos addons ativos. Se você souber a resposta, clique em "
                    "**Ensinar isso** e eu passo a saber."), "dialogo", []

        if acao == "outras_opcoes" and anterior:
            # 2.6: "não era isso" também é uma avaliação (👎) da resposta anterior.
            if meta.get("tipo") in ("conhecimento", "incerto") and meta.get("fontes") \
                    and contexto.get("pergunta"):
                self._avaliar_fonte(contexto["pergunta"], meta["fontes"][0]["id"], False,
                                    "nao_era_isso")
            usados = {f["id"] for f in meta.get("fontes") or []}
            busca_anterior = next((e for e in (meta.get("explicacao") or {}).get("etapas", [])
                                   if e["nome"].startswith("Busca")), None)
            outros = [c["titulo"] for c in (busca_anterior or {}).get("dados", {}).get("candidatos", [])
                      if c["id"] not in usados][:4]
            texto = ("Desculpe, então não acertei. Se você souber a resposta certa, clique em "
                     "**Corrigir** embaixo da minha resposta: a correção vira um ensinamento.")
            if outros:
                texto = ("Desculpe! Talvez você estivesse procurando um destes:\n\n"
                         + "\n".join(f"- {t}" for t in outros) + "\n\n" + texto.split(". ", 1)[1])
            return texto, "dialogo", []

        rec = meta.get("recomendacao")
        if acao == "confirmar" and rec and rec.get("acao") == "ativar" and contexto.get("pergunta"):
            self.definir_addon_ativo(rec["id"], True)
            pergunta = contexto["pergunta"]
            etapas.marcar("Diálogo · ativar addon", {"addon": rec["nome"]})
            texto, tipo, fontes = self._pipeline(pergunta, busca, resposta, etapas,
                                                 {"pergunta": None, "resposta": None},
                                                 profundidade + 1)
            return (f"Ativei o addon **{rec['nome']}**. Sobre “{pergunta}”:\n\n{texto}",
                    tipo, fontes)
        if acao == "negar" and rec:
            return "Tudo bem, deixei como está. Se precisar, é só perguntar.", "dialogo", []
        return padrao

    def _opinar(self, ato: dict, mensagem: str, leitura, busca: str, resposta: str,
                etapas: Etapas, contexto: dict[str, Any], profundidade: int):
        """
        "O que você acha de X?": o Aprendiz não tem opinião própria e diz isso
        com franqueza; em seguida mostra o que SABE sobre X (se souber).
        Sem assunto ("o que você acha?"), o assunto é a pergunta anterior.
        """
        assunto = leitura.assunto if leitura.assunto_real else None
        if not assunto and contexto.get("pergunta"):
            assunto = contexto["pergunta"]
        etapas.marcar(f"Diálogo · {ato['id']}", {"ação": "opinar", "assunto": assunto or "—"})
        texto = self.dialogo.texto(ato, mensagem, assunto)
        if not assunto:
            return texto, "dialogo", []
        # Opinião sobre um tema aberto ("o que você acha da vida?"): é uma pergunta
        # reflexiva, e não uma busca pela palavra "vida" na base.
        for forma in (assunto, f"o que é a {assunto}", f"o que é o {assunto}"):
            tema = self.dialogo.ler(forma, self.linguagem.processar(forma).tokens)
            if tema.ato and tema.ato["acao"] == "refletir":
                etapas.marcar("Diálogo · reflexão", {"ato": tema.ato["id"], "tema": assunto})
                return self.dialogo.texto(tema.ato, mensagem, assunto), "dialogo", []
        sub = Etapas()
        achado, tipo, fontes = self._pipeline(assunto, busca, resposta, sub,
                                              {"pergunta": None, "resposta": None},
                                              MAX_PROFUNDIDADE)  # sem diálogo de novo
        etapas.lista.extend(sub.lista)
        if tipo == "conhecimento":
            return f"{texto}\n\nO que eu sei sobre **{assunto}**:\n\n{achado}", tipo, fontes
        return (f"{texto}\n\nE sobre **{assunto}** ainda não aprendi nada. Se quiser, me conte "
                "o que você pensa: escreva `anote: ...` e eu guardo."), "dialogo", []

    # ================================================================ REVISÃO
    def normas_disponiveis(self) -> list[dict[str, Any]]:
        """Normas dos addons ativos (para a interface e a configuração)."""
        return sorted((n.resumo() for n in self.revisor.normas().values()),
                      key=lambda n: n["nome"])

    def revisar_texto(self, texto: str, norma_id: str | None = None) -> dict[str, Any]:
        """Revisão pedida pela interface (tela Revisar texto)."""
        texto = (texto or "").strip()
        if not texto:
            raise ValueError("Escreva um texto para revisar.")
        norma, motivo = self.revisor.escolher(
            norma_id or None, texto=texto,
            padrao=self.configuracoes.valor("revisao.norma") or None)
        if not norma:
            raise ValueError("Nenhum addon de norma está ativo. Instale um dos addons de "
                             "português da loja oficial (Brasil, Portugal, Angola…).")
        resultado = self.revisor.revisar(texto, norma)
        resultado["motivo"] = motivo
        return resultado

    def _ponte(self, mensagem: str, contexto: dict[str, Any],
               etapas: Etapas) -> tuple[str, str, list] | None:
        """
        Uma volta da Ponte Jano: reconhece o comando (ou a resposta a uma
        pergunta anterior da ponte), pergunta o que falta, pede confirmação
        quando a ação grava algo e, por fim, chama a ferramenta. Uma frase com
        dois ou três comandos ("adiciona o café e calcula a nota") executa um
        depois do outro (2.15).
        """
        ferramenta = contexto["ferramenta"]
        self.ponte.frases_do_dono = self._frases_da_ponte()
        lista = self.ponte.o_que_posso_pedir(mensagem, ferramenta)
        if lista:
            etapas.marcar("Ponte", {"ferramenta": ferramenta, "situacao": "o que posso pedir"})
            return lista, "ferramenta", []
        anterior = (((contexto.get("resposta") or {}).get("meta") or {}).get("ponte") or {})
        frases = self._ponte_frases(mensagem, ferramenta, anterior, etapas)
        if frases:
            return frases, "ferramenta", []
        fila: list[PedidoPonte] = []
        pedido: PedidoPonte | str | None = None
        if (anterior.get("pendente") or {}).get("ferramenta") == ferramenta:
            pedido = self.ponte.continuar(PedidoPonte.de_dict(anterior["pendente"]), mensagem,
                                          bool(anterior.get("confirmar")))
            if pedido == "cancelado":
                etapas.marcar("Ponte", {"ferramenta": ferramenta, "cancelado": True})
                resto = len(anterior.get("fila") or [])
                return "Tudo bem, não fiz nada." + (
                    f" Também deixei de lado {'o outro pedido' if resto == 1 else f'os outros {resto} pedidos'} da frase."
                    if resto else ""), "ferramenta", []
            if pedido is not None:
                fila = [PedidoPonte.de_dict(d) for d in anterior.get("fila") or []]
        repeticao = False
        if pedido is None:
            # Vários comandos na frase vêm antes da frase inteira: lida inteira, "adiciona o café e
            # calcula a nota" viraria só "calcula a nota".
            varios = self.ponte.dividir(mensagem, ferramenta)
            inteira = self.ponte.interpretar(mensagem, ferramenta)
            # A divisão só vale se não deixar mais coisa faltando do que a frase lida inteira.
            if varios and (inteira is None or sum(len(p.falta) for p in varios) <= len(inteira.falta)):
                pedido, fila = varios[0], varios[1:]
            else:
                pedido = inteira
        if pedido is None and (anterior.get("ultimo") or {}).get("ferramenta") == ferramenta:
            # "de novo", "agora para 01/01/2028", "e com o chocolate?" (2.14)
            pedido = self.ponte.repetir(PedidoPonte.de_dict(anterior["ultimo"]), mensagem)
            repeticao = pedido is not None
        if pedido is None:
            return None

        textos: list[str] = []
        tipo = "ferramenta"
        sozinho = not fila
        while True:
            texto, tipo, situacao = self._executar_pedido(pedido, ferramenta, etapas, repeticao,
                                                          numero=len(textos) + 1 if (fila or textos) else 0)
            textos.append(texto)
            if situacao == "pendente":
                if fila:     # a pergunta (o que falta, confirmação, opções) segura o resto da frase
                    etapas.meta["ponte"]["fila"] = [p.como_dict() for p in fila]
                break
            if situacao == "falhou" and fila:
                nomes = ", ".join(f"**{p.acao}**" for p in fila)
                textos.append(f"Como este passo não deu certo, não segui com: {nomes}.")
                break
            if not fila:
                # Pedido reconhecido logo depois de uma frase que o Aprendiz não entendeu: talvez fosse o
                # mesmo pedido, dito do jeito da pessoa. Oferece aprender (2.16).
                oferta = self._oferecer_frase(contexto, pedido, situacao, sozinho, repeticao)
                if oferta:
                    textos.append(oferta[0])
                    etapas.meta["ponte"]["aprender"] = oferta[1]
                break
            pedido, fila, repeticao = fila[0], fila[1:], False
        return "\n\n".join(textos), tipo, []

    # ------------------------------------------------------------ frases do dono (2.16)
    _ENSINAR_FRASE = re.compile(
        r"^\s*(?:quando|se)\s+eu\s+(?:disser|falar|pedir|escrever)\s+[\"“']?(?P<frase>.+?)[\"”']?\s*,\s*"
        r"(?:é|e|quer dizer|quero dizer|significa|faça|faca|faz|entenda)\s+[\"“']?(?P<comando>.+?)[\"”']?\s*[.!]?$",
        re.IGNORECASE)
    _ESQUECER_FRASE = re.compile(r"^\s*(?:esquece|esqueça|esqueca)\s+a\s+frase\s+[\"“']?(?P<frase>.+?)[\"”']?\s*[.!]?$",
                                 re.IGNORECASE)
    _ACEITAR = {"aprenda", "aprende", "sim aprenda", "sim aprende", "pode aprender", "sim pode aprender", "aprenda sim"}
    _LISTAR = {"quais frases voce aprendeu", "quais frases voce aprendeu aqui", "frases aprendidas",
               "que frases voce aprendeu", "o que voce aprendeu aqui"}

    def _frases_da_ponte(self) -> dict[str, dict[str, list[str]]]:
        try:
            dados = json.loads(self.banco.obter_meta("ponte.frases") or "{}")
        except ValueError:
            return {}
        return dados if isinstance(dados, dict) else {}

    def _guardar_frases_da_ponte(self, dados: dict[str, dict[str, list[str]]]) -> None:
        self.banco.definir_meta("ponte.frases", json.dumps(dados, ensure_ascii=False))

    def _aprender_frase(self, ferramenta: str, acao: str, frase: str) -> None:
        frase = frase.strip(" ?!.")
        dados = self._frases_da_ponte()
        # A frase passa a ser só desta ação (se antes era de outra, sai de lá).
        for lista in dados.get(ferramenta, {}).values():
            if frase in lista:
                lista.remove(frase)
        dados.setdefault(ferramenta, {}).setdefault(acao, []).append(frase)
        self._guardar_frases_da_ponte(dados)

    def _ponte_frases(self, mensagem: str, ferramenta: str, anterior: dict[str, Any],
                      etapas: Etapas) -> str | None:
        """Ensinar, aceitar, listar e esquecer frases do dono para os comandos da ferramenta."""
        chave = normalizar(mensagem).strip(" ?!.,")
        oferta = anterior.get("aprender") or {}
        if oferta.get("ferramenta") == ferramenta and chave in self._ACEITAR:
            self._aprender_frase(ferramenta, oferta["acao"], oferta["frase"])
            etapas.marcar("Ponte", {"ferramenta": ferramenta, "aprendeu": oferta})
            return f"Combinado: daqui em diante, *{oferta['frase']}* é **{oferta['acao']}**."
        m = self._ENSINAR_FRASE.match(mensagem)
        if m:
            comando = self.ponte.interpretar(m["comando"], ferramenta)
            if comando is None:
                return (f"Não reconheci *{m['comando']}* como um comando desta ferramenta. Use uma das frases de "
                        "*o que posso pedir aqui?* depois da vírgula.")
            self._aprender_frase(ferramenta, comando.acao, m["frase"])
            etapas.marcar("Ponte", {"ferramenta": ferramenta, "aprendeu": {"frase": m["frase"], "acao": comando.acao}})
            return (f"Combinado: quando você disser *{m['frase'].strip(' ?!.')}*, eu faço **{comando.acao}**. "
                    "Para desfazer: *esquece a frase …*.")
        m = self._ESQUECER_FRASE.match(mensagem)
        if m:
            alvo = normalizar(m["frase"]).strip(" ?!.")
            dados = self._frases_da_ponte()
            for lista in dados.get(ferramenta, {}).values():
                for f in list(lista):
                    if normalizar(f) == alvo:
                        lista.remove(f)
                        self._guardar_frases_da_ponte(dados)
                        return f"Esqueci a frase *{f}*."
            return f"Não aprendi nenhuma frase *{m['frase']}* aqui."
        if chave in self._LISTAR:
            aprendidas = {a: l for a, l in self._frases_da_ponte().get(ferramenta, {}).items() if l}
            if not aprendidas:
                return ("Ainda não aprendi frases suas aqui. Ensine assim: *quando eu disser fecha a conta, é "
                        "calcula a nota*.")
            linhas = [f"- **{a}**: " + ", ".join(f"*{f}*" for f in l) for a, l in aprendidas.items()]
            return "Frases que aprendi com você nesta ferramenta:\n" + "\n".join(linhas)
        return None

    def _oferecer_frase(self, contexto: dict[str, Any], pedido: PedidoPonte, situacao: str,
                        sozinho: bool, repeticao: bool) -> tuple[str, dict[str, str]] | None:
        resposta = contexto.get("resposta") or {}
        frase = (contexto.get("pergunta") or "").strip()
        if (situacao != "feito" or not sozinho or repeticao or not frase
                or (resposta.get("meta") or {}).get("tipo") != "desconhecido"):
            return None
        chave = normalizar(frase)
        if "?" in frase or len(chave.split()) > 8 or re.match(
                r"(?:o que|como|por que|porque|qual|quais|quando|onde|quanto|quem)\b", chave):
            return None
        return (f"*Antes você escreveu “{frase}”. Se era este mesmo pedido, diga **aprenda** e da próxima vez "
                "eu entendo assim.*",
                {"ferramenta": pedido.ferramenta, "acao": pedido.acao, "frase": frase})

    def _executar_pedido(self, pedido: PedidoPonte, ferramenta: str, etapas: Etapas,
                         repeticao: bool, numero: int = 0) -> tuple[str, str, str]:
        """
        Um pedido da ponte: pergunta o que falta, pede confirmação ou chama a
        ferramenta. Devolve (texto, tipo, situação), com situação "feito",
        "pendente" (esperando a pessoa) ou "falhou". `numero` > 0 numera os
        passos de uma frase com vários comandos.
        """
        passo = f"**{numero}.** " if numero else ""
        info = {"ferramenta": ferramenta, **pedido.como_dict()}
        if pedido.falta:
            etapas.marcar("Ponte", {**info, "situacao": "falta informação"})
            etapas.meta["ponte"] = {"pendente": pedido.como_dict()}
            return passo + self.ponte.pergunta_falta(pedido), "ferramenta", "pendente"
        if self.ponte.precisa_confirmar(pedido) and not pedido.confirmado:
            etapas.marcar("Ponte", {**info, "situacao": "aguardando confirmação"})
            etapas.meta["ponte"] = {"pendente": pedido.como_dict(), "confirmar": True}
            acao = self.ponte.acao(ferramenta, pedido.acao) or {}
            texto = f"Vou executar **{pedido.acao}**"
            if acao.get("descricao"):
                texto += f": {acao['descricao']}"
            valores = ", ".join(f"{k} = {v}" for k, v in pedido.parametros.items())
            if valores:
                texto += f"\nCom {valores}."
            return passo + texto + "\nConfirma? (sim/não)", "ferramenta", "pendente"
        # O pedido executado fica guardado para "de novo" e "agora para 2028" (2.14),
        # mesmo quando falha: "não, era 01/03/2027" corrige o que deu errado.
        ultimo = {**pedido.como_dict(), "confirmado": False, "falta": []}
        aviso = ""
        if repeticao:
            valores = ", ".join(f"{k} = {v}" for k, v in pedido.parametros.items())
            aviso = f"*Refiz **{pedido.acao}**" + (f" com {valores}" if valores else "") + ".*\n\n"
        try:
            retorno = self.ponte.chamar(pedido)
        except ErroPonte as erro:
            etapas.marcar("Ponte", {**info, "erro": erro.codigo})
            etapas.meta["ponte"] = {"ultimo": ultimo}
            return passo + erro.mensagem, "ferramenta", "falhou"

        etapas.marcar("Ponte", {**info, "ok": bool(retorno.get("ok")), "repeticao": repeticao})
        if retorno.get("ok"):
            etapas.meta["ponte"] = {"resultado": retorno.get("resultado"), "ultimo": ultimo}
            return passo + aviso + (retorno.get("mensagem") or "Feito."), "ferramenta", "feito"
        erro = retorno.get("erro") or {}
        # A ferramenta pede para escolher ("chocolate em barra ou bombom?").
        if erro.get("opcoes") and erro.get("campo"):
            pedido.parametros.pop(erro["campo"], None)
            pedido.falta = [erro["campo"]]
            etapas.meta["ponte"] = {"pendente": pedido.como_dict()}
            opcoes = "\n".join(f"- {o}" for o in erro["opcoes"])
            return passo + f"{erro.get('mensagem') or 'Qual delas?'}\n\n{opcoes}", "ferramenta", "pendente"
        etapas.meta["ponte"] = {"ultimo": ultimo}
        return passo + (erro.get("mensagem") or "A ferramenta não conseguiu executar."), "erro", "falhou"

    def _revisao(self, pedido, consulta, etapas: Etapas) -> tuple[str, str, list] | None:
        """Atende um pedido de revisão; None = deixa o pipeline seguir."""
        if not pedido.explicito and self._dono_ensinou_exatamente(consulta):
            return None
        texto_base = pedido.texto or " ".join(pedido.opcoes)
        norma, motivo = self.revisor.escolher(
            texto_norma=pedido.norma_texto, texto=texto_base,
            padrao=self.configuracoes.valor("revisao.norma") or None)
        if norma is None:
            if not pedido.explicito:
                return None
            etapas.marcar("Revisão", {**pedido.como_dict(), "norma": "nenhuma ativa"})
            return MSG_SEM_NORMA, "revisao", []
        aviso = ""
        if pedido.norma_texto and motivo != "pedida":
            aviso = f"*Não tenho a norma “{pedido.norma_texto}”; usei {norma.nome}.*\n\n"

        if pedido.acao == "grafar":
            return self._grafar(pedido, etapas)

        if pedido.acao == "comparar":
            opcoes = self.revisor.comparar(pedido.opcoes, norma)
            etapas.marcar("Revisão", {**pedido.como_dict(), "norma": norma.nome,
                                      "certas": [o["opcao"] for o in opcoes if o["certa"]]})
            return aviso + revisao.descrever_comparacao(opcoes, norma.resumo()), "revisao", []

        resultado = self.revisor.revisar(pedido.texto, norma)
        etapas.meta["revisao"] = {**resultado, "motivo": motivo}
        etapas.marcar("Revisão", {**pedido.como_dict(), "norma": norma.nome, "motivo": motivo,
                                  "apontamentos": len(resultado["apontamentos"])})
        return aviso + revisao.descrever(resultado, motivo), "revisao", []

    def _grafar(self, pedido, etapas: Etapas) -> tuple[str, str, list] | None:
        """'como se escreve económico?' → a grafia em cada norma ativa."""
        grafias = self.revisor.grafar(pedido.texto)
        ativas = self.revisor.normas()
        pedida = self.revisor.resolver_norma(pedido.norma_texto) if pedido.norma_texto else None
        etapas.marcar("Revisão", {**pedido.como_dict(), "normas": len(grafias)})
        if not any(grafias.values()):
            return None                       # deixa a busca tentar (talvez o dono ensinou)
        if pedida and grafias.get(pedida.id):
            formas = " ou ".join(f"**{f}**" for f in grafias[pedida.id])
            texto = f"Na norma **{pedida.nome}**, escreve-se {formas}."
            outras = {i: f for i, f in grafias.items() if i != pedida.id and f}
            if outras:
                texto += "\n\nNas outras normas instaladas:\n\n" + "\n".join(
                    f"- **{ativas[i].nome}:** {' ou '.join(f)}"
                    for i, f in sorted(outras.items(), key=lambda par: ativas[par[0]].nome))
            return texto, "revisao", []
        linhas = [f"- **{ativas[i].nome}:** " + (" ou ".join(f"**{x}**" for x in f)
                                                 if f else "não encontrei")
                  for i, f in sorted(grafias.items(), key=lambda par: ativas[par[0]].nome)]
        return f"Como se escreve *{pedido.texto}*:\n\n" + "\n".join(linhas), "revisao", []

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
                   if c.confianca >= folga(c) * limiar and self._cobre_palavra_forte(consulta, c)]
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

    def corrigir(self, mensagem_id: str, resposta_correta: str) -> dict[str, Any]:
        """
        O dono corrigiu uma resposta: a pergunta original + a resposta certa
        viram um novo par pergunta/resposta. Assim o erro não se repete.
        """
        msg = self.banco.obter_mensagem(mensagem_id)
        if not msg or msg["papel"] != "assistente":
            raise ValueError("Mensagem não encontrada.")
        meta = msg["meta"] or {}
        pergunta = meta.get("pergunta")
        if not pergunta:
            raise ValueError("Não encontrei a pergunta original desta resposta.")

        # Se a resposta errada veio de um par pergunta/resposta cuja pergunta é
        # a mesma (ignorando acentos e maiúsculas), atualizamos esse par em vez
        # de criar um duplicado que "competiria" com ele na busca.
        alvo, sensivel = None, False
        chave = " ".join(self.linguagem.processar(pergunta, corrigir=False).radicais)
        for fonte in meta.get("fontes", []):
            c = self.banco.obter_conhecimento(fonte["id"])
            if c and c["pergunta"] and " ".join(
                    self.linguagem.processar(c["pergunta"], corrigir=False).radicais) == chave:
                alvo, sensivel = c["id"], protegido(c["conteudo"])   # do cofre, continua no cofre
                break

        c = self.ensinar(resposta_correta, pergunta=pergunta, origem="correcao", id=alvo,
                         sensivel=sensivel)
        # 2.6: a correção também ensina a busca: o novo era o certo e o que
        # tinha respondido (se era outro conhecimento) era o errado.
        self._avaliar_fonte(pergunta, c["id"], True, "correcao", treinar=False)
        fontes = meta.get("fontes") or []
        if fontes and fontes[0]["id"] != c["id"]:
            self._avaliar_fonte(pergunta, fontes[0]["id"], False, "correcao", treinar=False)
        self.ajustar_pessoal()
        meta["corrigida_por"] = c["id"]
        self.banco.atualizar_meta_mensagem(mensagem_id, meta)
        return c

    # ================================================================ AJUSTE PESSOAL (2.6)
    CHAVE_AJUSTE = ajuste_pessoal.CHAVE_META
    TREINAR_A_CADA = 5            # avaliações novas entre um treino e outro

    def avaliar(self, mensagem_id: str, util: bool) -> dict[str, Any]:
        """👍 / 👎 numa resposta: guarda o exemplo e, de tempos em tempos, treina."""
        msg = self.banco.obter_mensagem(mensagem_id)
        if not msg or msg["papel"] != "assistente":
            raise ValueError("Mensagem não encontrada.")
        meta = msg["meta"] or {}
        if meta.get("tipo") not in ("conhecimento", "incerto") or not meta.get("fontes") \
                or not meta.get("pergunta"):
            raise ValueError("Só dá para avaliar respostas que vieram de um conhecimento.")
        self._avaliar_fonte(meta["pergunta"], meta["fontes"][0]["id"], util,
                            "util" if util else "nao_util", treinar=False)
        meta["avaliacao"] = "util" if util else "nao_util"
        self.banco.atualizar_meta_mensagem(mensagem_id, meta)
        self.ajustar_pessoal()
        return {"avaliacao": meta["avaliacao"], "ajuste": self.estado_ajuste()}

    def _avaliar_fonte(self, pergunta: str, conhecimento_id: str, certo: bool, origem: str,
                       treinar: bool = True) -> None:
        self.banco.registrar_avaliacao(pergunta, conhecimento_id, certo, origem)
        if treinar:
            self.ajustar_pessoal()

    def ajustar_pessoal(self, forcar: bool = False) -> dict[str, Any] | None:
        """
        Treina o ajuste pessoal quando há avaliações novas suficientes (ou
        sempre, com forcar). Grava no banco e passa a usar na hora.
        """
        contagem = self.banco.contar_avaliacoes()
        atual = self.contexto.modelo_calibrado or {}
        ultima = int(self.banco.obter_meta("calibrado.pessoal.ultima") or 0)
        novas = self._avaliacoes_desde(ultima)
        if not forcar and novas < self.TREINAR_A_CADA:
            return atual.get("pessoal")
        calibrado = BUSCAS["calibrado"]
        # A âncora é o ajuste de um addon ativo, se houver (2.6b): quem
        # instalou o ajuste de outra máquina continua a partir dele.
        de_addon = self._ajuste_de_addon()
        modelo = ajuste_pessoal.ajustar(
            self.banco.listar_avaliacoes(ajuste_pessoal.MAX_AVALIACOES),
            lambda pergunta: calibrado.sinais(self.linguagem.processar(pergunta), self.contexto),
            de_addon or calibrado_pesos.MODELO, agora_iso())
        self.banco.definir_meta("calibrado.pessoal.ultima", str(contagem["ultima"]))
        if modelo is None:
            return None
        modelo["pessoal"]["ancora"] = (de_addon or {}).get("pessoal", {}).get("addon") or "oficial"
        self.banco.definir_meta(self.CHAVE_AJUSTE, json.dumps(modelo, ensure_ascii=False))
        self.contexto.modelo_calibrado = modelo
        return modelo["pessoal"]

    def _avaliacoes_desde(self, ultima: int) -> int:
        return self.banco.contar_avaliacoes(desde=ultima)["total"]

    def _carregar_ajuste(self) -> None:
        """
        Escolhe o modelo da Calibrada em uso. Vale o primeiro que existir:
        o ajuste do DONO, o de um addon ativo (o mais novo) ou o oficial.
        Um ajuste que não serve mais ao modelo oficial é descartado.
        """
        # Treino oficial novo, com outros sinais: o ajuste antigo é ignorado.
        modelo = ajuste_pessoal.do_banco(self.banco, calibrado_pesos.MODELO)
        self.contexto.modelo_calibrado = modelo or self._ajuste_de_addon()

    def _ajuste_de_addon(self) -> dict[str, Any] | None:
        """O ajuste (ajuste.json) do addon ativo mais novo, já como modelo completo."""
        for addon_id, dados in reversed(self.banco.recursos_ativos("ajuste.json")):
            ajuste = json.loads(dados)
            modelo = {**calibrado_pesos.MODELO, "pesos": ajuste["pesos"], "vies": ajuste["vies"],
                      "pessoal": {**(ajuste.get("resumo") or {}), "addon": addon_id}}
            if ajuste_pessoal.compativel(modelo, calibrado_pesos.MODELO):
                return modelo
        return None

    def voltar_ao_oficial(self, apagar_avaliacoes: bool = False) -> dict[str, Any]:
        """Desliga o ajuste pessoal (a Calibrada volta aos pesos oficiais)."""
        self.banco.definir_meta(self.CHAVE_AJUSTE, "")
        self.banco.definir_meta("calibrado.pessoal.ultima",
                                str(self.banco.contar_avaliacoes()["ultima"]))
        if apagar_avaliacoes:
            self.banco.apagar_avaliacoes()
        self._carregar_ajuste()   # sobra o de um addon ativo, se houver
        return self.estado_ajuste()

    def estado_ajuste(self) -> dict[str, Any]:
        """Resumo para a tela: avaliações, se o ajuste está ativo e o que mudou."""
        contagem = self.banco.contar_avaliacoes()
        modelo = self.contexto.modelo_calibrado
        resumo = (modelo or {}).get("pessoal") or {}
        return {
            "avaliacoes": {k: contagem[k] for k in ("total", "certos", "errados")},
            # De quem é o ajuste em uso: "dono", o id de um addon ou None (oficial).
            "origem": (resumo.get("addon") or "dono") if modelo else None,
            "minimo": ajuste_pessoal.MIN_AVALIACOES,
            "treinar_a_cada": self.TREINAR_A_CADA,
            "ativo": bool(modelo),
            "resumo": (modelo or {}).get("pessoal"),
            "busca_em_uso": self.configuracoes.efetivas()["busca.padrao"]["valor"],
        }

    # ================================================================ utilidades
    @staticmethod
    def _titulo(c: dict) -> str:
        texto = c["pergunta"] or c["conteudo"]
        return texto if len(texto) <= 70 else texto[:67] + "…"

    def _fonte(self, c: dict) -> dict:
        fonte = {"id": c["id"], "tipo": c["tipo"], "titulo": self._titulo(c),
                 "origem": c["origem"], "addon": None}
        if c.get("addon_id"):
            addon = self.banco.obter_addon(c["addon_id"])
            fonte["addon"] = addon["nome"] if addon else c["addon_id"]
        return fonte
