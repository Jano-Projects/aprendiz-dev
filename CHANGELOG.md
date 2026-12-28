# Histórico de versões

Todas as mudanças relevantes do projeto ficam registradas aqui.
O formato segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), e as versões
seguem o [Versionamento Semântico](https://semver.org/lang/pt-BR/).

## [Não lançado]

### Adicionado
- **Perguntas pelo nome, em minúsculas**, sobre o que está aberto numa ferramenta: "onde o campo valor é usado?" e "qual o
  tipo do campo cidade?". Antes, só valia o nome em MAIÚSCULAS ou com `_`.
  Veja [Ponte Jano](docs/referencia/ponte.md#ações-de-consulta).
- **Confirmação em linguagem de gente**: "Vou fazer isto: **Acrescentar uma condição à consulta** · Campo: DATA", e não mais
  `adicionar_condicao`. A ferramenta pode dar o nome no campo `titulo` do manifesto.

### Corrigido
- "Filtra as notas por data" usava "notas" como campo. Agora vale o que vem depois do "por", mesmo com o banco no fim ("no Oracle").
- **Depois de "Qual deles?", a conversa ficava presa**: "abre as fórmulas" ou "qual a diferença entre condição e filtro?"
  viravam o nome do campo. Outra pergunta ou outro comando agora são atendidos; "o cliente" escolhe `CLIENTE`.
- "O ipva vence em janeiro" era lido como "iva". Uma palavra de quatro letras não perde mais uma letra na correção.
- Um campo chamado `DATA` se perdia no pedido ("filtra por período pelo campo DATA"), porque "data" é palavra comum.
- "Quero filtrar pelo campo cidade" punha "quero" no valor do pedido.

### Homologação
- JasperLivre 0.23: as ações novas (condições, fórmulas, dependências e novidades), com 64 pedidos e 22 dúvidas a mais.

## [2.31.0] - 2026-12-28

### Adicionado
- **Ele acha o que você ensinou mesmo com outras palavras.** "A conta de luz vence dia 10" agora responde "que dia pago
  a luz?" e "qual o vencimento da luz?". Em 29 perguntas de teste, as respondidas foram de 15 para 27. O que você já
  tinha guardado também ganha isso ao abrir esta versão, sem mudar o texto.
  Veja [Compreensão](docs/estudo/compreensao.md#outras-formas-de-perguntar-231).
- **Conversa sobre o que você ensinou.** Dá para continuar ("e a de água?", "onde ela estuda?"), conferir ("vence dia
  12?"), corrigir ("na verdade é dia 22"), dizer que mudou ("não está mais na oficina") e pedir tudo ("o que você sabe
  sobre mim?"). Nada é trocado nem apagado sem o seu "sim".
  Veja [Compreensão](docs/estudo/compreensao.md#conversar-sobre-o-que-foi-ensinado-231).
- **Datas do que você ensinou.** "O que vence esta semana?", "tenho algo amanhã?", "quanto falta para a reunião?" e
  "quantos anos minha filha tem?". Ele responde quando você pergunta; não avisa sozinho.
  Veja [Compreensão](docs/estudo/compreensao.md#datas-do-que-foi-ensinado-231).
- **Entende a escrita rápida** no que você ensinou: "qd vence a luz", "oq tenho amanha", "minha moto ta na oficina".
  Veja [Compreensão](docs/estudo/compreensao.md#escrita-rápida-231).
- "A entrevista é amanhã" é guardada com a data no lugar de "amanhã", e você vê a troca antes de dizer "sim".
- Contar um valor novo oferece a troca com qualquer verbo ("a conta de luz vence dia 15"), e não só com "é", "fica" e
  "custa".

### Corrigido
- "Onde minha mãe mora?" respondia onde **você** mora. Se o fato não fala da pessoa ou da coisa da pergunta, ele avisa.
- "Qual a senha do cartão?" respondia com um trecho da documentação.
- "A que eu tenho alergia?" recebia o texto de ajuda, mesmo com a alergia ensinada.
- "Eu moro em Londrina?" respondia "Moro em Curitiba" sem dizer que não.
- "Esquece isso" agora vale para a resposta que você acabou de ver, e não só para o último ensino.
- "E o que é join?" depois de outra pergunta era lido como continuação dela.
- "A consulta é dia 9 de março" era tomada por assunto de SQL e não era guardada.
- "Os remédios ficam na prateleira" era lido pela metade ("fica" + "m na prateleira"): plurais agora são lidos inteiros.

## [2.30.0] - 2026-12-25

### Adicionado
- **Ele percebe quando você conta algo.** "A conta de luz vence dia 10" ou "moro em Curitiba" agora recebe *Quer que eu
  guarde isso?*, com um botão. Nada é gravado sem o seu "sim". Se já havia outro valor, ele mostra o antigo e oferece a
  troca. Veja [Compreensão](docs/estudo/compreensao.md#quando-a-pessoa-conta-algo-230).

### Alterado
- **Menos dúvida passando por certeza.** Ele agora pergunta "Você quis dizer…?" também quando só parte da pergunta
  achou a resposta, quando o assunto que casou é um detalhe dela ("casas decimais" em "por que a divisão em c perde
  as casas decimais") e quando a frase leva a dois assuntos bons ("tirar uma coluna da minha tabela"). Em 90
  perguntas novas, as respostas erradas dadas com certeza caíram de 10 para 8.
  Veja [Compreensão](docs/estudo/compreensao.md#sem-certeza-quando-errar-é-mais-provável-229).

### Corrigido
- "O que garante que ou grava tudo ou não grava nada" e outras perguntas que ele sabe responder recebiam "Entendi que
  você quer me ensinar algo".
- "Guardei o passaporte na gaveta" era lido como "guarde" e gravava "I o passaporte na gaveta". O mesmo com "anotei",
  "gravei" e "registrei". E "lembrete: …" gravava com "Te:" na frente.
- "Quero ensinar algo novo" respondia com um trecho da documentação, em vez de explicar como ensinar.
- A resposta mais indicada podia ficar de fora das opções do "Você quis dizer…?".

## [2.29.0] - 2026-12-22

### Adicionado
- **"Você quis dizer…?"**: na dúvida, o Aprendiz mostra até 3 opções para clicar (ou responder "2", "a segunda",
  "nenhuma dessas") em vez de apostar numa resposta. A escolha fica lembrada: a mesma pergunta é respondida direto na
  próxima vez, até depois de atualizar o addon. Um 👎 desfaz. As sugestões do "não sei" também viraram botões.
  Veja [Compreensão](docs/estudo/compreensao.md#você-quis-dizer-229).
- `ferramentas/homologar.py --novas`: mede, com perguntas escritas antes de ver as respostas, se ele sabe quando
  não sabe. Entrou na homologação da loja, com piso.

### Alterado
- **Ele avisa quando não tem certeza.** Na busca Calibrada (a padrão), uma resposta de addon com menos de 50% de
  chance de estar certa não sai mais como afirmação. Em 90 perguntas novas, as
  respostas erradas dadas com certeza caíram de 33 para 8. Vale também para o que só foi achado pelo sentido das palavras.
- **E quando a pergunta é de outro programa ou linguagem**: "como criar tabela no excel?" avisa "O que eu sei não fala
  de **excel**" antes de mostrar o mais perto, em vez de responder com SQL.
  Veja [Compreensão](docs/estudo/compreensao.md#sem-certeza-quando-errar-é-mais-provável-229).

### Corrigido
- "Qual a previsão do tempo?" e outros pedidos que ele não atende respondiam com um fragmento que só tinha uma
  palavra em comum.
- "Quero ver os clientes sem pedido" recebia "Entendi que você quer me ensinar algo". Agora é tratado como pergunta.
- O aviso "Não tenho nada sobre…" mostrava a palavra corrigida ou o sinônimo ("telefone"), e não a que a pessoa
  escreveu ("celular").

## [2.28.0] - 2026-12-22

### Adicionado
- **Perguntas sobre a nota aberta na Calculadora RTC Fácil** (2.2 ou mais nova): "quanto deu de imposto?", "qual o ncm do
  item 2?", "quais alíquotas estão sendo usadas?" e "qual a data da nota?" respondem com o que está na tela.
- O número do item faz parte da pergunta ("qual o imposto do item 2?"). Um ano ou uma data continua indicando uma
  dúvida sobre a regra: "qual a alíquota da cbs em 2027?".
- Homologação da Calculadora RTC Fácil 2.2, com as perguntas que as pessoas fazem sobre a nota.

### Corrigido
- "O que é…" pede sempre o conceito, mesmo que a palavra também esteja na tela.
- "De onde sai e para onde vai a nota?" era partida em dois pedidos iguais e virava dúvida.
- Uma consulta que não cobre a pergunta dá lugar à segunda melhor ação: "qual o ncm do item café?" procura o café.

## [2.27.0] - 2026-12-22

### Adicionado
- **Perguntas sobre o que está aberto na ferramenta.** "Qual o sql do relatório aberto?", "quais são os campos?" e
  "qual a expressão da variável TOTAL_GERAL?" mostram o que está na tela do JasperLivre (0.21 ou mais novo). A ferramenta
  declara as ações que só leem com `"consulta": true`. Veja `docs/referencia/ponte.md`.
- **Erros de digitação nos comandos**: "qual o slq do relatório?" é entendido como "sql".
- No pull request, a Homologação usa o ramo de mesmo nome da loja, quando existe: uma versão que muda o app e um addon
  é conferida com os dois juntos.
- Homologação do JasperLivre 0.21, com as perguntas que as pessoas fazem sobre o relatório aberto.

### Corrigido
- Uma pergunta sobre o relatório aberto era reconhecida e depois descartada como dúvida, e a resposta vinha da base
  de conhecimento, sem relação com o que foi perguntado.
- **Uma pergunta não muda mais nada na ferramenta.** "O relatório está em paisagem ou retrato?" punha a página em
  retrato, e "mostra a consulta" pedia uma consulta nova.
- "Quais são os campos?" respondia com a lista de comandos.

## [2.26.0] - 2026-12-18

### Adicionado
- **Pedido pronto também no JasperLivre**: as linhas `C:` aceitam qualquer dado do caso pelo nome da chave, do
  jeito que a pessoa disse. "Quero subtotal por vendedor…" ganha o botão *agrupa o relatório por vendedor*
  (`D: campo=vendedor` → `{campo}`). Veja `docs/guias/addons.md`.
- Homologação do JasperLivre 0.19 (ações novas da Ponte: agrupar, totais, numerar páginas, título, parâmetro e
  conferir as fórmulas) e mais perguntas complexas do JasperLivre em `tests/dados/raciocinio/casos.json`.

### Corrigido
- **Homologação vermelha ao publicar.** O app vai para a main antes da loja, e a Homologação disparada por esse
  push via o addon da versão anterior da ferramenta (falhou assim na publicação da 2.25). No push, esse caso agora
  é pulado com o motivo; a Homologação disparada antes da tag, já com a loja nova, continua conferindo tudo.
- Uma pergunta que forma um comando completo, mas começa com "como", "por que", "o que"… e não repete um exemplo
  da ação, é dúvida: "como numerar páginas no jasper?" não numera as páginas. "Por que a compilação falhou?",
  que é o próprio exemplo da ação, continua comando. "O que é um parâmetro?" também é dúvida, mesmo que o addon
  da ferramenta ainda não a responda.

## [2.25.0] - 2026-12-18

### Adicionado
- **Perguntas sem resposta.** Dentro de uma ferramenta, o Aprendiz anota o que não soube responder, o que respondeu
  sem certeza, a parte de uma pergunta complexa que ficou sem resposta e a resposta marcada com 👎. Em
  *Configurações → Perguntas sem resposta*, o dono vê a lista e baixa um `.txt` com linhas `P:` prontas para o
  addon, ou uma planilha `.csv`. Tudo fica no computador: números longos (CNPJ, CPF, chave da nota) e e-mails são
  trocados por `[número]` e `[e-mail]`, a mesma pergunta só aumenta a contagem e as conversas fora das ferramentas
  nunca são anotadas. Dá para desligar e apagar a lista. Veja `docs/guias/addons.md`.
- **Pedido pronto abaixo da resposta.** Quando a dúvida tem um cálculo por trás, a resposta traz um botão com o
  pedido já preenchido com o caso da pessoa: "Vendo cerveja de SP para a Bahia…" ganha *compara o imposto de
  cerveja de SP para BA entre hoje e 01/07/2027, quem vende: indústria*. Vem das linhas `C:` do addon.
- **Estados na frase da Ponte**: parâmetro do tipo `uf`, com origem e destino pelo jeito de dizer ("de SP para a
  Bahia", "para empresas do Paraná"). Veja `docs/referencia/ponte.md`.
- `ferramentas/conferir_pendencias.py`: monta o addon direto da pasta-fonte e mostra quais perguntas do arquivo
  exportado passaram a ter resposta, e de qual assunto.

### Corrigido
- Duas ações empatadas na Ponte: vale a de exemplo mais parecido ("resume a conferência da nota" não é mais
  "resume a nota").
- Um comando completo sem interrogação com um "quem" no meio ("…quem vende é a indústria") era lido como dúvida.
- Numa pergunta complexa, uma parte com assunto próprio que o addon não conhece ("o que muda na nota e quem
  descobriu o Brasil?") era respondida pelo resto da mensagem. Agora aparece como sem resposta (e é anotada).

## [2.24.0] - 2026-12-17

### Adicionado
- **Perguntas complexas dentro das ferramentas.** O Aprendiz separa o caso das perguntas ("Sou do Simples, vendo
  para empresas e quero saber se compensa recolher por fora, e o que muda na nota"), busca cada parte, aplica as
  regras que valem para aquele caso e responde com uma mensagem só: conclusão, cada parte, próximo passo na tela
  e o que ele não sabe. O caso contado vale para as próximas perguntas da conversa. Nada é inventado: cada frase
  vem de um addon ou do dono. Veja `docs/estudo/raciocinio.md`.
- **Linhas `B:`, `E:`, `S:` e `D:` nos addons**: resposta breve, próximo passo, regra com condição e dado do caso
  (`docs/guias/addons.md`).
- Homologação das perguntas complexas (`tests/test_raciocinio_loja.py`, 126 perguntas), que confere o assunto da
  resposta e tem um teto para respostas trocadas. Um lote de perguntas inéditas mede o que esperar fora do
  conjunto conhecido. O teste também acusa o addon que não acompanha a versão da ferramenta.

### Mudado
- **"Não sei" mais honesto dentro da ferramenta**: sem resposta segura, ele mostra o assunto mais perto como
  dúvida, ou diz que prefere não chutar.

### Corrigido
- Dúvidas lidas como comando: "qual a diferença entre comparar datas e antes e depois, e qual eu uso?" pedia a
  primeira data.
- Na Calculadora, uma resposta do addon do JasperLivre (e o contrário) só aparece se a pessoa citar a outra ferramenta.
- O manifesto da Calculadora usado na homologação era o da 1.11.2; agora é o da 2.0.0.

## [2.23.0] - 2026-12-15

### Adicionado
- **Assunto exato (busca Calibrada).** As linhas `A:` dos addons dizem como as pessoas chamam um assunto
  ("python lento", "salvar versão", "programa para escrever código"). Quando as palavras de um desses assuntos
  estão na pergunta, na mesma ordem, ela fala dele: "meu python está lento" vai para *como deixar Python mais
  rápido*, e não para *o que é Python*; "salvar uma versão do código no git" vai para *commit*. A troca só
  acontece quando o 1º lugar não está seguro (confiança abaixo de 0,75) e não casou ele mesmo um assunto do
  mesmo tamanho, e só contam as palavras que a pessoa escreveu (não as de uma reescrita). Homologação na
  Calibrada: **246 de 249** (antes 237), que vira o novo piso; base pessoal igual (41 de 44).
- `tests/test_assunto_exato.py` (com `--loja`): perguntas que a regra decide, escritas de outro jeito que as
  da homologação, e as que ela não pode estragar (1º lugar seguro, "como" × "comando", "serve" × "server",
  reescritas).


## [2.22.0] - 2026-12-14

### Adicionado
- **O assunto da conversa desempata a busca.** Até aqui, cada pergunta era buscada sozinha: depois de
  "como criar uma lista em python", "como declarar uma variável?" caía no fragmento de C. Agora, quando o 1º
  lugar não segue o assunto da resposta anterior e outro aceito segue (mesmo addon ou da mesma família, como
  C 1 e C 2), este passa à frente. Não troca quem declarou exatamente a pergunta, nem quando a pessoa nomeia
  outro assunto ("... em c"): cada addon tem uma **marca** ("c", "python", "sql"), calculada das perguntas
  dele. O padrão de frase também não troca a pergunta por uma reescrita que sai do assunto da conversa
  ("e pegar só os 3 primeiros caracteres de um texto?", depois de uma lista em Python, é fatiar string, e não
  o `LIMIT` do SQL). Nos casos de conversa da homologação: Calibrada e Híbrida 12 de 15 (antes 11), BM25 13
  (antes 11), TF-IDF e Fuzzy iguais; nenhum caso piorou. Homologação completa na Calibrada: 237 de 249 (antes
  236), que vira o novo piso.
- `tests/test_conversa_assunto.py` (com `--loja`): conversas de duas perguntas, inclusive as que mudam de
  assunto.

### Mudado
- **`core/assistente.py` dividido em partes**, uma por assunto, para quem estuda o código: de 2.677 para 840
  linhas, com a criação, o `responder()` e o pipeline. O resto da classe está em `core/assistente_ensino.py`,
  `_addons.py`, `_cofre.py`, `_busca.py`, `_dialogo.py`, `_ponte.py` e `_ajuste.py` (*mixins*: a classe é
  `Assistente(EnsinoMixin, AddonsMixin, ...)`), e as constantes e funções do topo em `core/comum.py`. Os métodos
  foram movidos sem alteração; `from aprendiz.core.assistente import Etapas` (e as outras importações antigas)
  continua funcionando.

### Corrigido
- **Plurais que dependiam do acento**: "fáceis", "úteis", "portáteis", "mísseis", "heróis" e "campi" dão o
  mesmo radical do singular (eram limitação conhecida desde a 2.4). A base é reindexada sozinha ao abrir.

## [2.21.1] - 2026-12-10

### Corrigido
- **"Como ela funciona por dentro?" dentro de uma ferramenta** era respondida como pergunta sobre o próprio Aprendiz
  (a frase é parecida com "como você funciona por dentro?"). Pronome de 3ª pessoa sem nenhuma referência ao Aprendiz
  deixa de valer como autoconhecimento, e a resposta vem do addon da ferramenta. A homologação das conversas com a
  Calculadora RTC passa a exigir as 30 dúvidas (antes, 29).
- `ferramentas/medir.py` no Windows: a memória saía 0 MB (a chamada ao sistema recebia o identificador do processo
  cortado para 32 bits, por falta dos tipos declarados no ctypes). Só a ferramenta de medição era afetada.

## [2.21.0] - 2026-12-09

### Adicionado
- **Levar para outro aparelho** (*Configurações*): *Exportar tudo* gera um `.aprendiz-backup` com o que foi ensinado,
  conversas, addons, configurações, ajuste pessoal e o cofre (ainda cifrado, abre com a mesma senha). A cópia pode
  ser protegida por senha (AES-GCM + scrypt). *Restaurar de uma cópia* confere o arquivo (formato, senha,
  integridade, versão), mostra lado a lado o que vem e o que há hoje e só troca depois de `RESTAURAR`, salvando
  antes o banco atual em `backups/`. Cópias de versões mais novas são recusadas; as mais antigas passam pelas
  migrações.
- Rotas `/api/copia/exportar`, `/api/copia/inspecionar` e `/api/copia/restaurar`.
- **Medição em máquina fraca** (`ferramentas/medir.py`): tempo para instalar os addons da homologação, tamanho do
  banco, abertura (do lançamento do processo até a API pronta), 1ª resposta, tempo por pergunta nas 249 (mediana,
  p95, máximo) e pico de memória no uso e na instalação. Compara com metas para a máquina de referência (1 núcleo,
  2 GB): abertura ≤ 6 s, 1ª resposta ≤ 1,5 s, mediana ≤ 150 ms, p95 ≤ 600 ms, memória ≤ 300 MB. `--registro`
  imprime a linha para `docs/referencia/desempenho.md`, que também traz o roteiro da VM de referência.

## [2.20.0] - 2026-12-08

### Adicionado
- **Esquecer pelo chat**: `esquece a senha do wifi`, `apaga o que eu te ensinei sobre a farmácia` e `esquece isso`
  (logo depois de um ensino) mostram o que vai ser apagado e só apagam depois do *sim* (ou de `todos`, dos
  números `1 e 3`). `não`, ou outra pergunta, cancela. Só apaga o que o dono ensinou: o que veio de addon é
  indicado com o nome do addon, para desativar em *Addons*.
- **Corrigir pelo chat**: `na verdade a senha do wifi é casa456`, `corrigindo: …` e `a senha do wifi mudou, agora é
  casa456` trocam o fato antigo pelo novo e mostram o que era antes.

- **Cofre**: `aprenda em segredo que a senha do banco é …`, `segredo: …`, `proteja isso` e o cadeado da *Base de
  conhecimento* guardam o conteúdo cifrado (AES-GCM, chave derivada da senha do cofre pelo scrypt). A senha é
  digitada numa janela própria, nunca no chat. Com o cofre fechado, a pergunta ainda é achada e a resposta
  oferece o botão *Abrir o cofre*, que repete a pergunta. O segredo não entra no índice de busca, nas exportações
  nem no que fica gravado do chat (histórico, Monitor e título da conversa levam `••••••`). O cofre fecha sozinho
  depois de 5 minutos sem uso. *Esqueci a senha* apaga o cofre e os itens dele. Ao ensinar algo que parece
  sensível (senha, PIN, código, cartão…), o Aprendiz sugere o cofre.
- Rotas `/api/cofre` (estado, `criar`, `abrir`, `fechar`, `redefinir`) e `/api/conhecimentos/{id}/proteger`.

### Mudado
- Nova dependência: `cryptography` (instalada pelos instaladores e pelo `requirements.txt`).
- `a partir de agora…`, `de agora em diante…` e `daqui pra frente…` substituem o fato antigo também sem o addon de
  compreensão.

## [2.19.0] - 2026-12-04

### Adicionado
- **Barra de trabalho**: tarefas demoradas mostram, no alto da tela, um círculo girando com o que está sendo
  feito e o tempo passando, até terminar. Vale para ler, conferir e instalar um addon (os grandes levam alguns
  minutos), instalar um pacote, instalar o addon de uma ferramenta pela loja, aprender com um arquivo, treinar
  o ajuste pessoal e preparar a exportação. Antes, o aviso "Instalando…" sumia em 3 segundos e a tela parecia
  parada até o fim.
- Qualquer outra ação que altere algo e passe de 0,7 s mostra "Processando…" na mesma barra.

## [2.18.0] - 2026-12-04

O Aprendiz passa a abrir uma vez só: com ele já aberto, o botão de uma ferramenta abre a janela nele.

### Adicionado
- **Uma só instância**: abrir o Aprendiz de novo (pelo menu ou pelo botão *Perguntar ao Aprendiz* de uma
  ferramenta) com ele já aberto não sobe um segundo Aprendiz. O pedido vai ao que está aberto, que abre uma
  janela para aquela ferramenta, ou traz à frente a que já existe, e o segundo processo termina na hora. Antes,
  cada clique subia outro servidor sobre o mesmo banco.
- Fechar a janela principal não fecha mais a janela de uma ferramenta: o Aprendiz só termina quando a última
  janela fecha.
- A instância grava a porta e uma senha num arquivo que só o dono lê (`instancia.json`, na pasta de dados), e
  só um pedido com essa senha abre janelas (`POST /api/instancia/abrir`). Se a instância anterior caiu sem
  apagar o arquivo, a nova abre normalmente.

## [2.17.1] - 2026-12-04

### Corrigido
- **A API parava com a opentelemetry-api 1.46**, publicada hoje: ela é instalada junto da FastAPI e mudou
  uma função que a FastAPI 0.165 chama em cada pedido, então todas as rotas respondiam erro. A instalação
  passa a usar a 1.45 ou anterior. Por isso a 2.17.0 não chegou a ser publicada: esta é a primeira versão
  com a homologação das conversas.

## [2.17.0] - 2026-12-04

As conversas no modo ferramenta passam a ser homologadas automaticamente.

### Adicionado
- **Homologação das conversas nas ferramentas** (`tests/test_ponte_homologacao.py`), com os addons reais da
  loja e uma cópia do manifesto de cada ferramenta (`tests/dados/ponte/`). Para a Calculadora RTC Fácil e o
  JasperLivre, confere que cada comando vira a ação certa, que nenhuma dúvida vira comando, que as respostas
  das dúvidas não caem abaixo do piso, que a frase com vários comandos se divide do jeito certo e que *agora
  para…* e *e com o…* repetem o pedido com o valor novo. As frases ficam em `tests/dados/ponte/casos.json`.
- O **Lançamento** só publica uma versão se essa homologação passar, e a **Homologação** (a cada envio à
  `main`) também a roda, no Linux e no Windows. A Homologação da loja de addons passa a rodá-la também: um
  addon de ferramenta que piore as respostas reprova lá.

## [2.16.0] - 2026-12-04

No modo ferramenta, o Aprendiz aprende o jeito de cada pessoa pedir.

### Adicionado
- **Ensinar uma frase**: *quando eu disser fecha a conta, é calcula a nota*. Daí em diante, *fecha a conta*
  executa **calcular_nota** naquela ferramenta. Datas e números ditos junto continuam valendo.
- **Aprender com a reformulação**: se o Aprendiz não entendeu uma frase curta e, logo depois, você pede de
  outro jeito e o comando dá certo, ele pergunta se era o mesmo pedido; *aprenda* guarda a primeira frase.
  Perguntas (*qual…?*, *como…*) nunca viram comando assim.
- *quais frases você aprendeu aqui?* lista as frases de cada ação, e *esquece a frase …* tira uma.
- As frases ficam no banco do Aprendiz, separadas por ferramenta, e valem mesmo sem as palavras de gatilho
  do manifesto (`palavras`).

## [2.15.0] - 2026-12-04

No modo ferramenta, uma frase pode trazer dois ou três comandos.

### Adicionado
- **Vários comandos numa frase**, executados em ordem e numerados na resposta: *adiciona o café com valor
  25,90 e calcula a nota*, *põe o relatório em paisagem e compila*, *adiciona o 09012100 com valor 10,
  adiciona o 18063110 com valor 20 e calcula a nota*. A segunda parte pode só trocar um valor da primeira:
  *calcula o café em 01/07/2027 e depois em 01/01/2028*. Se um passo pergunta algo (o que falta, a
  confirmação, qual dos NCMs), o resto da frase espera a resposta; se um passo falha, os seguintes não são
  executados, e a resposta diz quais ficaram de fora. A frase só é dividida quando todas as partes são
  comandos: *entre hoje e 01/03/2027* continua sendo um pedido só, e o texto depois de dois-pontos nunca é
  dividido.
- Comando curto que é o começo de um exemplo (*compila*, *calcula a nota*) e frase que começa com o verbo de
  uma ação (*adiciona o café com valor 25,90*) passam a ser reconhecidos.

### Corrigido
- *adiciona o campo total decimal*: o tipo escolhido (decimal) não vai mais junto no nome do campo.

## [2.14.0] - 2026-12-04

No modo ferramenta, o último pedido pode ser repetido ou corrigido sem dizer tudo de novo.

### Adicionado
- **Repetir e corrigir o último pedido**: *de novo* repete; *agora para 01/01/2028* troca a data (a última,
  quando a ação tem duas); *e com o chocolate?* troca o produto ou o campo; *agora com valor 30* troca o
  número; *não, era 01/03/2027* corrige o pedido que acabou de falhar. A resposta começa dizendo o que foi
  refeito, e o que grava ou apaga pede confirmação de novo. Perguntas (*e o que é cst?*) e hipóteses (*e se
  fosse 2028?*) continuam indo para as respostas.
- Datas com o nome do mês: *2 de janeiro de 2028*, *1º de março*.

### Corrigido
- *agora para 01/01/2028* em resposta a uma pergunta da ferramenta cancelava o pedido: o "para" era lido como
  "pare". Agora só *para* ou *pare* sozinhos cancelam.
- Um NCM sem pontos (*09012100*) vai inteiro como o produto, e não é mais lido como número.
- O Aprendiz espera até 45 segundos pela ferramenta (eram 15): compilar um relatório grande ou o primeiro
  cálculo logo ao abrir a calculadora passavam disso.

## [2.13.0] - 2026-12-04

No modo ferramenta, o Aprendiz oferece o addon da ferramenta e dá preferência às respostas dele.

### Adicionado
- **Addon da ferramenta com um clique**: quando a ferramenta recomenda um addon (`addon_recomendado` no
  manifesto) e ele não está instalado, um aviso acima da caixa de mensagem oferece **Instalar o addon**. O
  arquivo vem da loja oficial, com o SHA-256 conferido pelo catálogo; sem internet, o aviso explica como
  importar o arquivo baixado em outro computador. Se o addon estiver desativado, o botão é **Ativar**.
- Sem resposta no modo ferramenta e sem o addon dela, o "não sei" diz qual addon instalar.
- **Prioridade do addon da ferramenta**: quando a resposta de outro addon e a do addon da ferramenta cobrem a
  pergunta igualmente bem, vale a do addon da ferramenta. O que o dono ensinou continua acima de tudo.
- Rota `POST /api/addons/loja/{id}`: baixa da loja oficial e instala um addon pelo id.
- Os addons das ferramentas na loja: **Calculadora RTC Fácil · dúvidas e uso** e **JasperLivre · dúvidas e uso**.

### Corrigido
- "A JasperLivre não está aberta": o aviso de ferramenta fechada agora diz "A ferramenta JasperLivre não está
  aberta", certo para qualquer nome.

## [2.12.0] - 2026-12-04

O Aprendiz passa a editar nas ferramentas, e não só consultar.

### Adicionado
- **Ações de edição** pela Ponte Jano, com as ferramentas que as trazem: *adiciona o campo valor decimal*,
  *remove o campo cidade* e *usa esta consulta: select ...* no JasperLivre 0.13; *calcula o café em
  01/07/2027*, *adiciona o chocolate na nota com valor 12,50* e *calcula a nota* na Calculadora RTC Fácil 1.11.
- Texto depois de **dois-pontos** vai como foi escrito para o parâmetro de texto (uma consulta SQL mantém
  vírgulas, aspas e `*`).

### Corrigido
- Um código com pontos (NCM *0901.21.00*) vai inteiro como texto e não é mais lido também como o número 901,21.

## [2.11.0] - 2026-12-04

No modo ferramenta, o Aprendiz mostra o que dá para pedir e passa a responder sobre o que está na tela.

### Adicionado
- **Sugestões clicáveis** acima da caixa de mensagem: uma frase de exemplo por ação da ferramenta. O clique
  preenche a caixa, sem enviar, para ajustar a data ou o produto antes.
- **"O que posso pedir aqui?"** (também *quais comandos*, *ajuda*): a lista das ações da ferramenta, com a
  descrição e um exemplo de cada.
- **Ações de consulta** na Ponte Jano: ações que só leem a tela, para responder sobre o caso do usuário. As
  ferramentas trazem as primeiras: *quais campos tem esse relatório?* e *por que a compilação falhou?* no
  JasperLivre 0.12, *resume a nota* na Calculadora RTC Fácil 1.10.
- `GET /api/ferramentas` traz `sugestoes` (acao, frase, descricao).

## [2.10.4] - 2026-12-04 · LTS

### Corrigido
- **Ponte Jano em computadores de empresa:** as ferramentas só achavam o Aprendiz no perfil de quem o tinha
  aberto. Quando a instalação era feita por outra conta (a da TI, ao pedir administrador), o botão
  *Perguntar ao Aprendiz* não aparecia para quem usa o computador. Agora o instalador (`.msi`, `.deb` e
  `.rpm`) registra o Aprendiz para a máquina inteira, sem precisar abri-lo antes, e tira o registro ao
  desinstalar. Opções novas, usadas pelos instaladores: `--registrar-ponte` e `--remover-ponte`.

## [2.10.3] - 2026-12-04 · LTS

### Corrigido
- **Instalador do Windows agora é `.msi`** (Windows Installer, montado com o WiX), o mesmo padrão do
  JasperLivre e da Calculadora RTC Fácil. Em computadores de empresa, o antivírus barrava o instalador
  anterior (Inno Setup) logo ao abrir; o Windows Installer é o formato que esses ambientes costumam
  liberar. Instala em *Arquivos de Programas*, para todos os usuários (pede administrador), com atalhos no
  Menu Iniciar e na Área de Trabalho. A memória (`%APPDATA%\Aprendiz`) não é apagada ao desinstalar.
  Quem instalou a 2.10.0 a 2.10.2 no Windows: desinstale antes, porque o formato novo não a reconhece.

## [2.10.2] - 2026-12-03 · LTS

### Corrigido
- **Ponte Jano:** no modo ferramenta, uma dúvida parecida com um comando era executada como comando
  (*qual a diferença entre CST e cClassTrib?* virava a comparação de impostos e pedia uma data). As ações
  podem declarar `palavras` no manifesto: sem nenhuma delas na frase (nem uma data, quando a ação recebe
  data), a mensagem segue para a base de conhecimento. Manifestos sem o campo funcionam como antes.

## [2.10.1] - 2026-12-03 · LTS

### Corrigido
- **Ponte Jano:** a confirmação antes de uma ação que grava dizia só o nome técnico, com parênteses vazios
  quando não havia parâmetro ("Vou executar **compilar** ()"). Agora diz o que a ação faz, pela descrição
  do manifesto da ferramenta, e lista os valores só quando há algum.

## [2.10.0] - 2026-12-03 · LTS

Primeira **versão de longo suporte** do Aprendiz e a primeira com **instaladores**: baixe, instale com
dois cliques e use, sem Python, sem terminal e sem internet. A linha 2.10 recebe só correções
([política da LTS](docs/referencia/versionamento.md#versão-de-longo-suporte-lts)). Junta a Ponte Jano
(2.8) e o texto tirado da frase (2.9): com a Calculadora RTC Fácil 1.9 aberta, o botão *Perguntar ao
Aprendiz* abre o assistente ao lado, e ele executa os pedidos na tela da calculadora.

### Adicionado
- **Instaladores com ícone** na página de versões: `.exe` (Windows), `.deb` (Debian, Ubuntu, Mint) e
  `.rpm` (Fedora, openSUSE), além das versões portáteis `.zip` e `.tar.gz`. Levam o executável do
  PyInstaller, com o próprio Python dentro: quem instala não precisa de nada à parte, e o Aprendiz
  funciona sem internet. Atalho no menu (e na Área de Trabalho, se marcado), desinstalador, e a memória
  continua intacta ao atualizar ou desinstalar.
- **Workflow Lançamento** (`.github/workflows/lancamento.yml`): na tag `v*`, monta os instaladores,
  homologa cada um num sistema limpo (Debian, Ubuntu LTS e mais recente, Fedora e Windows: instala,
  abre como usuário comum, conversa, confere o manifesto da Ponte Jano e desinstala) e só então publica,
  com as notas do CHANGELOG e o `SHA256SUMS.txt`. Substitui a etapa de executáveis do workflow Testes.

### Corrigido
- Com a variável `XDG_DATA_HOME` definida mas vazia, a memória ia para uma pasta relativa (dentro da
  pasta de onde o Aprendiz era aberto) em vez de `~/.local/share/aprendiz`.

## [2.9.0] - 2026-12-03

O Aprendiz entende o que você já disse no comando: em *qual a diferença de imposto do chocolate entre
hoje e 01/03/2027*, ele não pergunta mais qual é o produto.

### Adicionado
- **Ponte Jano: texto tirado da frase.** Quando a ação tem um parâmetro de texto, o valor é o trecho
  da mensagem que não está nos exemplos da ação, sem datas, números e palavras vazias nas pontas
  ("sobre o item **café torrado** de hoje" → "café torrado"). Com dois parâmetros de texto, o Aprendiz
  não adivinha: pergunta cada um. Se a ferramenta achar o texto ambíguo, as opções aparecem como antes.

## [2.8.1] - 2026-12-03

### Corrigido
- **Ponte Jano:** o botão *Perguntar ao Aprendiz* das ferramentas não abria nada. O comando do
  manifesto (`python -m aprendiz`) só funciona de dentro da pasta do projeto, e a ferramenta o rodava
  da pasta dela. O `aprendiz.json` agora leva `pasta_trabalho`; no executável empacotado, o comando é
  o próprio executável.

## [2.8.0] - 2026-12-03

O Aprendiz passa a trabalhar junto com as ferramentas do Projeto Jano. Aberto de dentro de uma
ferramenta, ele entende comandos ("quanto é 7 mais 8", "compara o imposto de hoje e de 01/03/2027"),
pergunta o que falta e executa a ação na própria ferramenta. Tudo na máquina, sem rede.

### Adicionado
- **Ponte Jano** ([contrato](docs/referencia/ponte.md)): as ferramentas declaram suas ações num
  manifesto numa pasta compartilhada (nível do sistema e do usuário) e recebem os pedidos por um
  canal HTTP só em `127.0.0.1`, com token privado renovado a cada abertura.
- **Capacidade `ponte`** (`aprendiz/capacidades/ponte.py`): escolhe a ação pelas frases de exemplo,
  tira datas ("hoje", "amanhã", 01/03/2027) e números (inclusive por extenso) da mensagem, pergunta
  um parâmetro de cada vez, pede confirmação nas ações que gravam e repassa as opções quando a
  ferramenta acha o pedido ambíguo. Responder "não" cancela.
- **Modo ferramenta**: `executar.sh --ferramenta <id>` abre o Aprendiz como painel estreito, com o
  selo da ferramenta no topo; só nesse modo os comandos são executados.
- **Registro automático**: a cada abertura o Aprendiz grava o manifesto `aprendiz.json`, que faz as
  ferramentas mostrarem o botão *Perguntar ao Aprendiz*.
- `GET /api/ferramentas` lista as ferramentas instaladas; `POST /api/chat` aceita `ferramenta`.
- `ferramentas/ponte_teste.py`: ferramenta de exemplo (soma) para estudar e testar a ponte.

### Corrigido
- Ctrl+C no terminal com a janela aberta encerra sem traceback.

### Documentação e homologação
- **README enxuto** (de 307 para 129 linhas): o que é, plataformas homologadas, instalar, primeiros
  passos e links. O detalhe foi para [Recursos](docs/guias/recursos.md),
  [Desenvolvimento](docs/guias/desenvolvimento.md), a trilha do código no
  [índice dos docs](docs/README.md#trilha-do-código) e a visão geral de
  [Algoritmos](docs/estudo/algoritmos.md#visão-geral).
- **Homologação por plataforma**: o workflow [homologacao.yml](.github/workflows/homologacao.yml)
  roda as homologações com os addons da loja em Debian, Fedora, Ubuntu (LTS e mais recente) e
  Windows; `tests/test_loja_homologacao.py` ganhou a base pessoal (piso 41/44, inventa no máximo
  1) e o piso do Híbrido subiu para 237. Roteiro manual de 12 itens e tabela de registro em
  [Homologação](docs/referencia/homologacao.md); `homologar.py --registro` gera a linha pronta.
- **Repositório no GitHub**: formulários de issue (*Problema*, *Resposta errada*, *Ideia*) no lugar
  dos modelos em texto, sem issue em branco; Dependabot para as actions e as dependências Python;
  workflows só com permissão de leitura; política de segurança com o link do aviso em sigilo.

## [2.7.0] - 2026-11-24

O Aprendiz para de responder com segurança o que não sabe: quando falta a palavra que diferencia
a pergunta ("senha do **banco**" com só a senha do wifi na base), ele avisa e mostra o mais perto.
Uma homologação nova mede o uso principal, a base pessoal do dono.

### Adicionado
- **Homologação da base pessoal** (`homologar.py --pessoal`): 16 fatos inventados ensinados
  pelo dono e 44 perguntas sobre eles, incluindo 12 sem resposta que medem quanto o Aprendiz
  inventa. Ponto de partida (2.6.0, Calibrada): 35/44, recusou 5 de 12 e inventou 7.
- **Resposta "incerto"**: quando o núcleo da pergunta está no conhecimento mas o que a
  especifica não ("senha do **banco**" com só "senha do wifi"), o Aprendiz avisa que não tem e
  mostra o mais perto, com 👍/👎 e Corrigir. Em addons, só quando o núcleo está no título. Base
  pessoal: 41/44 e inventou 1 de 12 (era 7); homologação dos addons sem mudança (234/249). Ver
  [Compreensão](docs/estudo/compreensao.md#especificador-que-falta-a-resposta-incerto-27).

### Corrigido
- **Padrão de frase não passa mais por cima de uma resposta melhor**: "os 3 primeiros
  caracteres de uma string" era reescrita pelo padrão "<n> primeiros" e respondida com o LIMIT
  do SQL. Agora a pergunta original vence quando o 1º lugar dela tem no título uma palavra da
  pergunta que o 1º da reescrita não tem **e** confiança maior. Calibrada na homologação: 236/249
  (era 234); Híbrido sem mudança (237).

## [2.6.0] - 2026-11-23

O Aprendiz passa a aprender com o dono: cada 👍, 👎, "não era isso" e correção ajusta a busca
no próprio aparelho, sem internet. A busca Calibrada, com pesos aprendidos, vira a padrão, e a
conversa entende mais jeitos de ensinar e de escrever.

Os addons **Compreensão do português 2.1.0** e **Diálogo do português 2.2.0** da loja oficial
exigem esta versão.

### Mudado
- **A busca padrão passa a ser a Calibrada** (era a BM25). No teste ela acerta 64,2% (BM25
  58,4%) e inventa em 66,2% das perguntas sem resposta (BM25 83,8%); na homologação, 234/249
  (BM25 227). Quem escolheu outra busca nas Configurações continua com a sua.

### Adicionado
- **Jeitos de ensinar vindos do addon**: a seção `ensino` do `compreensao.json` traz outros
  começos de ensino ("a partir de agora…", "fica sabendo que…", "anota aí:…"), que viram fato
  ou nota pelas regras de sempre. Pergunta (`?`) nunca é ensino. Ver
  [Compreensão](docs/estudo/compreensao.md#jeitos-de-ensinar-26).
- **O mais recente vale**: "a partir de agora a senha do wifi é casa456" substitui o fato antigo
  de mesma pergunta e mostra o que era antes. Sem "a partir de agora" (ou "de agora em diante",
  "daqui pra frente"), os dois fatos continuam valendo juntos.
- **Ajuste pessoal da Calibrada**: 👍/👎 nas respostas, "não era isso" e Corrigir viram
  exemplos (tabela `avaliacoes`). A partir de 5, a Calibrada treina no próprio aparelho, em
  Python puro, com os pesos puxados de volta para os oficiais (regularização L2 em direção ao
  modelo oficial). Nova seção em Configurações, rotas `/api/avaliar` e `/api/ajuste`. Ver
  [Algoritmos](docs/estudo/algoritmos.md#ajuste-pessoal-a-calibrada-aprende-com-você-26).
- **Ajuste no addon** (`ajuste.json`, classificação `parametros`): exportar leva os pesos do
  ajuste pessoal para outra máquina, só números. Vale o do dono, depois o de um addon ativo,
  depois o oficial; quem treina por cima de um addon parte dos pesos dele.
- **Calibrada, sinal `pares`**: pares de palavras vizinhas da pergunta que também são
  vizinhos no texto. O treino (`ferramentas/treinar_calibrado.py`) passa a juntar a cada pergunta
  de treino cópias com ruído (cortesia, abreviação, sem acento, letras trocadas); o teste
  continua limpo. `--limiar` em `homologar.py` e em `treinar_calibrado.py` mede outros limiares
  sem mudar o app.
- **Decisão de responder com sinais do 1º lugar**: a 2ª etapa da Calibrada também lê
  `topo_cobertura_idf`, `topo_pares`, `topo_cobre_assunto`, `topo_melhor_assunto`,
  `topo_consenso_hibrido` e `topo_termos`. Modelos antigos seguem com os dois sinais de antes.
- **Intenção com erro de escrita**: uma palavra desconhecida vira a mais parecida dos exemplos
  de intenção, se a semelhança for de 80% ou mais ("valew" → "valeu", "obrigadoo" →
  "obrigado"). A Compreensão do português ganhou exemplos de agradecimento como "com certeza
  valeu" e "beleza valeu".
- Casos de ensino na homologação (`ferramentas/homologar.py`, grupo "ensino").
- Documento [Versionamento](docs/referencia/versionamento.md): o que faz cada número subir.

## [2.5.1] - 2026-11-22

Uma suíte de testes nova, mais dura, procurou erros que ninguém tinha pensado em escrever, e
achou vários. Esta versão traz os testes e as correções. A homologação com os addons da loja
continua igual (Híbrido 231/243) e as perguntas reescritas (com "por favor", letras trocadas,
abreviações) passaram a acertar como as originais.

### Adicionado
- **Testes metamórficos** (`tests/test_metamorficos.py`): maiúsculas, acentos, cortesia, "me
  explica", letras trocadas, singular/plural e espaços não podem mudar a resposta, nos cinco
  algoritmos de busca, inclusive numa base com armadilhas ("favor", "milhas" × "linhas").
- **Fuzz** (`tests/test_robustez.py`): emoji, SQL, HTML, números gigantes, textos de 5 mil
  palavras e texto aleatório em todas as combinações de busca × resposta.
- **Invariantes** (`tests/test_invariantes.py`): determinismo, ordem de ensino, ensinar e
  esquecer, instalar/remover/desativar addon, exportar e importar, banco reaberto e seis
  threads perguntando ao mesmo tempo.
- **Propriedades dos modelos** (`tests/test_modelos.py`): Naive Bayes, regressão logística da
  Calibrada, TF-IDF, RRF e TextRank, com dados gerados por semente fixa.
- **Homologação como teste** (`tests/test_loja_homologacao.py`, opcional:
  `pytest --loja ../aprendiz-addons`): pisos de acerto por busca e pisos metamórficos.
- Documento [Como o Aprendiz é testado](docs/estudo/testes.md).

### Corrigido
- **Correção de digitação:** letras trocadas de lugar ("snhea", "lihnas") contam como um erro
  só (distância OSA), e não dois. Num empate, ganha a palavra que forma par com a vizinha e a
  mais frequente. O texto corrigido agora também chega ao dicionário e aos padrões de frase.
- **Plurais:** "animais", "papéis", "lençóis", "azuis", "homens", "meses", "países", "pães",
  "limões", "mulheres", "mães", "bois", "leis" e outros passam a ter o mesmo radical do
  singular. Uma palavra de três letras que é o assunto ("pão" → "pães da padaria") passa a
  valer como assunto.
- **Números:** "2 mil", "3 milhões", "dois bilhões" e o separador de milhar ("1.234.567").
- **Cortesia:** "por favor", "por gentileza", "pfv", "obrigado", "valeu" no começo ou no fim
  não entram mais na busca ("por favor" achava o conhecimento sobre "favor").
- **Diálogo:** "me fala qual é a senha do wifi" não é mais tratado como assunto vago.
- **Entidades:** datas ISO ("2026-03-12") e CEP ("01310-100") são reconhecidos; datas e
  horários impossíveis ("31/02", "29/02/2023", "25:99") são descartados.

### Limitações conhecidas
- Plurais que dependem do acento ("fácil"/"fáceis", "herói"/"heróis") ficam registrados como
  `xfail` em `tests/test_correcoes_251.py`.

## [2.5.0] - 2026-11-19

Reorganização do repositório: cada pasta responde a uma pergunta, a raiz ficou só com o que
quem chega precisa ver, e a documentação ganhou um índice. **Nenhum comportamento mudou**: as
respostas, o banco e os addons são os mesmos.

### Mudado
- **Raiz:** de 24 para 16 itens. Ficam os instaladores e executores (`instalar.*`,
  `executar.*`), `README`, `CHANGELOG`, `LICENSE`, `pyproject.toml`, `requirements.txt` e as pastas.
  - `empacotar.sh`, `empacotar.bat`, `iniciar.py` e `ferramentas/instalar-windows.ps1` →
    `distribuicao/` (os scripts de empacotamento voltam sozinhos para a raiz do projeto).
  - `requirements-dev.txt`, `-janela.txt` e `-treino.txt` → `requirements/dev.txt`,
    `janela.txt` e `treino.txt`.
  - `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md` e `SECURITY.md` → `.github/`, onde o GitHub
    continua a mostrá-los.
  - `benchmarks/comparar.py` → `ferramentas/comparar.py`; os dados vão para `ferramentas/dados/`.
- **Pacote `aprendiz/`:** nenhum módulo solto na raiz do pacote.
  - `aplicativo/`: `config.py`, `configuracoes.py`, `atualizacao.py` e `desktop.py`.
  - `addons/`: `pacote.py` (o antigo `addons.py`), `recursos.py`, `normas.py` e, saindo de
    `core/`, `exportacao.py` e `recomendacao.py`.
  - `capacidades/`: saindo de `core/`, `compreensao.py`, `dialogo.py`, `dicionario.py` e
    `revisao.py`.
  - `core/` fica só com o pipeline: `assistente.py`, `teia.py`, `padroes.py`, `expressao.py`
    e `monitor.py`.
- **Documentação:** `docs/README.md` (índice, com por onde começar em cada nível) e três pastas:
  `docs/estudo/` (algoritmos, linguagem, compreensão, revisão, Monitor), `docs/guias/` (addons,
  criar algoritmo, empacotamento) e `docs/referencia/` (arquitetura e estrutura). A arquitetura
  ganhou uma tabela com a pergunta que cada pasta responde.

### Para quem tem código que importa o Aprendiz
| Antes | Agora |
|---|---|
| `from aprendiz import addons` | `from aprendiz.addons import pacote` |
| `from aprendiz import recursos, normas` | `from aprendiz.addons import recursos, normas` |
| `from aprendiz import config, configuracoes` | `from aprendiz.aplicativo import config, configuracoes` |
| `aprendiz.atualizacao`, `aprendiz.desktop` | `aprendiz.aplicativo.atualizacao`, `aprendiz.aplicativo.desktop` |
| `aprendiz.core.exportacao`, `aprendiz.core.recomendacao` | `aprendiz.addons.exportacao`, `aprendiz.addons.recomendacao` |
| `aprendiz.core.compreensao`, `dialogo`, `dicionario`, `revisao` | `aprendiz.capacidades.…` |
| `bash empacotar.sh` | `bash distribuicao/empacotar.sh` |
| `pip install -r requirements-dev.txt` | `pip install -r requirements/dev.txt` |
| `python benchmarks/comparar.py` | `python ferramentas/comparar.py` |

`python -m aprendiz`, `instalar.*` e `executar.*` continuam iguais. Quem instalou pelo código
recebe a mudança com "verifique e atualize", como sempre.

## [2.4.0] - 2026-11-19

O repositório passa a ser voltado a **desenvolvedores e estudantes de IA**, do iniciante ao
avançado: uma atualização interna (busca Calibrada, com pesos aprendidos) e uma de interface (o
Monitor, que mostra o que acontece por dentro de cada resposta).

### Adicionado (interface)
- **Monitor** (`aprendiz/web/monitor.js`): painel fixo à direita do chat, no lugar do "Por que
  respondi isso?". Cada mensagem tem o botão **Ver no monitor**.
  - **Pipeline ao vivo:** cada etapa aparece assim que termina, com tempo, início (gráfico de
    Gantt) e dados. A **câmera lenta** espaça as etapas para acompanhar o raciocínio.
  - **Busca:** candidatos, confiança × limiar e, na busca Calibrada, a conta inteira
    (`z = viés + Σ peso·sinal`, `p = σ(z)`), a contribuição de cada sinal num gráfico e a 2ª
    etapa, que decide se responde.
  - **Modelo:** ficha técnica com a **contagem de parâmetros** por componente e por tipo
    (aprendidos, estatísticas, pré-treinados, hiperparâmetros), o treino da Calibrada e o
    ambiente. Com os addons da homologação, ≈ 1,77 milhão de parâmetros, menos de mil aprendidos.
  - **Desempenho:** tempo médio de cada etapa, p90 e memória do processo na sessão.
  - **Glossário:** 34 termos técnicos, de *token* a *validação cruzada*.
  - Dois níveis de leitura: **Iniciante** (palavras simples) e **Avançado** (nomes técnicos,
    fórmulas e o JSON bruto de cada etapa).
- `POST /api/chat/fluxo`: o pipeline ao vivo em NDJSON (uma linha por etapa e, no fim, a
  resposta). `Etapas` ganhou um *ouvinte*, e `Assistente.responder()` aceita `ouvinte=`.
- `GET /api/modelo` e `aprendiz/core/monitor.py`: a ficha técnica e a memória do processo
  (`meta.explicacao.memoria_mb` em cada resposta).
- `docs/monitor.md`: as abas, o fluxo ao vivo, o que conta como parâmetro e exercícios.
- README reescrito para o novo público: para quem é, o Monitor e a trilha de estudo.

### Corrigido
- Na explicação da busca, **aceito** passa a dizer se o candidato passou de verdade (limiar,
  folgas e regra do assunto), e não só se a confiança chegou ao limiar.

### Adicionado (busca)
- **Busca Calibrada** (`aprendiz/algoritmos/busca/calibrado.py`), o primeiro algoritmo com
  pesos **aprendidos**. Em vez das regras fixas do assunto (folgas de 80% e 60%, palavra
  forte, consenso), uma regressão logística pesa os sinais de cada candidato: confiança e
  posição em BM25, TF-IDF e Fuzzy, cobertura ponderada pela raridade, quanto a pergunta bate
  no assunto declarado, pergunta idêntica a uma variação e as próprias regras fixas, que
  viram sinais como os outros.
  - **Duas etapas:** a 1ª dá a chance de cada candidato ser a resposta e ordena; a 2ª olha a
    nota do 1º lugar e a distância para o 2º e dá a chance de o 1º estar certo. Essa chance é
    a confiança.
  - **Limiar 0,25, tirado do custo:** certo vale +1, errado −1 e "não sei" −0,5; responder
    compensa quando a chance passa de 0,25. Ajustável em Configurações (`limiar.calibrado`).
  - No painel "Por que respondi isso?", cada candidato mostra a chance e os sinais que mais
    pesaram.
  - Nenhuma dependência nova no app: os pesos ficam em `calibrado_pesos.py` (gerado) e a conta
    é uma soma em Python puro.
- **Treino** (`ferramentas/treinar_calibrado.py`, com scikit-learn em `requirements-treino.txt`,
  separado para não pesar na instalação de desenvolvimento):
  monta perguntas rotuladas a partir das variações dos addons (uma variação de cada fragmento
  sai do índice e vira pergunta; 10% dos fragmentos são removidos para ensinar a recusar),
  separa treino e teste pelo fragmento, escolhe a regularização por validação cruzada e mede
  o resultado no teste. As 772 perguntas ficam em `benchmarks/conjunto_calibrado.json`.
- `ContextoBusca.sinais_assunto`: as medidas do assunto declarado, entregues pelo `Assistente`
  a qualquer algoritmo que queira usá-las.

### Resultados
- **No teste** (240 perguntas que o modelo não viu): o Calibrado acerta 59,9% (BM25 58,7%,
  Híbrido 52,9%), erra 22,1% (34,9% e 40,1%) e inventa resposta em 57,4% das perguntas sem
  resposta (83,8% nos dois); em troca, recusa 18,0% (6,4% e 7,0%).
- **Benchmark de exemplo:** 100% de acerto e não inventa em 4 de 5, o melhor resultado.
- **Homologação:** 221 de 243 (Híbrido 231, BM25 227). As regras fixas foram ajustadas com
  essas mesmas perguntas; o teste mede melhor a generalização. O padrão continua sendo o BM25.

### Testes
- `tests/test_calibrado.py`: sigmoide, cobertura ponderada, soma dos sinais, 2ª etapa, pesos
  gravados conferem com os sinais medidos, seletor, configurações e limiar do dono.

## [2.3.1] - 2026-11-19

### Corrigido
- **Confusão entre domínios.** "É possível listar ou indicar traduções ou variações da palavra
  aldeia em português?" era respondida com um índice de SQL. Três causas, três correções:
  - **Falsa flexão:** "indicar" casava com "índice" pelo começo igual. Com o addon de
    vetores, palavras de mesmo começo só contam como flexão se forem da mesma família de
    sentido (`Lexico.sem_relacao()`, cosseno ≥ 0,15). O mesmo valia para "numerar"/"número".
  - **Folga com pouca evidência:** quem batia numa única palavra de contexto ("português")
    era aceito abaixo do limiar. A folga agora exige duas palavras do assunto ou uma
    palavra forte (`PALAVRA_FORTE`).
  - **Pedido de dicionário não reconhecido:** o dicionário agora entende pedidos educados
    ("é possível listar…", "você pode me mostrar…"), listas ("traduções ou variações") e
    "sinônimos", "traduções" e "equivalentes" de uma palavra. A pergunta da aldeia responde
    *tabanka* (Guiné-Bissau) e *suku* (tétum).
- **Pedido sobre a palavra sem verbete** ("sinônimos de vilarejo"): responde que não encontrou
  a palavra nos dicionários, em vez de mostrar um texto qualquer que cita "sinônimos". O que o
  dono ensinou com exatamente essa pergunta continua valendo.

### Testes
- `tests/test_confusao.py` e o grupo **confusão** na homologação. Na homologação com os addons
  da loja, todos os algoritmos melhoraram e nenhum caso piorou: Híbrido 226 → 231 de 243,
  BM25 222 → 227, TF-IDF 206 → 211, Fuzzy 159 → 162.

## [2.3.0] - 2026-11-19

### Adicionado
- **Pacote de addons** (`.aprendiz-pacote`): a loja oficial deixa marcar vários addons (ou
  "Marcar todos" num grupo) e baixar um arquivo só, com as dependências incluídas e já na
  ordem de instalação. No Aprendiz, **Importar addon** aceita o pacote: uma confirmação com a
  lista (novo, atualiza ou reinstala) e a instalação de todos; um addon com problema não
  impede os outros. Cada addon do pacote é conferido pelo SHA-256 do `pacote.json`; se algum
  não confere, o pacote inteiro é recusado.

## [2.2.0] - 2026-11-19

### Adicionado
- **Atualização sob pedido** (`aprendiz/atualizacao.py`): um gatilho, nunca automático.
  - No chat: "verifique atualizações" mostra o que há de novo; "verifique e atualize" (ou
    "atualize") aplica. Na janela de addons, o botão **Verificar e atualizar** faz o mesmo.
  - Addons: lê o `catalogo.json` da loja oficial, baixa os instalados com versão maior, confere
    o SHA-256 e instala pelo caminho de sempre (versão mínima do app, dependências). Um addon
    com problema não impede os outros.
  - App: instalado pelo código (pasta com `.git`), faz `git pull --ff-only`, reinstala as
    dependências e pede para reiniciar; executável, aponta a página da última release.

## [2.1.1] - 2026-11-19

### Corrigido
- **"Quais as variações de aldeia em português?"** respondia sobre o português de Moçambique. O
  dicionário passa a entender "variações de X", "outras formas de dizer X" e "X nos países"
  como "como se diz X" em todos os lugares (e "em português" aqui não é a região).
- Em "como se diz X", a lista de lugares já responde: a teia dos verbetes (equivalências) só
  entra no sentido direto ("o que é grana").

### Homologação
- Grupo **contexto**: 12 perguntas em sequência na mesma conversa ("o que é git" → "e como salvo
  uma versão do código?"), escritas antes de mexer no código.
- Testados e descartados (não mudaram nenhum acerto): peso extra para o addon da resposta
  anterior, busca mais funda só nesse addon e juntar a pergunta anterior quando há pronome
  ("por ele"). As falhas que sobram são de palavra, não de contexto: flexão ("salvo" x
  "salvar"), assunto em outro addon (`ROW_NUMBER` no SQL avançado depois do GROUP BY do básico)
  e padrão de frase que leva para outro assunto ("3 primeiros" → LIMIT).

## [2.1.0] - 2026-11-19

Todos os addons de conhecimento da loja passam a ter teia de porquês (C, C++, utilidades e
idiomas). Os addons de idiomas e o `dialogo-portugues` 2.1.0 exigem este app (relação
`equivale`).

### Mudado
- O operador seta do C (`p->campo`) vira "seta" na normalização, em vez de sumir com a
  pontuação (versão 6 das regras de normalização: a base é reindexada ao abrir).
- **Erro de digitação só para palavra desconhecida também no assunto**: "seta" existe, então
  não conta como "set" mal digitado ao comparar a pergunta com o assunto de cada fragmento
  (antes, "usar -> em c" caía no `std::set` do C++).

- **Quem declarou exatamente a pergunta vem primeiro**: se a pergunta é a de um fragmento (ou
  uma variação dele), ele passa à frente dos que só batem no assunto.
- **Definição desempata pelo fragmento que define**: em "o que é c?", vale "o que é a linguagem
  c", e não "laço for em c" ("for" é palavra vazia em português e some da comparação).

- **Relação `equivale` na teia**: liga a mesma ideia em variedades diferentes da língua
  ("grana", no Brasil; "kumbu", em Angola). Os addons de linguagem podem dar frases para ela.
- **Dicionário com teia (resposta Trabalhada)**: depois do verbete, vêm as equivalências em
  outros lugares e os falsos amigos ("mina": moça no Brasil, filho em São Tomé), até 5 de cada,
  só de addons ativos. Com mais de um sentido, cada grupo diz de qual sentido é.

- `criar_addon.py` avisa quando um addon de idioma (com `regiao`) não tem `norma.json`, que é
  gerado e fica fora do git.

### Homologação
- Leva idiomas: 12 perguntas novas e os oito addons de gírias e expressões na lista; o
  esperado `texto:` confere o que a resposta diz.
- Leva utilidades: 15 perguntas novas (terminal Linux, atalhos do Windows e conversões).
- Leva C++: 15 perguntas novas (escritas antes dos porquês) e os três addons de C++ na lista.

## [2.0.1] - 2026-11-19

### Mudado
- **Fragmento com teia precisa bater no assunto**: se o conhecimento declara o que trata (teia),
  citar a palavra no meio do texto não basta ("qual a capital da França?" não é respondida por um
  tutorial que usa a frase de exemplo).
- **Conversa social só vira pergunta pelo assunto declarado**: "valeu, ajudou muito" continua
  conversa, mesmo com "ajudou" num texto da base.
- **Começo comum mais rígido em palavras curtas**: em palavras de 5 letras, a folga de flexão
  juntava palavras diferentes ("valeu" e "vale").

### Documentação
- `docs/arquitetura.md`: o caminho de uma mensagem com as etapas da 2.0 e a seção "Teia,
  padrões e expressão"; `docs/linguagem.md`: números e contas e o desempate do corretor;
  `docs/criar-algoritmo.md`: a resposta Trabalhada como exemplo.
- Os cinco addons "Aprendiz por dentro" (loja) descrevem a 2.0 e têm teia de porquês; a
  homologação ganhou perguntas sobre o próprio Aprendiz.

## [2.0.0] - 2026-11-19

A 2.0 muda o Aprendiz de uma busca que devolve o texto guardado para um assistente que
entende o pedido e explica os porquês. Os addons ganham uma **teia de porquês**: cada fragmento
diz por que é assim e a que outros fragmentos se liga, inclusive em outros addons. Na
homologação com os addons reais da loja, a busca Híbrido acerta 150 de 158 perguntas de gente
de verdade, incluindo três baterias de perguntas inéditas.

### Adicionado
- **Resposta Trabalhada** (`algoritmos/resposta/trabalhada.py`): o fato achado e a cadeia de
  porquês, contada em profundidade, com frases dos addons de linguagem. Sem teia, responde como
  a Direta. "Não entendi" vai um nível mais fundo: os porquês ou a base de cada conceito.
- **Teia de porquês** (`core/teia.py`): percurso em largura a partir do conhecimento achado, até
  3 níveis, parando nas raízes, sem repetir fragmento e cortando o elo que sai do assunto. Só as
  relações de causa descem; as laterais valem no nível 1. Atravessa addons (`addon:ref`) e
  ignora os desativados. Aparece em "Por que respondi isso?".
- **Expressão** (`core/expressao.py`): seção `expressao` no `compreensao.json` dos addons de
  linguagem, com frases para abertura, fechamento e cada relação. Os addons somam frases, uma é
  sorteada a cada resposta, sem repetir a anterior.
- **Padrões de frase** (`core/padroes.py`): seção `padroes` no `compreensao.json`, com
  estruturas que dizem um conceito ("quantos * cada *" → agrupar). As lacunas são o exemplo e
  saem da busca; vence o padrão mais específico. Só troca a pergunta se a reescrita achar
  resposta.
- **Números e contas numa forma só** (`linguagem/numeros.py`): "2+2", "dois mais dois" e
  "2 mais dois" viram `2 soma 2`.
- **Homologação** (`ferramentas/homologar.py`): perguntas reais contra os addons da loja, com
  baterias de perguntas inéditas escritas antes de cada mudança.
- `criar_addon.py --junto`: mede a recomendação com os addons essenciais de linguagem instalados.

### Mudado
- **A resposta precisa falar do assunto**: o candidato precisa de uma palavra informativa da
  pergunta no que ele declara tratar (pergunta, variações, `A:`) ou, se não tiver, de todas elas
  no texto. Erro de digitação só em palavra que não existe ("copa" não é "cópia"). Em "o que é
  X?", o X precisa estar no assunto declarado.
- **Assunto declarado pesa na escolha**: palavra na pergunta do fragmento vale 2, nos assuntos
  vale 1, multiplicado pela raridade entre os títulos; palavras comuns valem metade, siglas de 3
  letras contam quando batem exatamente e o gerúndio casa com o infinitivo. Quem bate no assunto
  é aceito até 80% do limiar (o melhor de todos, até 60%), exceto quando o dono definiu o limiar.
- **Assunto conhecido não é conversa social**: "me fala de banco de dados" vira pergunta.
- **Correção determinística**: a mesma pergunta é sempre corrigida do mesmo jeito; entre
  correções iguais, vence a que forma um par existente na base ("grup by" → "group by").
- **Recomendação de algoritmo**: desconta perguntas fora do assunto respondidas mesmo assim, e o
  Híbrido só perde se outro for 5 pontos melhor.
- Esquema do banco 9 (coluna `conhecimentos.teia`); bancos antigos são migrados ao abrir.

### Formato de addon
- `perguntas.txt` aceita, antes do `R:`, as linhas `F:` (ref), `A:` (assuntos: os nomes do
  próprio conceito), `Q:` (porquê: `relação | explicação | -> ref`) e `N: raiz`.
- `compreensao.json` aceita as seções `expressao` e `padroes`.
- Addons convertidos pedem o Aprendiz 2.0 (`app.versao_minima`); os do formato anterior seguem
  funcionando na 2.0.

### Limitações conhecidas
- A busca é por palavras: perguntas com o assunto escondido atrás de um verbo genérico
  ("transformar meu script em um .exe") ou com palavras muito comuns ("numerar as linhas")
  podem cair noutro fragmento. As perguntas que ainda falham estão na homologação.
- O contexto da conversa ainda não pesa na escolha do assunto.
- A busca por vetores na ordenação foi testada e descartada (piorou a homologação).

## [1.0.0] - 2026-11-18

Primeira versão estável. A compreensão e o diálogo do português passam a conviver com vários
addons de linguagem ao mesmo tempo, e a interface explica melhor cada modelo.

### Adicionado
- **Vários addons de linguagem juntos** (`aprendiz/linguagem/resolucao.py`): abreviações e
  sinônimos de todos os addons ativos são juntados com regras fixas: o dono vence; o mesmo
  termo com valores diferentes em addons diferentes vira **conflito** e não é trocado até o
  dono escolher; cadeias de sinônimos (`a → b → c`) são seguidas e ciclos são resolvidos pelo
  menor termo. Veja "Vários addons juntos" em `docs/linguagem.md`.
- **Tela Linguagem**: quadro de conflitos (um clique escolhe a opção) e a lista, só leitura, das
  entradas vindas dos addons ativos, com a origem. `GET /api/linguagem` ganhou `de_addons` e
  `conflitos`.
- **Nomes dos modelos**: cada algoritmo tem apelido (Rápido, Didático, Tolerante, Equilibrado,
  Fiel, Resumo), "quando usar" e custo (leve, médio, pesado), exibidos no seletor e em "Como
  funcionam os algoritmos". `GET /api/algoritmos` ganhou `apelido`, `quando_usar` e `custo`.
- **Juntar e reinterpretar** (etapa 5b do pipeline, `docs/compreensao.md`):
  - **panorama**: "o que você sabe sobre o carro?" junta numa lista tudo o que a base sabe sobre o
    assunto. Novo tipo de pergunta `panorama` (`recursos.TIPOS_PERGUNTA`);
  - **pedido composto**: "qual a senha do wifi e o horário da farmácia?" responde as duas partes;
    se uma parte não tem resposta, entrega o resto e diz o que faltou;
  - **só o assunto**: "quero fazer um bolo" busca de novo só por "bolo" quando a frase inteira
    não acha nada.
- **`ferramentas/conferir_addons.py`**: confere conflitos, cadeias e ciclos de linguagem entre
  arquivos `.aprendiz` antes de publicar (sai com código 1 se houver conflito).

### Mudado
- **Sinônimos pelo lema**: sem sinônimo para a palavra escrita, o pipeline tenta o lema dela
  ("automóveis" → "automóvel" → "carro"). A versão da normalização foi para 4, então a base é
  reindexada sozinha ao abrir.
- **Visual 1.0**: resposta do assistente sem balão (lida como texto), compositor flutuante,
  cantos e sombras mais suaves (seção 9 de `aprendiz/web/estilo.css`).

### Corrigido
- **Híbrido (RRF)** exige consenso para aceitar um resultado: um algoritmo confiante sozinho
  não basta mais. "Você tem nome?" e "nome de cachorro" deixam de responder com a regra do
  trema ("nomes estrangeiros"). O motivo aparece em "Por que respondi isso?" (`consenso`).
  Veja `docs/algoritmos.md`.
- **Autoconhecimento** ignora marcadores de conversa no começo ("mas", "e aí", "então") e
  reconhece variações pelas palavras-chave: "mas você tem nome?" e "como você se chama?"
  respondem quem é o Aprendiz, em vez de cair na busca ou num cumprimento.
- **"Talvez você esteja procurando"** só sugere conhecimentos com pelo menos uma palavra em
  comum com a pergunta ("o que é um animal?" não sugere mais "me empresta ou empresta-me").

## [0.9.0] - 2026-11-18

### Adicionado
- **Diálogo** (`aprendiz/core/dialogo.py`): seção `dialogo` no `compreensao.json`, com
  aberturas, palavras de conversa, continuações e **atos de fala** (pedir ajuda, desabafar,
  pedir opinião, pergunta reflexiva, elogio, crítica, "não entendi", "não era isso", "sim",
  "não" e crise). A ação de cada ato é de uma lista fechada (`recursos.ACOES_DIALOGO`). Veja
  "Diálogo" em `docs/compreensao.md`.
- **Contexto da conversa**: a última troca (pergunta, resposta, fontes, candidatos e
  recomendação) é usada por "não entendi" (texto inteiro da fonte), "não era isso" (outros
  candidatos), "sim" (ativa o addon recomendado e responde de novo) e pelas continuações
  ("e em Portugal?" reescreve a pergunta anterior; a resposta mostra como foi entendida).
- Etapa **4c · Sem assunto**: mensagem só com palavras de conversa ("consegue fazer isso?")
  não dispara a busca.
- Cumprimento no começo da frase ("Olá, consegue me ajudar?") vira o começo da resposta, e
  o resto é tratado como mensagem.
- Assunto vago ("me ajuda com uma gíria de Angola?"): o Aprendiz pergunta qual.
- Manifesto: campo opcional **`complementa`** (ids de addons que este completa sem depender).
- "O que você sabe fazer?" e "o que você não faz?" mencionam o diálogo quando ele está ativo.
- `criar_addon.py`: blocos de código (três crases) nas respostas do `perguntas.txt` e do
  `verbetes.txt` são copiados como estão: indentação, linhas em branco e linhas com `#`
  (`#include`, comentários do Python) são mantidas. Bloco aberto e não fechado é recusado.
  Veja "Código nas respostas" em `docs/addons.md`.

### Mudado
- **Grupos de addons**: addons sem recomendação própria (compreensão, diálogo, vetores,
  personalização) herdam o grupo dos addons de que dependem ou que complementam, e, se
  preciso, dos que dependem deles. Antes, todos ficavam em "Sem recomendação".
- `compreensao.json` sem diálogo continua sendo gerado sem a chave `dialogo`, para seguir
  aceito pelas versões 0.7 e 0.8.
- Normalização: `c++` → `cpp`, `g++` → `gpp`, `c#` → `csharp` (antes, "C", "C++" e "C#"
  viravam a mesma palavra "c"). `VERSAO_NORMALIZACAO` 3: a base é reindexada ao abrir.

## [0.8.0] - 2026-11-18

### Adicionado
- **Addons de norma** (classificação `norma`, arquivos `norma.json` e `vocabulario.tsv`): o
  português de um país — vocabulário, ortografia em vigor (Acordo de 1990, anterior ou as
  duas), grafias de outras normas, erros comuns, equivalências entre variantes, verbos e
  regras de gramática. Validados por `aprendiz/normas.py`. Veja `docs/revisao.md`.
- **Revisão de texto** (`aprendiz/core/revisao.py`): erros comuns, grafias de outra norma,
  palavras fora do vocabulário (com sugestões por acento e por uma edição), regras de
  gramática e palavras de outra variante, com o texto revisado. O vocabulário é consultado
  por **busca binária** num bloco de bytes ordenado (milhões de formas sem montar listas na
  memória); "dá-me", "fazê-lo" e "dir-te-ei" são conferidos pelo verbo.
- Regras de gramática só com dados: elementos `palavras`, `classe` (lista fechada) e `nao`
  (um ou vários), opções `opcional` e `na_pergunta`, sugestão com transformações de lista
  fechada (`troca`, `infinitivo`, `gerundio`, `proclise`, `capital`, `minuscula`). Um padrão
  não atravessa vírgula nem fim de frase.
- Na conversa: `revise: …` (também "corrija", "verifique", "confira", com "em Portugal",
  "no Brasil"…), `o certo é X ou Y?`, `como se escreve X?` e `está certo escrever X?`.
- Tela **Revisar texto** (menu lateral), com o texto marcado por nível e o botão **Copiar
  texto revisado**.
- Configuração **Norma da revisão de texto** (`revisao.norma`); sem ela, vale a norma que
  mais combina com o texto (no empate, Brasil e depois Portugal).
- Rotas `GET /api/normas` e `POST /api/revisar`; `GET /api/algoritmos` traz as normas ativas.
- **Variedades nos dicionários**: `regiao.variedades` no manifesto e `variedade` nos verbetes
  (linha `L:` no `verbetes.txt`): "como se diz mandioca no Nordeste?", "batata na Madeira".
- `criar_addon.py` empacota `norma.json` e `vocabulario.tsv` e mostra o resumo da norma.
- "O que você sabe fazer?" menciona a revisão quando há normas ativas.

### Mudado
- Banco: `versao_esquema` 8 (coluna `variedade` em `conhecimentos`; normas em
  `addon_recursos`). Addons de norma não fazem a base ser reindexada.

## [0.7.0] - 2026-11-18

### Adicionado
- **Addons de compreensão** (classificação `compreensao`, arquivos `compreensao.json` e
  `lemas.tsv`) e de **vetores** (classificação `vetores`, arquivo `vetores.bin`). O motor fica
  no app (`aprendiz/core/compreensao.py`, `aprendiz/linguagem/lexico.py`); os addons trazem só
  dados, validados por `aprendiz/recursos.py`. Veja `docs/compreensao.md`.
- Na normalização: **expressões** de várias palavras ("dar um jeito" → resolver), **lemas**
  ("fui" → ser, "fiz" → fazer) e **léxico** (a correção de digitação não troca palavras que
  existem, como "carro" por "caro").
- **Tipo de pergunta e assunto** (o que é, como fazer, onde fica, quanto…), no painel e no
  "ainda não sei" ("Entendi que você quer saber o que é **fotossíntese**…").
- **Autoconhecimento**: perguntas sobre o próprio Aprendiz (versão, addons, o que sabe, o que
  não faz, privacidade, hora, data, como ensinar…), com respostas calculadas na hora.
- **Fora de alcance**: explica por que não atende pedidos impossíveis offline (internet,
  clima, notícias, cotações, lembretes…), só quando a busca não encontrou nada.
- **Necessidades deduzidas** ("estou com fome" → receitas).
- **Recomendação de addon** quando não sabe responder: compara o assunto com o catálogo da
  loja que vem no addon e mostra **Ver na loja oficial** (abre a loja filtrada no addon) ou,
  se ele já estiver instalado e desativado, **Ativar e perguntar de novo**.
- **Busca por sentido** com vetores: troca palavras que não estão na base pelas de sentido
  mais próximo e avisa na resposta.
- `POST /api/loja-oficial` aceita `{"addon": id}` para abrir a loja já filtrada.
- `criar_addon.py` empacota `compreensao.json`, `lemas.tsv` e `vetores.bin`.

### Mudado
- Banco: `versao_esquema` 7 (tabelas `addon_recursos` e `addon_lexico`).
- A base é reindexada quando muda a **assinatura do índice** (regras de normalização + addons
  de compreensão ativos), guardada em `meta.assinatura_indice`.
- Uma frase que começa como pergunta e tem assunto ("como selecionar tudo no windows") não é
  mais respondida como cumprimento quando há addon de compreensão.

## [0.6.0] - 2026-11-18

### Adicionado
- **Dicionário nos dois sentidos** (`aprendiz/core/dicionario.py`): além de "o que significa
  kota?", o app entende "como se diz dinheiro em Angola?", "como se fala aldeia em kriol",
  "qual a gíria pra dinheiro em Moçambique?", "como os angolanos chamam o dinheiro?", "traduza
  aldeia para kriol", "kota em Angola" e "como se diz kota em português?". Sem região, lista o
  termo de cada dicionário instalado.
- Verbetes com **traduções** (`traducoes`, linha `T:`) e **outras grafias** (linhas `V:` a mais).
- Manifesto com **região** do dicionário (`regiao`: nome, artigo e termos).
- **Variações de pergunta** em qualquer addon (`variacoes`, várias linhas `P:` no mesmo bloco):
  jeitos diferentes de perguntar que levam à mesma resposta, nos quatro algoritmos de busca.
- O teste de recomendação de algoritmos usa as variações.
- Botão **Abrir loja oficial** (em Addons, em Configurações e na confirmação de um addon
  oficial): abre no navegador padrão do sistema o endereço fixo da loja
  (`config.URL_LOJA_OFICIAL`), pela rota `POST /api/loja-oficial`, que não aceita outro
  endereço.

### Mudado
- Banco: `versao_esquema` 6 (colunas `variacoes` e `traducoes` em `conhecimentos`).
- Textos do app e da documentação: addons oficiais são distribuídos só pela loja oficial da
  Jano Projects; addons de terceiros são compartilhados diretamente, como arquivo. A tela de
  instalação de um addon "oficial" lembra de conferir o SHA-256 com o da loja.

## [0.5.0] - 2026-11-17

### Adicionado
- **Algoritmo recomendado** no manifesto dos addons (`recomendado`: busca, resposta e acerto).
  `criar_addon.py` e a exportação calculam a recomendação testando os quatro algoritmos de
  busca com o próprio conteúdo (`aprendiz/core/recomendacao.py`).
- Na instalação: a recomendação aparece na confirmação, com as opções **Usar como padrão** e
  **Ativar também os addons do mesmo grupo**.
- **Grupos de addons** na tela de Addons, pela recomendação: ativar ou desativar o grupo
  inteiro e **Usar este grupo** (ativa, aplica o padrão e oferece desativar os de outros
  padrões).
- Na exportação: resultado do teste, escolha da busca e da resposta recomendadas e o botão
  **Testar de novo**.
- Rotas `GET /api/addons/grupos`, `POST /api/addons/grupo`, `PUT /api/padrao` e
  `POST /api/exportar/recomendar`.

### Mudado
- A etapa de busca do pipeline virou o método `Assistente.buscar()`, reaproveitado pelo teste
  de recomendação.
- README e documentação descrevem só o que o projeto faz hoje (sem roteiro de planos).

## [0.4.1] - 2026-11-17

### Adicionado
- **Verbetes** (tipo de conhecimento para dicionários): respondem só à palavra sozinha ou a
  "o que significa…"; numa frase com outras palavras, são ignorados. Se vários dicionários
  tiverem a mesma palavra, a resposta mostra todos.
- `linguagem.json` dos addons aceita `stopwords` e `intencoes` (frases de treino do
  classificador), válidos só com o addon ativo.
- `criar_addon.py`: blocos `V:` (verbete) e o arquivo `verbetes.txt`.

### Mudado
- Banco: `versao_esquema` 5 (tabelas `conhecimentos` e `addon_linguagem` aceitam os tipos
  novos; bancos antigos são convertidos ao abrir, sem perder dados).

## [0.4.0] - 2026-11-17

### Adicionado
- **Formato de addon 2**: o manifesto registra `origem` (`oficial` da Jano Projects ou
  `terceiros`), `classificacao` (memória, linguagem, parâmetros, personalização; algoritmo e
  aplicação ficam reservados e são recusados), `app` (versão que gerou e versão mínima) e
  `dependencias` (addons que ele complementa). Addons do formato 1 continuam sendo lidos.
- **Exportar meu conhecimento** (Addons): gera um `.aprendiz` com os itens escolhidos.
  Itens com cara de dado pessoal vêm desmarcados; addons instalados entram só como
  dependências (id, versão e nome), sem copiar o conteúdo.
- **Confirmação antes de instalar**: origem, classificação, totais, versão do app,
  dependências (instalada, desativada, desatualizada ou ausente), parâmetros e amostra.
- **Configurações de parâmetros e personalização**: algoritmos padrão, limiares de cada
  busca, margem de prioridade do dono, nome, cor e mensagem de boas-vindas. Valem na ordem
  dono > addon ativo > padrão, e a interface mostra de onde vem cada valor.
- Addons podem trazer `parametros.json` e `personalizacao.json` (lista fechada de chaves).
- Rotas `POST /api/addons/inspecionar`, `GET/POST /api/exportar` e `/api/configuracoes`.
- Opção "Configurações" no reset da memória.
- Addon de exemplo `modo-exigente` (só parâmetros).

### Mudado
- A escolha de algoritmo nos seletores agora fica no servidor (Configurações), e não mais no
  navegador.
- `/api/algoritmos` mostra o limiar em vigor (e o padrão em `limiar_padrao`).
- O addon de exemplo `conversoes-medidas` passou para a versão 1.1.0, marcado como oficial.
- Banco: `versao_esquema` 4 (coluna `addons.manifesto` e tabela `configuracoes`).

### Corrigido
- Instalador do Windows: depois de instalar o Python, localiza o `python.exe` pelo Registro
  do Windows (PEP 514) e pelo lançador `py`, em vez de supor a pasta. Antes, falhava quando
  já havia outro Python da mesma série instalado em outra pasta. Em caso de erro, mostra o
  final do log do instalador oficial.
- Links do README, CONTRIBUTING e CHANGELOG apontando para `Jano-Projects/aprendiz-dev`, e
  `git clone` do CONTRIBUTING criando a pasta `aprendiz`.
- Nome do job de executáveis no GitHub Actions quando ele é pulado.

## [0.3.0] - 2026-11-17

Primeira versão pública.

### Adicionado
- Explicação de cada algoritmo dentro do app (botão **?** ao lado dos seletores).
- `docs/algoritmos.md` reescrito com um exemplo completo, com números calculados pelo código.
- `docs/estrutura.md`: mapa indentado de pastas e arquivos, gerado a partir dos docstrings
  (`ferramentas/gerar_estrutura.py`). Um teste garante que nenhum arquivo fique sem descrição.
- Sublistas no renderizador de Markdown da interface.
- Arquivos de comunidade: `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, modelos
  de issue e de pull request, `.editorconfig`.

### Melhorado
- Sinônimo padrão "hora/horas → horário": "que horas abre?" agora encontra "horário de…".
  O BM25 passou de 89% para 100% de acerto no benchmark, e o Fuzzy de 72% para 83%.
- "wi-fi" e "e-mail" viram "wifi" e "email" na normalização (prefixos de até 2 letras).
- Bancos de versões anteriores recebem os sinônimos novos e são reindexados ao abrir.

## 0.2.0 - 2026-11-17 (desenvolvimento, sem tag)

### Adicionado
- **Addons**: pacotes de conhecimento `.aprendiz` com importação, ativar/desativar,
  atualização por versão, remoção e indicação da origem em cada resposta.
- Prioridade do dono: o que ele ensina vence o conteúdo de addons.
- `ferramentas/criar_addon.py` para criar e conferir addons, e um addon de exemplo
  ("Conversões de medidas").
- Migração automática de bancos da versão 0.1.

## 0.1.0 - 2026-11-17 (desenvolvimento, sem tag)

### Adicionado
- Assistente local e offline: normalização, radicais (RSLP simplificado), intenções
  (Naive Bayes), entidades (regex).
- Seletor de algoritmos: BM25, TF-IDF, Fuzzy e Híbrido (RRF); respostas Direta e Extrativa
  (TextRank).
- Interface de chat com painel "Por que respondi isso?", temas claro e escuro, ícones,
  configurações e reset da memória com cópia de segurança.
- Instaladores para Linux e Windows que instalam o Python se faltar, verificador de
  instalação, executável via PyInstaller e CI em Windows, Ubuntu, Fedora e Debian.

[Não lançado]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.21.1...HEAD
[2.21.1]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.21.0...v2.21.1
[2.21.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.20.0...v2.21.0
[2.20.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.19.0...v2.20.0
[2.19.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.18.0...v2.19.0
[2.18.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.17.1...v2.18.0
[2.17.1]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.17.0...v2.17.1
[2.17.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.16.0...v2.17.0
[2.16.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.15.0...v2.16.0
[2.15.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.14.0...v2.15.0
[2.14.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.13.0...v2.14.0
[2.13.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.12.0...v2.13.0
[2.12.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.11.0...v2.12.0
[2.11.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.10.4...v2.11.0
[2.10.4]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.10.3...v2.10.4
[2.10.3]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.10.2...v2.10.3
[2.10.2]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.10.1...v2.10.2
[2.10.1]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.10.0...v2.10.1
[2.10.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.9.0...v2.10.0
[2.9.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.8.1...v2.9.0
[2.8.1]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.8.0...v2.8.1
[2.8.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.7.0...v2.8.0
[2.5.1]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.5.0...v2.5.1
[2.5.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.4.0...v2.5.0
[2.4.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.3.1...v2.4.0
[2.3.1]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.3.0...v2.3.1
[2.3.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.2.0...v2.3.0
[2.2.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.1.1...v2.2.0
[2.1.1]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.1.0...v2.1.1
[2.1.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.0.1...v2.1.0
[2.0.1]: https://github.com/Jano-Projects/aprendiz-dev/compare/v2.0.0...v2.0.1
[2.0.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v1.0.0...v2.0.0
[1.0.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v0.9.0...v1.0.0
[0.9.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v0.4.1...v0.5.0
[0.4.1]: https://github.com/Jano-Projects/aprendiz-dev/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/Jano-Projects/aprendiz-dev/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/Jano-Projects/aprendiz-dev/releases/tag/v0.3.0
