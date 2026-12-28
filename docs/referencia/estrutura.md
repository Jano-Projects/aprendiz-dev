# Estrutura do projeto

Mapa de todas as pastas e arquivos, com o papel de cada um.

> Gerado automaticamente por `ferramentas/gerar_estrutura.py` a partir dos docstrings
> do código. **Não edite à mão:** rode `python ferramentas/gerar_estrutura.py`.

## Por onde começar a estudar

1. `aprendiz/core/assistente.py`: o pipeline completo de uma mensagem (as partes da classe
   ficam em `core/assistente_*.py`, uma por assunto)
2. `aprendiz/linguagem/normalizador.py`: como o texto é preparado
3. `aprendiz/linguagem/stemmer.py` e `intencoes.py`: radicais e Naive Bayes
4. `aprendiz/algoritmos/busca/tfidf.py`: o algoritmo mais didático
5. `aprendiz/algoritmos/busca/bm25.py` e `hibrido.py`: busca de verdade
6. `aprendiz/algoritmos/busca/calibrado.py`: aprendizado de máquina (regressão logística)
7. `aprendiz/algoritmos/resposta/extrativa.py`: TextRank
8. `aprendiz/memoria/banco.py`: SQLite, FTS5, migrações
9. `aprendiz/api/servidor.py`, `aprendiz/web/app.js` e `monitor.js`: como a interface conversa com o núcleo

## Árvore

```
aprendiz/
├── .github/                             # Configurações do GitHub
│   ├── ISSUE_TEMPLATE/                  # Modelos para abrir issues
│   │   ├── 1-problema.yml               # Formulário: algo não funciona
│   │   ├── 2-resposta-errada.yml        # Formulário: resposta errada ou inventada
│   │   ├── 3-ideia.yml                  # Formulário: ideia de melhoria
│   │   └── config.yml                   # Desliga a issue em branco; atalhos para segurança e para a loja
│   ├── workflows/                       # Integração contínua (GitHub Actions)
│   │   ├── homologacao.yml              # Homologação com os addons da loja em Debian, Fedora, Ubuntu e Windows
│   │   ├── lancamento.yml               # Lançamento: na tag v*, monta, homologa e publica os instaladores
│   │   └── testes.yml                   # Testa a instalação em Windows, Ubuntu, Fedora e Debian
│   ├── CODE_OF_CONDUCT.md               # Código de conduta da comunidade
│   ├── CONTRIBUTING.md                  # Como contribuir: ambiente, padrões e fluxo de PR
│   ├── dependabot.yml                   # Atualiza as actions e as dependências Python uma vez por mês
│   ├── PULL_REQUEST_TEMPLATE.md         # Checklist de pull request
│   └── SECURITY.md                      # Política de segurança e como reportar falhas
├── aprendiz/                            # Aprendiz — um assistente pessoal local, leve e offline.
│   ├── addons/                          # Addons: o arquivo .aprendiz (pacote), os recursos de compreensão e norma, a exportação e…
│   │   ├── __init__.py                  # Addons: o arquivo .aprendiz (pacote), os recursos de compreensão e norma, a exportação e…
│   │   ├── exportacao.py                # Exportação: transforma o que o DONO ensinou num addon (.aprendiz) para compartilhar.
│   │   ├── normas.py                    # Normas da língua (Aprendiz 0.8+): os arquivos que os addons "norma" trazem e a validação…
│   │   ├── pacote.py                    # Addons: pacotes prontos, distribuídos em arquivos .aprendiz.
│   │   ├── recomendacao.py              # Recomendação de algoritmos para um addon: qual BUSCA e qual RESPOSTA usar.
│   │   └── recursos.py                  # Recursos de compreensão: os arquivos que os addons "compreensao" e "vetores" trazem…
│   ├── algoritmos/                      # Seletor de algoritmos.
│   │   ├── busca/                       # Algoritmos de busca. A ordem de importação define a ordem no seletor.
│   │   │   ├── __init__.py              # Algoritmos de busca. A ordem de importação define a ordem no seletor.
│   │   │   ├── ajuste_pessoal.py        # Ajuste pessoal da busca Calibrada (2.6): o modelo aprende com o DONO, no próprio…
│   │   │   ├── bm25.py                  # Busca BM25 usando o índice FTS5 do próprio SQLite.
│   │   │   ├── calibrado.py             # Busca calibrada: um reordenador APRENDIDO por regressão logística (2.4).
│   │   │   ├── calibrado_pesos.py       # Pesos da busca Calibrada. ARQUIVO GERADO por ferramentas/treinar_calibrado.py: não edite…
│   │   │   ├── fuzzy.py                 # Busca aproximada (fuzzy) com a biblioteca rapidfuzz.
│   │   │   ├── hibrido.py               # Busca híbrida: combina BM25, TF-IDF e Fuzzy com Reciprocal Rank Fusion (RRF).
│   │   │   └── tfidf.py                 # Busca TF-IDF + similaridade do cosseno, implementada em Python puro.
│   │   ├── resposta/                    # Algoritmos de resposta. A ordem de importação define a ordem no seletor.
│   │   │   ├── __init__.py              # Algoritmos de resposta. A ordem de importação define a ordem no seletor.
│   │   │   ├── direta.py                # Resposta direta: devolve o conteúdo do melhor conhecimento encontrado.
│   │   │   ├── extrativa.py             # Resposta extrativa: monta a resposta com as FRASES mais relevantes de vários…
│   │   │   └── trabalhada.py            # Resposta trabalhada (2.0): o fato encontrado + a cadeia de porquês da teia, dita com as…
│   │   ├── __init__.py                  # Seletor de algoritmos.
│   │   └── base.py                      # Contratos (interfaces) dos algoritmos e o registro do "seletor".
│   ├── api/                             # Servidor HTTP local que expõe o assistente para a interface.
│   │   ├── __init__.py                  # Servidor HTTP local que expõe o assistente para a interface.
│   │   └── servidor.py                  # Servidor HTTP local (FastAPI).
│   ├── aplicativo/                      # O aplicativo em volta do núcleo: caminhos, configurações, atualização e a janela de…
│   │   ├── __init__.py                  # O aplicativo em volta do núcleo: caminhos, configurações, atualização e a janela de…
│   │   ├── atualizacao.py               # Atualização sob pedido (2.2): o app e os addons da loja oficial.
│   │   ├── config.py                    # Configurações globais do Aprendiz.
│   │   ├── configuracoes.py             # Configurações ajustáveis: parâmetros dos algoritmos e personalização da interface.
│   │   └── desktop.py                   # Inicializador do app de desktop.
│   ├── capacidades/                     # Capacidades que os addons de língua ligam: compreensão, diálogo, dicionário e revisão de…
│   │   ├── __init__.py                  # Capacidades que os addons de língua ligam: compreensão, diálogo, dicionário e revisão de…
│   │   ├── agenda.py                    # Datas do que a pessoa ensinou (2.31): "a conta de luz vence dia 10" cai todo dia 10; "a…
│   │   ├── compreensao.py               # Compreensão: o motor que usa os addons "compreensao" e "vetores" (0.7+).
│   │   ├── dialogo.py                   # Diálogo: o motor que usa a seção "dialogo" dos addons de compreensão (0.9+).
│   │   ├── dicionario.py                # Dicionário: consultas aos VERBETES dos addons, nos dois sentidos.
│   │   ├── memoria_chat.py              # Esquecer e corrigir pelo chat (2.20).
│   │   ├── perguntas.py                 # Formas de perguntar (2.31): "a conta de luz vence dia 10" responde "quando vence a conta…
│   │   ├── ponte.py                     # Ponte Jano: o Aprendiz chamando ações das ferramentas instaladas.
│   │   ├── raciocinio.py                # Raciocínio (2.24): ler uma pergunta complexa antes de procurar a resposta.
│   │   ├── relato.py                    # Relato (2.30): a pessoa CONTA algo dela ("a conta de luz vence dia 10", "moro em…
│   │   └── revisao.py                   # Revisão de texto pela NORMA de um país (Aprendiz 0.8+).
│   ├── core/                            # Núcleo: o pipeline que conecta linguagem, memória e algoritmos (classe Assistente).
│   │   ├── __init__.py                  # Núcleo: o pipeline que conecta linguagem, memória e algoritmos (classe Assistente).
│   │   ├── assistente.py                # O pipeline: a classe que junta linguagem, memória e algoritmos.
│   │   ├── assistente_addons.py         # Addons: inspecionar, instalar, agrupar, ativar e remover pacotes e addons.
│   │   ├── assistente_agenda.py         # Perguntas de data sobre o que a pessoa ensinou (2.31): "o que vence esta semana?", "tenho…
│   │   ├── assistente_ajuste.py         # Corrigir uma resposta e o ajuste pessoal da busca Calibrada (2.6): avaliações, retreino e…
│   │   ├── assistente_busca.py          # A etapa de busca do pipeline e as regras em volta dela: assunto declarado, folgas…
│   │   ├── assistente_cofre.py          # Cofre (2.20) e esquecer pelo chat (2.20): itens sensíveis cifrados e o "esquece X" com…
│   │   ├── assistente_dialogo.py        # Juntar respostas (panorama e perguntas compostas, 1.0) e o diálogo: "não entendi", "não…
│   │   ├── assistente_ensino.py         # Ensinar: gravar conhecimento, importar texto, reindexar e o ensino pelo chat ("aprenda…
│   │   ├── assistente_escolha.py        # "Você quis dizer…?" (2.29): na dúvida, o Aprendiz mostra até 3 opções, e a que a pessoa…
│   │   ├── assistente_pessoal.py        # Conversa sobre o que a pessoa ensinou (2.31): continuar ("e a de água?"), falar de alguém…
│   │   ├── assistente_ponte.py          # Revisão de texto (addons de norma) e a Ponte Jano: entender e executar pedidos nas…
│   │   ├── assistente_raciocinio.py     # Raciocínio (2.24): responder uma pergunta complexa com uma resposta só.
│   │   ├── assistente_relato.py         # Relato (2.30): a pessoa conta algo dela ("a conta de luz vence dia 10") e o Aprendiz…
│   │   ├── comum.py                     # Constantes, expressões e funções que o Assistente e suas partes usam…
│   │   ├── expressao.py                 # Expressão (2.0): COMO dizer cada parte de uma resposta, com frases que vêm dos addons de…
│   │   ├── monitor.py                   # Monitor (2.4): a ficha técnica do "modelo" do Aprendiz e a memória do processo.
│   │   ├── padroes.py                   # Padrões de frase (2.0): o SENTIDO que vem da estrutura da frase, não das palavras soltas.…
│   │   ├── pendencias.py                # Perguntas sem resposta (2.25): o que o Aprendiz não soube responder dentro de uma…
│   │   ├── proximidade.py               # Proximidade (2.24): qual conhecimento da ferramenta é o mais perto de uma parte da…
│   │   └── teia.py                      # Teia de porquês (2.0): a partir do conhecimento que a busca achou, desce pelos porquês…
│   ├── linguagem/                       # Processamento de linguagem natural (PLN) clássico, sem redes neurais.
│   │   ├── __init__.py                  # Processamento de linguagem natural (PLN) clássico, sem redes neurais.
│   │   ├── entidades.py                 # Extração de entidades com expressões regulares (regex).
│   │   ├── escrita.py                   # Escrita rápida (2.31): "oq tenho amanha", "minha moto ta na oficina", "qd e o niver".
│   │   ├── intencoes.py                 # Classificador de intenções — Naive Bayes Multinomial, escrito do zero.
│   │   ├── lexico.py                    # Léxico: lemas e vetores de palavras trazidos pelos addons de compreensão.
│   │   ├── normalizador.py              # Normalizador: transforma a mensagem crua em algo que o computador compara bem.
│   │   ├── numeros.py                   # Números e contas escritos de jeitos diferentes viram uma forma só.
│   │   ├── resolucao.py                 # Junta as abreviações e os sinônimos de VÁRIOS addons sem que um estrague o outro.
│   │   └── stemmer.py                   # Radicalizador (stemmer) para português — versão simplificada do RSLP.
│   ├── memoria/                         # Memória do assistente: tudo fica num único arquivo SQLite.
│   │   ├── __init__.py                  # Memória do assistente: tudo fica num único arquivo SQLite.
│   │   ├── banco.py                     # Camada de acesso ao banco SQLite.
│   │   ├── cofre.py                     # Cofre (2.20): guarda cifrado o que o dono marcar como sensível.
│   │   ├── copia_completa.py            # Cópia completa (2.21): levar o Aprendiz inteiro para outro aparelho.
│   │   └── sementes.py                  # Dados iniciais ("sementes") do banco de linguagem.
│   ├── web/                             # Interface de chat e Monitor: HTML, CSS e JS puros, 100% offline
│   │   ├── app.js                       # Lógica da interface: chat, envio ao vivo, addons, configurações
│   │   ├── estilo.css                   # Visual: temas claro/escuro, layout, responsivo
│   │   ├── icone.svg                    # Ícone do aplicativo
│   │   ├── index.html                   # Estrutura da página, ícones SVG e diálogos
│   │   ├── markdown.js                  # Mini renderizador de Markdown com proteção contra XSS
│   │   └── monitor.js                   # Monitor (2.4): pipeline ao vivo, busca, parâmetros do modelo, desempenho e glossário
│   ├── __init__.py                      # Aprendiz — um assistente pessoal local, leve e offline.
│   └── __main__.py                      # Permite executar com `python -m aprendiz`.
├── distribuicao/                        # Instalador do Windows, empacotamento e ponto de entrada do executável
│   ├── icone/                           # Ícones dos instaladores, gerados a partir do desenho da interface
│   │   ├── png/                         # O ícone em PNG, de 16 a 512 px, para o menu do Linux
│   │   │   ├── aprendiz-128.png         # Ícone 128×128
│   │   │   ├── aprendiz-16.png          # Ícone 16×16
│   │   │   ├── aprendiz-24.png          # Ícone 24×24
│   │   │   ├── aprendiz-256.png         # Ícone 256×256
│   │   │   ├── aprendiz-32.png          # Ícone 32×32
│   │   │   ├── aprendiz-48.png          # Ícone 48×48
│   │   │   ├── aprendiz-512.png         # Ícone 512×512
│   │   │   └── aprendiz-64.png          # Ícone 64×64
│   │   ├── aprendiz.ico                 # Ícone do Windows: executável, instalador e atalhos
│   │   ├── aprendiz.svg                 # O desenho do ícone (o mesmo de aprendiz/web/icone.svg)
│   │   └── gerar_icones.py              # Gera os ícones dos instaladores a partir de aprendiz.svg (o mesmo desenho da interface).
│   ├── linux/                           # Pacotes Linux (.deb e .rpm) a partir do executável
│   │   ├── aprendiz                     # Lançador instalado em /usr/bin/aprendiz
│   │   ├── aprendiz.desktop             # Atalho do menu de aplicativos
│   │   ├── montar-deb.sh                # Gera o .deb (Debian, Ubuntu, Mint)
│   │   ├── montar-rpm.sh                # Gera o .rpm (Fedora, openSUSE) com a receita aprendiz.spec
│   │   ├── preparar-arvore.sh           # Monta a árvore de arquivos comum aos dois pacotes
│   │   └── versao.sh                    # Lê a versão de aprendiz/__init__.py para os pacotes
│   ├── windows/                         # Instalador do Windows
│   │   ├── gerar_msi.py                 # Gera a receita (.wxs) do instalador .msi do Windows a partir da pasta do programa, para o…
│   │   └── instalador.json              # Dados do instalador .msi: nome, UpgradeCode, atalhos e o que limpar ao desinstalar
│   ├── empacotar.bat                    # Gera o executável Windows com o PyInstaller
│   ├── empacotar.sh                     # Gera o executável Linux com o PyInstaller
│   ├── iniciar.py                       # Ponto de entrada usado pelo PyInstaller para gerar o executável. (Para rodar pelo…
│   └── instalar-windows.ps1             # Lógica do instalador Windows (baixa o Python se faltar)
├── docs/                                # Documentação: estudo, guias e referência (índice em docs/README.md)
│   ├── estudo/                          # Como a IA do Aprendiz funciona: algoritmos, linguagem, compreensão, revisão, Monitor
│   │   ├── algoritmos.md                # Como funciona cada algoritmo, com exemplo calculado
│   │   ├── cofre.md                     # Cofre: itens sensíveis cifrados (scrypt, AES-GCM), o que fica mascarado e os limites
│   │   ├── compreensao.md               # Addons de compreensão e vetores: lemas, tipos de pergunta, recomendação
│   │   ├── linguagem.md                 # O pipeline de PLN, etapa por etapa
│   │   ├── monitor.md                   # O Monitor: abas, níveis, fluxo ao vivo (NDJSON) e o que conta como parâmetro
│   │   ├── raciocinio.md                # Perguntas complexas: ler o caso, buscar cada parte, aplicar regras e montar a resposta
│   │   ├── revisao.md                   # Addons de norma e revisão de texto: vocabulário, grafias, regras de gramática
│   │   └── testes.md                    # Como o Aprendiz é testado: metamórficos, fuzz, invariantes, modelos e homologação
│   ├── guias/                           # Como fazer: criar addons, criar algoritmos, instalar e empacotar
│   │   ├── addons.md                    # Formato .aprendiz, como criar addons e segurança
│   │   ├── criar-algoritmo.md           # Passo a passo para adicionar um algoritmo ao seletor
│   │   ├── desenvolvimento.md           # Comandos do dia a dia, CI, executável e onde ficam os dados
│   │   ├── empacotamento.md             # Instaladores, executável e problemas comuns
│   │   ├── outro-aparelho.md            # Levar o Aprendiz para outro aparelho: exportar tudo, senha da cópia, restaurar
│   │   └── recursos.md                  # Tudo o que o Aprendiz faz, com o link para cada explicação
│   ├── imagens/                         # Imagens usadas no README
│   │   └── tela-principal.png           # Captura da tela principal (README)
│   ├── referencia/                      # Mapa do projeto: arquitetura e estrutura de arquivos
│   │   ├── arquitetura.md               # Camadas, decisões de projeto e tabelas do banco
│   │   ├── desempenho.md                # Desempenho em máquina fraca: medidas, metas, VM de referência e registro
│   │   ├── estrutura.md                 # Este mapa (gerado por ferramentas/gerar_estrutura.py)
│   │   ├── homologacao.md               # Homologação automática e manual por plataforma: roteiro e registro
│   │   ├── ponte.md                     # Ponte Jano: contrato entre o Aprendiz e as ferramentas do Projeto Jano
│   │   └── versionamento.md             # Regra de versões do app e dos addons, branches e pré-versões
│   └── README.md                        # Índice da documentação: por onde começar e o que tem em cada pasta
├── exemplos/                            # Exemplos prontos para usar e estudar
│   └── addons/                          # Addons de exemplo (oficiais): fontes e arquivos .aprendiz gerados
│       ├── conversoes-medidas/          # Fonte de um addon de memória e linguagem
│       │   ├── forno.md                 # Texto livre, dividido em trechos
│       │   ├── linguagem.json           # Sinônimos e abreviações do addon
│       │   ├── manifesto.json           # Identidade do addon (id, nome, versão, origem…)
│       │   └── perguntas.txt            # Pares P:/R: (o jeito mais fácil de escrever)
│       ├── modo-exigente/               # Fonte de um addon só de parâmetros
│       │   ├── manifesto.json           # Identidade do addon (origem oficial)
│       │   └── parametros.json          # Limiares de confiança mais exigentes
│       ├── conversoes-medidas.aprendiz  # Addon pronto para importar
│       └── modo-exigente.aprendiz       # Addon pronto para importar (limiares mais altos)
├── ferramentas/                         # Ferramentas de desenvolvimento: verificar, criar e conferir addons, homologar, treinar, comparar
│   ├── dados/                           # Dados das ferramentas: base do benchmark e perguntas rotuladas da Calibrada
│   │   ├── agenda_pessoal.json          # Perguntas de data sobre o que a pessoa contou (2.31)
│   │   ├── base_pessoal.json            # Base pessoal inventada e perguntas sobre ela (homologar.py --pessoal)
│   │   ├── conjunto_calibrado.json      # Perguntas rotuladas (treino e teste) da busca Calibrada, geradas das variações dos addons
│   │   ├── conversas_pessoais.json      # Conversas sobre o que a pessoa ensinou, com o que cada resposta precisa ter (2.31)
│   │   ├── dados_exemplo.json           # Base e perguntas usadas no benchmark
│   │   ├── escrita_rapida.json          # Conversas sobre o que a pessoa contou, com abreviações e sem acento (2.31)
│   │   ├── memoria_pessoal.json         # Fatos contados no chat e perguntas sobre eles com outras palavras (2.31)
│   │   ├── perguntas_novas.json         # Perguntas escritas antes de ver as respostas: ele sabe quando não sabe? (homologar.py --novas)
│   │   └── relatos.json                 # Frases em que a pessoa conta algo dela, e outras parecidas que são dúvida (2.30)
│   ├── comparar.py                      # Benchmark: compara os algoritmos de busca num mesmo conjunto de perguntas.
│   ├── conferir_addons.py               # Confere se vários addons convivem bem antes de publicá-los ou ativá-los juntos.
│   ├── conferir_pendencias.py           # Conferir as perguntas sem resposta (2.25) contra a fonte de um addon.
│   ├── criar_addon.py                   # Cria (ou confere) um addon do Aprendiz — um arquivo .aprendiz.
│   ├── gerar_estrutura.py               # Gera docs/referencia/estrutura.md: a árvore indentada de pastas e arquivos do projeto…
│   ├── homologar.py                     # Homologação: perguntas de gente de verdade contra os addons REAIS da loja.
│   ├── medir.py                         # Medição de desempenho: o Aprendiz ainda roda bem numa máquina fraca?
│   ├── ponte_teste.py                   # Ferramenta de teste da Ponte Jano (ponte 1). Só biblioteca padrão.
│   ├── treinar_calibrado.py             # Treina a busca Calibrada (aprendiz/algoritmos/busca/calibrado.py).
│   └── verificar.py                     # Verificador de instalação do Aprendiz.
├── requirements/                        # Dependências opcionais (desenvolvimento, janela nativa, treino)
│   ├── dev.txt                          # Dependências de desenvolvimento (pytest, httpx, PyInstaller)
│   ├── janela.txt                       # Dependência opcional da janela nativa (pywebview)
│   └── treino.txt                       # Dependência só para treinar a busca Calibrada (scikit-learn)
├── tests/                               # Testes automatizados (pytest)
│   ├── dados/                           # Dados dos testes
│   │   ├── ponte/                       # Homologação das conversas no modo ferramenta (Ponte Jano)
│   │   │   ├── calculadora-rtc.json     # Cópia do manifesto da Calculadora RTC Fácil usada na homologação
│   │   │   ├── casos.json               # Frases de teste: comandos, dúvidas, vários comandos e repetições, por ferramenta
│   │   │   └── jasperlivre.json         # Cópia do manifesto do JasperLivre usada na homologação
│   │   └── raciocinio/                  # Homologação das perguntas complexas (2.24)
│   │       └── casos.json               # Perguntas complexas, com os assuntos que a resposta precisa e pode trazer, por ferramenta
│   ├── conftest.py                      # Fixtures compartilhadas: cada teste ganha um banco novo, num arquivo temporário.
│   ├── test_addons.py                   # Testes dos addons: formato, segurança, instalação, ativação e migração.
│   ├── test_agenda_231.py               # Datas do que a pessoa ensinou (2.31): quando cada fato acontece, o período da pergunta e…
│   ├── test_ajuste_pessoal.py           # Ajuste pessoal da busca Calibrada (2.6): avaliações do dono viram exemplos e um treino…
│   ├── test_algoritmos.py               # Testes dos algoritmos de busca e de resposta, e do pipeline completo.
│   ├── test_api.py                      # Testes da API HTTP (o mesmo caminho que a interface usa).
│   ├── test_assunto_exato.py            # Assunto exato (2.23), contra os addons REAIS da loja, na busca Calibrada. Roda só com a…
│   ├── test_atualizacao.py              # Atualização sob pedido (2.2): só com o gatilho, com SHA-256 conferido. Sem rede: baixar…
│   ├── test_calibrado.py                # Testes da busca Calibrada (2.4): contas, pesos gravados e comportamento no pipeline.
│   ├── test_cofre_220.py                # Cofre (2.20): itens sensíveis cifrados com a senha do dono. O segredo não fica em texto…
│   ├── test_comandos_sugeridos.py       # 2.25: UF na frase (origem/destino), desempate da Ponte e pedidos prontos (linhas C:) com…
│   ├── test_compreensao.py              # Testes da compreensão (0.7): addons "compreensao" e "vetores".
│   ├── test_confusao.py                 # Testes da 2.3.1: confusão entre domínios.
│   ├── test_consulta_da_tela.py         # 2.27: perguntas sobre o que está aberto na ferramenta chamam a ação que lê a tela, e…
│   ├── test_conversa_assunto.py         # O assunto da conversa desempata a busca (2.22), contra os addons REAIS da loja. Roda só…
│   ├── test_conversa_pessoal_231.py     # Conversa sobre o que a pessoa ensinou (2.31): continuar, conferir, corrigir, dizer que…
│   ├── test_copia_221.py                # Cópia completa (2.21): exportar o Aprendiz inteiro e restaurar em outro aparelho, com…
│   ├── test_correcoes_251.py            # Regressão das correções da 2.5.1, achadas pelos testes metamórficos e de fuzz.
│   ├── test_dialogo.py                  # Testes do diálogo (0.9): a seção "dialogo" dos addons de compreensão e a herança de grupo…
│   ├── test_dicionario.py               # Testes da 0.6: dicionário nos dois sentidos (traduções e regiões), variações de pergunta…
│   ├── test_documentacao.py             # Garante que o projeto continue documentado: todo arquivo tem explicação.
│   ├── test_ensino_26.py                # Jeitos de ensinar vindos do addon de compreensão (2.6): a seção "ensino".
│   ├── test_escolha_229.py              # "Você quis dizer…?" (2.29): na dúvida, o Aprendiz mostra até 3 opções; a que a pessoa…
│   ├── test_escrita_231.py              # Escrita rápida (2.31): "qd vence a luz", "minha moto ta na oficina", sem mexer em nomes…
│   ├── test_esquecer_220.py             # Esquecer e corrigir pelo chat (2.20): "esquece a senha do wifi" pede confirmação antes de…
│   ├── test_exportacao.py               # Testes da exportação: prévia com avisos de privacidade, escolha de itens e ida e volta.
│   ├── test_formato2.py                 # Testes do formato 2: origem, classificação, versão do app, dependências e configurações.
│   ├── test_girias.py                   # Testes da 0.4.1: verbetes (dicionário), stopwords e intenções vindas de addons de…
│   ├── test_incerteza_229.py            # Sem certeza (2.29): quando errar é mais provável do que acertar, a resposta do addon sai…
│   ├── test_incerteza_230.py            # Dúvida que passava por certeza (2.30): o assunto exato que é só um detalhe da pergunta, a…
│   ├── test_incerto_27.py               # Especificador que falta (2.7): "senha do BANCO" com só "senha do wifi" na base vira…
│   ├── test_instancia.py                # Uma só instância do Aprendiz (2.18): o segundo "aprendiz" pede a janela ao que já está…
│   ├── test_intencoes_26.py             # Intenções com erro de escrita (2.6): uma palavra desconhecida vira a mais parecida dos…
│   ├── test_invariantes.py              # Invariantes do assistente inteiro (2.5.1).
│   ├── test_juntar.py                   # Testes de "juntar e reinterpretar" (1.0): panorama ("o que você sabe sobre X?"), pedido…
│   ├── test_linguagem.py                # Testes do processamento de linguagem: radicais, normalização, intenções, entidades.
│   ├── test_loja_homologacao.py         # Homologação contra os addons REAIS da loja, como teste automático.
│   ├── test_loja_oficial.py             # Testes do link da loja oficial: endereço fixo, aberto pelo servidor no navegador do…
│   ├── test_medir_221.py                # Medição de desempenho (2.21): as peças de ferramentas/medir.py que não precisam da loja.…
│   ├── test_metamorficos.py             # Testes metamórficos (2.5.1).
│   ├── test_modelos.py                  # Propriedades matemáticas dos modelos (2.5.1).
│   ├── test_monitor.py                  # Testes do Monitor (2.4): etapas ao vivo, rota de fluxo e ficha do modelo.
│   ├── test_numeros.py                  # Números e contas escritos de jeitos diferentes viram uma forma só (fase 1 da 2.0).
│   ├── test_padroes.py                  # Padrões de frase (2.0): a estrutura da frase diz o conceito; as lacunas são exemplos.
│   ├── test_pendencias.py               # Perguntas sem resposta (2.25): o que é anotado, o que nunca é, e a exportação para o…
│   ├── test_perguntas_231.py            # Formas de perguntar (2.31): o que a pessoa ensina ganha outras perguntas, geradas pelo…
│   ├── test_ponte.py                    # Ponte Jano: descoberta de ferramentas, interpretação de comandos e chamada…
│   ├── test_ponte_homologacao.py        # Homologação das conversas no modo ferramenta (2.17), contra os addons REAIS da loja.
│   ├── test_raciocinio.py               # Raciocínio (2.24): leitura da pergunta complexa, dados e regras dos addons, e a resposta…
│   ├── test_raciocinio_loja.py          # Homologação das perguntas complexas (2.24), contra os addons REAIS da loja.
│   ├── test_recomendacao.py             # Testes da 0.5: recomendação de algoritmos, grupos de addons e as opções ao instalar.
│   ├── test_relato_230.py               # Relato (2.30): quem conta algo ("a conta de luz vence dia 10") recebe a oferta de…
│   ├── test_resolucao.py                # Testes da junção de abreviações e sinônimos de vários addons (1.0).
│   ├── test_revisao.py                  # Testes das normas da língua e da revisão de texto (0.8).
│   ├── test_robustez.py                 # Robustez (2.5.1): entradas estranhas nunca derrubam o assistente.
│   ├── test_sentido.py                  # A resposta precisa falar do assunto da pergunta (2.0).
│   └── test_teia.py                     # Teia de porquês (2.0): leitura no perguntas.txt, validação e gravação.
├── .editorconfig                        # Padrão de indentação e fim de linha para qualquer editor
├── .gitattributes                       # Fins de linha corretos por tipo de arquivo (LF/CRLF)
├── .gitignore                           # O que nunca vai para o Git (ambiente, bancos, builds)
├── CHANGELOG.md                         # Histórico de versões
├── executar.bat                         # Abre o Aprendiz no Windows (instala na primeira vez)
├── executar.sh                          # Abre o Aprendiz no Linux/macOS (instala na primeira vez)
├── instalar.bat                         # Instalador Windows (chama distribuicao/instalar-windows.ps1)
├── instalar.sh                          # Instalador Linux/macOS: instala o Python se faltar, cria o .venv
├── LICENSE                              # Licença MIT
├── pyproject.toml                       # Metadados do pacote Python e configuração do pytest
├── README.md                            # Apresentação, instalação e mapa do projeto
└── requirements.txt                     # Dependências essenciais (FastAPI, Uvicorn, RapidFuzz)
```
