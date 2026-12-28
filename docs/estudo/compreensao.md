# Compreensão

A partir da versão 0.7, o Aprendiz aceita addons de **compreensão**: em vez de trazer
respostas, eles ensinam o app a **interpretar** o que a pessoa escreve. O motor está no app
(`aprendiz/capacidades/compreensao.py` e `aprendiz/linguagem/lexico.py`); os addons trazem só dados.

A loja oficial distribui três:

| Addon | Classificação | Tamanho | O que traz |
|---|---|---|---|
| **Compreensão do português** (`compreensao-portugues`) | `compreensao`, `linguagem` | ~0,8 MB | tipos de pergunta, expressões, autoconhecimento, limites, necessidades, catálogo da loja e um léxico com mais de 300 mil palavras (139 mil com lema) |
| **Vetores de palavras do português** (`vetores-portugues`) | `vetores` | ~1,7 MB | vetores de sentido para cerca de 114 mil palavras (depende do anterior) |
| **Diálogo do português** (`dialogo-portugues`) | `compreensao` | ~5 KB | atos de fala, palavras de conversa, cumprimentos e continuações (Aprendiz 0.9+; veja [Diálogo](#diálogo)) |

Sem nenhum deles, o Aprendiz funciona exatamente como antes.

## O que muda na conversa

| Pergunta | Sem compreensão | Com compreensão |
|---|---|---|
| "qual a sua versão?" | procura na base | responde a versão, calculada na hora |
| "o que você não sabe fazer?" | procura na base | lista as limitações do app |
| "qual a previsão do tempo?" | "ainda não fui ensinado" | explica que não acessa a internet |
| "onde ele fez a prova?" (base: "onde eu fiz a prova") | radicais diferentes (`fez` ≠ `fiz`) | lema `fazer` nos dois: encontra |
| "qual a palavra-passe do wifi?" | não acha "senha" | expressão "palavra passe" → senha |
| "o que significa kota?" (dicionário desativado) | "ainda não fui ensinado" | "você tem o addon Gírias de Angola, mas ele está desativado" + botão **Ativar e perguntar de novo** |
| "como converter polegadas?" (sem o addon) | "ainda não fui ensinado" | indica **Conversões de medidas** + botão **Ver na loja oficial** |
| "moto" (base fala de "bicicleta"), com vetores | "ainda não fui ensinado" | busca por sentido: moto → bicicleta |

## Onde entra no pipeline

```
mensagem
  ├─ 1. Normalização ....... + expressões ("dar um jeito" → resolver)
  │                          + lemas ("fui" → ser), só fora das stopwords
  │                          + léxico: palavra que existe não é "corrigida"
  ├─ 2. Ensino, revisão, dicionário (como antes)
  ├─ 2c. Diálogo ........... cumprimento + pedido, desabafo, opinião, "não entendi",
  │                          "e em Portugal?" (addon de diálogo, 0.9+)
  ├─ 3. Intenções (como antes)
  ├─ 4. Intenção social .... não responde "oi" para "como selecionar tudo no windows"
  ├─ 4b. Compreensão ....... tipo da pergunta + assunto; perguntas sobre o Aprendiz
  ├─ 4c. Sem assunto? ...... só palavras de conversa: convida a perguntar, sem buscar
  ├─ 5. Busca (como antes)
  ├─ 6. Nada encontrado? ... a. fora de alcance?  → explica a limitação
  │                          b. busca por sentido (vetores)
  │                          c. recomendação de addon (catálogo da loja)
  └─ 7. Resposta
```

Cada etapa aparece no **Monitor**: lemas e expressões na Normalização,
e as etapas Compreensão, Busca por sentido, Fora de alcance e Recomendação de addon.

## As peças

### Lemas e léxico

O radicalizador (`stemmer.py`) junta "falar", "falei" e "falando", mas não junta formas
irregulares: "fui" e "foi", "fiz" e "fez", "tenho" e "tive". O **lema** é a forma de
dicionário da palavra, e resolve isso. Ele é aplicado depois dos sinônimos e só nas palavras
que não são stopwords, tanto na pergunta quanto no que é indexado. Por isso, ativar ou
desativar o addon **reindexa a base** (a "assinatura do índice" em `meta.assinatura_indice`
inclui os addons de compreensão ativos).

Quando uma forma tem mais de um lema ("casas" → casa ou casar?), o arquivo do addon já traz a
escolha: vence o lema mais frequente. Formas que são elas mesmas um lema ("canto") ficam como
estão, menos as de verbos irregulares muito comuns ("tinha" → ter), com uma lista de exceções
("faca", "sede", "dado", "ia").

O léxico também protege a **correção de digitação**: ela só corrige para palavras da base, e
antes trocava "carro" por "caro" se só "caro" estivesse na base. Agora uma palavra que existe
no português fica como está.

As palavras ficam numa tabela do SQLite (`addon_lexico`), não na memória: o app consulta só as
palavras de cada mensagem, com um cache das 50 mil mais recentes.

### Expressões

Sequências de palavras trocadas por uma forma simples, da mais longa para a mais curta:
"dar um jeito" → resolver, "deu pau" → travou, "pequeno almoço" e "café da manhã" →
desjejum, "carta de condução" → habilitação. A comparação é por palavras (tuplas), sem
expressões regulares vindas do addon.

### Tipo de pergunta e assunto

Frases-gatilho no começo da mensagem ("o que é", "como faço para", "onde fica", "quanto
custa"…), depois de no máximo três palavras de cortesia ("você sabe…", "por favor…"). O
gatilho mais longo vence. O **assunto** é o resto da frase, tirado da mensagem original (com
acentos), e deixa o "não sei" mais preciso: "Entendi que você quer saber o que é
**fotossíntese**, mas ainda não fui ensinado sobre isso."

### Juntar e reinterpretar (1.0)

Três comportamentos do motor (`aprendiz/core/assistente.py`, etapa 5b) para entregar o que a
pessoa quer quando existe na base, mesmo que ela não pergunte do jeito "certo":

| Situação | Exemplo | O que acontece |
|---|---|---|
| **Panorama** (tipo de pergunta `panorama`) | "o que você sabe sobre o carro?", "tem algo sobre o carro?", "me lembra o que tenho que fazer com o carro" | Junta, numa lista, todos os conhecimentos que têm **todas** as palavras do assunto (até 6; os do dono primeiro). Tenta o assunto inteiro ("acordo ortográfico") e, se nada servir, o assunto enxuto. |
| **Pedido composto** | "qual a senha do wifi e o horário da farmácia?" | Divide em "?", ";" ou num " e " seguido de artigo ou palavra de pergunta, busca cada parte sozinha e responde todas. Se uma parte que é claramente pergunta ("qual…", "quando…") não tem resposta, entrega o resto e avisa o que faltou. |
| **Só o assunto** | "quero fazer um bolo" | Se a mensagem inteira não achou nada, busca de novo só o assunto, sem as palavras mais comuns da língua ("fazer"), com o addon de vetores ("bolo"). |

Tudo passa pela mesma busca e pelo mesmo consenso do Híbrido: juntar nunca aceita algo que a
busca normal recusaria. O Monitor mostra as etapas **Panorama**,
**Pedido composto** e **Busca · só o assunto**. O tipo `panorama` exige o Aprendiz 1.0
(addon Compreensão do português 1.4.0+).

### Autoconhecimento

Perguntas sobre o próprio Aprendiz, comparadas com as do addon em duas tentativas:

1. **Frase parecida** (semelhança mínima de 90%), depois de tirar marcadores de conversa do
   começo ("mas", "e", "então", "aí", "tipo", "olha"...): "mas e aí, qual é o seu nome?" vira
   "qual é o seu nome".
2. **Mesmas palavras-chave**, falando com o Aprendiz: se a mensagem tem uma referência a ele
   (você, seu, teu, te, "aprendiz"...) e, sem as stopwords, exatamente as mesmas palavras de uma
   das perguntas do item. "Você tem nome?" casa com "qual o seu nome" (as duas se reduzem a
   `nome`); "nome de cachorro" não (não fala com ele) e "você tem nome de cachorro?" também não
   (sobra "cachorro").

Antes das duas tentativas (2.21.1): pronome de **3ª pessoa** (ele, ela, dele, dela...) sem nenhuma
referência ao Aprendiz descarta o autoconhecimento. "Como ela funciona por dentro?", dentro da
Calculadora RTC, fala da calculadora, por mais parecida que seja com "como você funciona por dentro?".

Uma pergunta reconhecida aqui não é tratada como cumprimento ("como você se chama?").
Há dois tipos de item:

- **`funcao`**: a resposta é calculada pelo app na hora. A lista é fechada
  (`recursos.FUNCOES`): `versao`, `addons`, `conhecimentos`, `algoritmos`, `capacidades`,
  `limitacoes`, `privacidade`, `hora`, `data`, `recomendacoes`, `ensinar`.
- **`resposta`**: um texto fixo do addon ("você é uma IA?", "você acessa a internet?").

Se o dono ensinou exatamente aquela pergunta, vale a resposta dele.

### Fora de alcance

Pedidos que um assistente offline não atende: pesquisar na internet, clima, notícias,
cotações, ações no computador, lembretes, outras línguas, contas, escrever textos. Só entram
quando a busca **não** encontrou nada: se o dono ensinou "previsão do tempo", vale o que ele
ensinou.

### Necessidades

O que a pessoa precisa quando fala de um jeito indireto: "estou com fome" → receita, cozinha;
"meu computador travou" → atalhos, gerenciador de tarefas. As palavras deduzidas aparecem no
painel e ajudam a recomendar um addon.

### Jeitos de ensinar (2.6)

O app já reconhece alguns verbos de ensino ("aprenda que…", "anote:…", "lembre que…"). A
seção `ensino` do `compreensao.json` acrescenta outros jeitos de **começar** um ensino, como
as pessoas falam: "a partir de agora a senha do wifi é casa456", "fica sabendo que o portão
abre às 7h", "anota aí: revisão do carro em março". O começo é trocado pela forma padrão
("anote que…") e o resto segue as mesmas regras: com "é", "fica", "custa"… vira um fato com
pergunta; sem isso, uma nota.

Três cuidados evitam guardar o que não é ensino:

- mensagem que termina em `?` nunca é ensino ("anota aí o que eu disse?");
- o jeito de ensinar precisa terminar numa palavra inteira: "anota" não vale para "anotações";
- depois dele precisam vir pelo menos duas palavras.

A comparação é feita letra por letra, em minúsculas e sem acento, sem mudar a posição de
nenhuma letra. Assim o que é guardado mantém a escrita original da mensagem.

**O mais recente vale.** Quando o ensino começa dizendo que algo mudou ("a partir de agora",
"de agora em diante", "daqui pra frente") e já existe um fato do dono com a mesma pergunta,
o novo **substitui** o antigo, e a resposta mostra o que era antes (desde a 2.20, esses
começos valem também sem o addon; veja a seção seguinte). "A senha do wifi" e "senha
do wifi" contam como a mesma pergunta: a comparação usa só as palavras de conteúdo, sem artigo,
acento ou plural. Sem esse começo, os dois fatos convivem, porque "o carro é azul" e "o carro é
um Passat" são verdades juntas. Conhecimento de addon nunca é substituído pelo chat.

### Esquecer e corrigir pelo chat (2.20)

Desfazer é tão simples quanto ensinar, e funciona **sem nenhum addon** (as regras ficam em
`aprendiz/capacidades/memoria_chat.py`):

| Você escreve | O que acontece |
|---|---|
| `esquece a senha do wifi` · `apaga o que eu te ensinei sobre a farmácia` | Mostra o que achou e pergunta *Confirma?* |
| `esquece isso` (logo depois de ensinar) | O mesmo, com o que acabou de aprender |
| `sim` · `todos` · `1 e 3` · `não` | Apaga o que foi escolhido, ou nada |
| `na verdade a senha do wifi é casa456` · `corrigindo: …` | Troca o fato antigo pelo novo |
| `a senha do wifi mudou, agora é casa456` · `o horário mudou para 9h` | O mesmo |

Como os candidatos são achados: todas as palavras de conteúdo do assunto precisam aparecer na
pergunta ou no texto do conhecimento, comparadas por radical (então "senhas do wi-fi" acha
"senha do wifi"). O que tem exatamente a mesma pergunta vem primeiro na lista.

Cuidados:

- **Nada some sem confirmação.** O pedido fica no meta da resposta (`meta.memoria.pendente`),
  como as confirmações da Ponte; se a mensagem seguinte não for uma resposta a ele (outra
  pergunta), o pedido é abandonado.
- **Só o que o dono ensinou.** Conhecimento de addon nunca é apagado pelo chat: a resposta diz
  de qual addon ele veio e que basta desativá-lo. Verbetes de dicionário nem entram na busca.
- **"Apaga" também é dúvida.** "esquece…", "desaprende…" e "apaga o que eu te ensinei sobre…" são
  sempre pedidos de esquecer. Já "apaga/exclui/remove/deleta X" só são quando há algo que o dono
  ensinou sobre X; senão a frase segue como pergunta ("exclua o pedido número 5" é dúvida de SQL).
  Infinitivos ("excluir o pedido", "como apagar registros") nunca são pedidos.
- **Pedido vago demais** (mais de 8 achados) ou `esquece tudo` não apagam nada: apagar a base
  inteira é o *Resetar memória*, que faz uma cópia de segurança antes.
- **"Na verdade…" só corrige**: precisa existir o fato antigo com a mesma pergunta. Sem ele,
  "na verdade eu queria saber qual é o horário" seria guardado como fato. Já "a partir de
  agora…" e "X mudou para Y" aprendem como novo quando não há o antigo, e avisam.
- Dentro de uma ferramenta, a Ponte vem antes: "apaga o campo valor" no JasperLivre é dela.

### Especificador que falta: a resposta "incerto" (2.7)

"Qual a senha do **banco**?" numa base que só tem "a senha do wifi": a busca acha "senha" e,
antes da 2.7, respondia a senha do wifi como se fosse a mesma coisa. Agora, antes de montar a
resposta, o Aprendiz procura na pergunta um **núcleo + de/do/da + especificador** ("senha do
banco", "conta de água", "placa da moto"). Se o núcleo está no conhecimento escolhido e o
especificador não, a resposta sai como **incerto**:

> Não tenho nada sobre **banco**. O mais perto que tenho é sobre **senha do wifi**: …

- **Fato do dono:** a regra vale sempre.
- **Conhecimento de addon:** só se o núcleo está no **título** dele. Num texto didático, o exemplo
  da pergunta ("juntar a tabela de **produtos**") não precisa aparecer; já "código do **alarme**"
  contra "o que é código limpo" merece o aviso.
- Palavras que não especificam nada ("de **cada** projeto", "uma do lado da **outra**") e
  expressões de tempo ("sábado **de manhã**": dizem quando, não qual) são ignoradas, e a comparação usa radicais com sinônimos e correções.

Uma resposta "incerto" tem 👍/👎 e **Corrigir**: é o melhor lugar para ensinar o que faltava, e a
avaliação entra no ajuste pessoal da busca. A etapa "Incerteza" do painel "Por que respondi
isso?" mostra o trecho e a palavra que faltou.

### Sem certeza: quando errar é mais provável (2.29)

A busca Calibrada dá a **chance** de a resposta estar certa. Até a 2.28, bastava passar de 25%
para o Aprendiz afirmar: "como trocar o pneu do carro?" virava, sem ressalva, quantos psi tem um
bar. Agora há três faixas:

| Chance de acerto | O que ele faz |
|---|---|
| menos de 25% | diz que não sabe |
| de 25% a 50% | pergunta *Você quis dizer…?*, com até 3 opções (tipo `incerto`) |
| 50% ou mais | responde |

Não há aviso quando o conhecimento declara tratar de todas as palavras da pergunta ("por que usar
join?"), quando um assunto declarado aparece inteiro nela e é pelo menos metade dela, nem no que o dono ensinou. E o que ele
não tem como atender ("qual a previsão do tempo?") vem antes de um fragmento que só divide uma
palavra com a pergunta.

**Dúvida que passava por certeza (2.30).** Também pergunta, em vez de afirmar, quando:

- o assunto declarado é só um detalhe: "casas decimais" em "por que a divisão em c perde as casas decimais";
- a resposta só apareceu depois de reduzir a pergunta a parte das palavras;
- um padrão de frase levou a um conhecimento e a frase original levava a outro, os dois bons: "tirar uma coluna da
  minha tabela" vira "apagar" (DELETE), e a original achava como alterar a tabela.

**Outro programa ou linguagem.** "Tabela dinâmica no **excel**" e "regex em **javascript**" têm
chance alta, porque quase tudo bate com o SQL e o Python. O que entrega o engano é a palavra que vem
logo depois de *no, na, em, com, pelo*: se nem o conhecimento nem os títulos do addon falam dela, a
resposta também sai como incerta: *O que eu sei não fala de **excel**. O mais perto que tenho é…*
Olhar qualquer palavra que falta daria aviso demais ("como **tiro** os repetidos").

**Quanto melhorou?** `homologar.py --novas` usa 380 perguntas escritas antes de ver as respostas,
quase metade sem resposta na loja. Cada prova só foi usada no fim, depois dos ajustes:

| | 2.28 | 2.29 |
|---|---|---|
| Prova 1 (64): erradas dadas com certeza | 21 | 9, só com as três faixas |
| Prova 2 (72): erradas dadas com certeza | 26 | 10, com tudo |
| Prova 2: certas afirmadas | 27 | 23, e mais 4 com aviso |
| Prova 3 (90): erradas dadas com certeza | 33 | 8, com os addons novos |
| Prova 3: certas afirmadas, de 60 | 34, e mais 2 com aviso | 27, e mais 10 com aviso |

E a 2.30, com a prova 4 (90 perguntas, 60 com resposta na loja):

| | 2.29 | 2.30 |
|---|---|---|
| Erradas dadas com certeza | 10 | 8 |
| Certas: afirmadas, com aviso ou como opção | 39 | 39 |

**O teto deste método.** Antes da prova 3, os addons ganharam 240 jeitos do dia a dia de perguntar. Nas
perguntas de onde muitos saíram, o acerto foi de 70 para 96 em 100; na prova 3, que não os conhecia, só de
36 para 37 em 60. Escrever mais frases ajuda quem pergunta daquele jeito, e quase não generaliza: a busca
compara palavras, e "como sorteio um número" não tem nenhuma palavra de "gerar números aleatórios".

**E um modelo de sentido?** Testado e deixado de fora. Somado à busca atual, um modelo multilíngue de 120 MB
(e5-small, uns 550 MB de memória) pôs a resposta certa em 1º lugar em 44 das 60, contra 38; um de 280 MB, em 45.
Mas as respostas que dava para afirmar com segurança continuaram 27. Olhar as 3 primeiras da busca atual já
acha 47, sem baixar nada: daí as opções.

### "Você quis dizer…?" (2.29)

Na dúvida, o Aprendiz não aposta: mostra até 3 assuntos para escolher, com um botão para cada um. Quem só tem o
teclado responde "2", "a segunda" ou "nenhuma dessas". Só um assunto tem a ver? Então ele mostra o texto, com aviso.

A opção escolhida:

- é respondida na hora, e **a mesma pergunta passa a ser respondida direto** (tabela `escolhas`). Vale também
  depois de atualizar o addon, porque o título fica guardado junto;
- vira um exemplo certo para o [ajuste pessoal](algoritmos.md) da busca (tabela `avaliacoes`);
- é esquecida com um 👎 na resposta. O que o dono **ensinou** para a mesma pergunta vem sempre antes.

Na API, as opções vêm em `meta.opcoes` (`[{"id", "titulo"}]`), e o clique é um `POST /api/chat` com o título na
`mensagem` e `"escolha": {"mensagem_id", "conhecimento_id"}`. Nas 60 perguntas da prova 3 que têm resposta, a certa
passou a aparecer em 42 (afirmada, com aviso ou como opção); antes das opções, em 37. O código está em
`core/assistente_escolha.py`.

**Achado pelo sentido** também é dúvida: quando a pergunta só encontra algo trocando palavras por
outras de sentido próximo, a resposta de addon sai como incerta.

**O que não funcionou:** treinar a Calibrada de novo, com perguntas de fora do assunto e um sinal
de quanto da pergunta o conhecimento declara. Na mesma troca entre acertar e inventar, os pesos
antigos com 50% foram iguais ou melhores. O que ainda escapa são
perguntas em que a palavra que falta é outra ("**cancelar** nota fiscal", "**salário** de programador").


### Quando a pessoa conta algo (2.30)

"A conta de luz vence dia 10" não é pergunta. Até a 2.29, uma frase assim recebia "não sei" ou, pior, um trecho de
documentação. Agora o Aprendiz pergunta *Quer que eu guarde isso?*, e só grava depois do "sim" ou do botão, pelo mesmo
caminho do "aprenda que…". Se já houver um fato igual, mostra o antigo e oferece a troca; se ele estiver no cofre, o
valor novo não fica escrito na conversa.

- `capacidades/relato.py` lê a frase só com regras: "meu…", "a…", "moro em…" e um verbo do dia a dia (*é, vence, fica,
  se chama*). Pergunta não é relato, nem problema contado ("a consulta está **lenta**", "sai em **branco**").
- `core/assistente_relato.py` decide com a base: se um addon declara aquele assunto ("o vetor é passado por
  referência"), é dúvida. Se houver algo parecido, a oferta traz também o "Ou você queria saber…".
- Dentro de uma ferramenta, não há oferta: a frase é sobre ela.

Em 40 frases escritas antes de ver o resultado, reconheceu 17 de 20 relatos e ofereceu guardar 3 de 20 dúvidas
(`ferramentas/dados/relatos.json`).

### Outras formas de perguntar (2.31)

Quem conta escreve "a conta de luz vence dia 10"; quem pergunta escreve "que dia pago a luz?". Os addons trazem várias
perguntas para cada resposta; o que a pessoa ensinava entrava só com a frase dela, e metade das perguntas ficava logo
abaixo do limiar. Agora `capacidades/perguntas.py` escreve essas perguntas pelo verbo da frase:

| A frase tem | Ganha |
|---|---|
| vence | quando vence, vencimento de, que dia pago |
| mora, moro | onde mora, endereço, cidade |
| se chama | nome de, quem é |
| fica, está, guardei | onde está, onde guardei, cadê |
| abre, fecha, passa | que horas, que dia, horário de |

- Elas ficam na coluna `variacoes`, que os addons já usavam. No índice entram só as palavras que faltam.
- O **valor** não entra nas perguntas, e o que está no cofre não é lido.
- O que já estava guardado ganha as perguntas ao abrir a 2.31, uma vez, sem mudar o texto.
- A primeira pergunta identifica o fato: contar "a conta de luz vence dia 15" oferece trocar o dia 10.

**Sem falar de outra coisa.** Com mais perguntas, "que dia passa **o lixo**" acharia o caminhão do gás. Se a coisa ou a
pessoa da pergunta (depois de *o, a, meu, minha*) não está no fato, a resposta sai como "Não tenho nada sobre **lixo**".
E "qual a senha do cartão?" nunca é respondida por um addon: só a pessoa pode ter ensinado.

Em 29 perguntas abertas depois das regras prontas, com os addons instalados: 15 respondidas na 2.30, 27 na 2.31. Nas 10
sobre o que não foi contado, as respostas inventadas foram de 4 para nenhuma (`ferramentas/dados/memoria_pessoal.json`).

### Conversar sobre o que foi ensinado (2.31)

`core/assistente_pessoal.py` só olha os fatos da pessoa. Se nenhum serve, a mensagem segue o caminho de sempre.

| Você diz | Ele faz |
|---|---|
| "e a de água?", "onde ela estuda?" | refaz a pergunta para a outra coisa ou pessoa e mostra o que entendeu |
| "a conta de luz vence dia 12?" | compara com o guardado: **sim**, **não é o que eu tenho guardado** ou **não sei dizer** |
| "na verdade é dia 22", "mudou para 109 reais" | oferece trocar o valor da última resposta |
| "minha moto não está mais na oficina" | oferece esquecer |
| "o que você sabe sobre mim?", "quais contas vencem?" | lista tudo; do cofre, só o nome |

O "não" só sai quando um valor exclui o outro (dia 10 e dia 12). "Minha filha tem alergia a leite?" com só amendoim
guardado dá "não sei dizer": ela pode ter as duas. Nada é trocado nem apagado sem o seu "sim".

Em 19 conversas abertas depois das regras prontas, as inteiramente certas foram de 3 (2.30) para 17
(`ferramentas/dados/conversas_pessoais.json`).

### Datas do que foi ensinado (2.31)

`capacidades/agenda.py` lê as datas dos fatos e faz as contas; `core/assistente_agenda.py` conversa.

| A frase | Quando acontece |
|---|---|
| "a conta de luz vence dia 10" | todo mês |
| "o caminhão do gás passa na quarta" | toda semana |
| "minha mãe faz aniversário em 12 de maio" | todo ano |
| "a reunião é dia 14" | só no próximo dia 14 depois de ensinado |

- Perguntas: "o que vence esta semana?", "tenho algo amanhã?", "e semana que vem?", "quanto falta para a reunião?",
  "quantos anos minha filha tem?".
- "A entrevista é **amanhã**" viraria mentira no dia seguinte: a oferta de guardar já mostra a data no lugar.
- Com só o mês ("o IPVA vence em janeiro"), o fato aparece nas perguntas sobre o mês, sem inventar um dia.
- Horário de loja e o que já foi feito ("paguei dia 5") não são compromissos.
- Ele responde quando perguntam. **Não avisa sozinho.**

Em 17 perguntas abertas depois das regras prontas, as certas foram de 2 (2.30) para 16
(`ferramentas/dados/agenda_pessoal.json`).

### Escrita rápida (2.31)

A busca já entendia "qd" e "oq", mas quem lê a frase inteira (contar, conferir, corrigir, datas) não.
`linguagem/escrita.py` escreve a frase por extenso antes dessas etapas: "minha moto ta na oficina" → "minha moto está na
oficina"; "na vdd e dia 12" → "na verdade é dia 12".

- Só troca palavras inteiras de uma lista. Nomes e valores ("a sala é a q1") ficam como foram escritos.
- A oferta de guardar mostra a frase já por extenso, antes do "sim". No que parece senha ou documento, nada é trocado.
- Vale só para o que a pessoa ensinou: as perguntas aos addons seguem como antes.

Em 23 conversas abertas depois das regras prontas, as certas foram de 5 (2.30) para 23
(`ferramentas/dados/escrita_rapida.json`).

### Recomendação de addon

O addon de compreensão leva uma cópia resumida do catálogo da loja oficial (id, nome,
descrição e as palavras de que cada addon trata). Quando nada foi encontrado, o app compara o
**assunto** da pergunta com essas palavras:

- palavras raras pesam mais que as muito comuns ("kota" vale mais que "mudar");
- as primeiras palavras de cada addon (nome, etiquetas, região) pesam mais;
- com vetores, palavras de sentido parecido também contam (com peso menor);
- as necessidades deduzidas somam pontos;
- addons **ativos** não são indicados (a busca já olhou para eles); entre dois quase
  empatados, ganha o que já está instalado.

O resultado vai em `meta.recomendacao` (`id`, `nome`, `descricao`, `acao`: `loja` ou
`ativar`). A interface mostra **Ver na loja oficial** (abre a loja já filtrada no addon, pelo
endereço fixo do app) ou **Ativar e perguntar de novo**. Nada é baixado sozinho.

### Vetores e busca por sentido

Cada palavra vira uma lista de 100 números (um vetor). Palavras de sentido parecido têm
vetores que apontam para direções parecidas, e a semelhança é o **cosseno** do ângulo entre
eles (1 = mesmo sentido). Quando a busca não acha nada, o app procura, para cada palavra da
pergunta que **não** está na base, as palavras da base com cosseno acima de 0,62, e busca de
novo com elas. A resposta avisa: "Não encontrei exatamente essas palavras; procurei pelo
sentido (moto → bicicleta)."

Cuidados para não inventar:

- as mil palavras mais comuns ("quero", "fazer") não são trocadas;
- a nova busca precisa passar do **mesmo limiar** de confiança;
- palavras que só "emprestam" o vetor de outra (formas raras, os **apelidos**) valem menos.

Os vetores também evitam **falsas flexões** (2.3.1). A busca aceita palavras de mesmo começo
como flexão uma da outra ("índices" → "índice"), mas "indicar" e "índice" também começam
igual. Quando as duas palavras têm vetor e o cosseno fica abaixo de 0,15, elas são de
famílias diferentes e não contam como a mesma palavra (`Lexico.sem_relacao()`).

Os vetores ficam num bloco de bytes por addon (`addon_recursos`, ~1,4 MB), lido uma vez; a
tabela de palavras fica no SQLite.

## Diálogo

A compreensão entende **o que** a pessoa pergunta. O diálogo (0.9+, `aprendiz/capacidades/dialogo.py`)
entende **o que ela faz** com a frase, o que um ser humano percebe antes de tudo numa
conversa. Os dados vêm da seção `dialogo` do `compreensao.json`, no addon **Diálogo do
português**; sem ele, nada muda.

| Mensagem | Sem diálogo | Com diálogo |
|---|---|---|
| "Olá, consegue me ajudar?" | a busca acha "ajudei-lhe" (Angola) pela palavra "ajudar" | "Olá! Claro, posso tentar! Me diga o que você quer saber…" |
| "consegue me ajudar com uma gíria de Angola?" | chuta um verbete | "Claro! Me diga qual gíria de Angola você quer saber…" |
| "estou meio perdido hoje" | "Olá! Em que posso ajudar?" (o classificador achou um cumprimento) | acolhe e convida a contar o que está acontecendo |
| "o que você acha da vida?" | responde "leve-leve" | diz com franqueza que não tem opinião própria e mostra o que sabe do assunto |
| "qual o sentido da vida?" | uma regra de gramática com "sentido" | resposta reflexiva, a não ser que você tenha ensinado a sua |
| "não entendi" (depois de uma resposta) | "ainda não fui ensinado" | mostra o texto inteiro de onde a resposta saiu |
| "não era isso" | "ainda não fui ensinado" | lista os outros candidatos da busca anterior e lembra do **Corrigir** |
| "sim" (depois de "quer ativá-lo?") | cumprimento | ativa o addon e responde a pergunta anterior |
| "e em Portugal?" (depois de "o que significa kota em Angola?") | procura "Portugal" | "o que significa kota em Portugal" |

As peças:

- **Aberturas**: cumprimentos no começo da frase ("Olá,", "bom dia,") são separados do resto e
  viram o começo da resposta. Se a frase inteira é um ato ("tudo bem com você?"), o ato vence.
- **Palavras de conversa** ("conseguir", "ajudar", "explicar", "coisa", "hoje"…): sozinhas não
  são assunto. Uma mensagem só com elas não dispara a busca (etapa 4c).
- **Atos de fala**: cada um tem gatilhos, textos de resposta e uma **ação** de uma lista
  fechada do app (`recursos.ACOES_DIALOGO`): `convidar`, `responder`, `acolher`, `crise`,
  `opinar`, `refletir`, `reformular`, `outras_opcoes`, `confirmar` e `negar`. O gatilho aceita
  até duas palavras no meio ("estou **meio** perdido" casa com "estou perdido").
- **Assunto vago**: "uma gíria", "alguma receita" (artigo indefinido) fazem o Aprendiz
  perguntar qual, em vez de chutar.
- **Contexto**: o Aprendiz guarda só a **última troca** da conversa (a pergunta e a resposta,
  com as fontes e os candidatos da busca). É o que basta para "não entendi", "não era isso",
  "sim", "não" e as **continuações** ("e em…", "e no…", "e o…").
- **Crise**: frases de sofrimento grave são reconhecidas em qualquer posição e recebem, antes
  de tudo, os contatos de apoio (CVV 188 no Brasil, SNS 24 em Portugal, número de emergência).

O que o dono ensinou continua valendo mais: se você ensinou exatamente a pergunta, o diálogo
não interfere.

**Limites honestos.** O diálogo não "pensa": reconhece padrões de conversa e escolhe entre
respostas escritas no addon. Ele não cria opiniões, não lembra a conversa inteira e não
responde perguntas abertas com conteúdo que ninguém ensinou. O ganho é não responder fora de
contexto e conduzir a conversa até uma pergunta que a base sabe responder.

## Formato dos arquivos

Descritos em detalhe no início de `aprendiz/addons/recursos.py`:

| Arquivo | Classificação | Conteúdo |
|---|---|---|
| `compreensao.json` | `compreensao` | seções `expressoes`, `tipos_pergunta`, `autoconhecimento`, `fora_de_alcance`, `necessidades`, `catalogo`, `dialogo` (0.9+), `padroes` (2.0) e `ensino` (2.6) |
| `lemas.tsv` | (junto com `compreensao.json`) | `palavra<TAB>lema` ou só `palavra`, já normalizadas |
| `vetores.bin` | `vetores` | binário: cabeçalho, palavras, índice de cada palavra e vetores `int8` |

Segurança: tudo é validado como dado não confiável. Não há regex vinda de addon (só listas de
palavras), as funções de autoconhecimento são uma lista fechada do app, o tamanho do
`vetores.bin` precisa bater exatamente com o cabeçalho e os ids do catálogo só aceitam letras
minúsculas, números e hífen. No diálogo, as ações são uma lista fechada do app e o único
marcador nos textos é `{assunto}`, trocado por texto simples.

## Criar ou atualizar os addons oficiais

No repositório da loja (`aprendiz-addons`):

1. `ferramentas/dados_compreensao.py` gera `lemas.tsv` e `vetores.bin` a partir das fontes
   (lista de lemas de Michal Měchura, sob ODbL, e os vetores do modelo `pt_core_news_md` do
   spaCy). Só é preciso rodar quando essas fontes mudam.
2. `ferramentas/catalogo_compreensao.py` junta `compreensao-base.json` (escrito à mão) com o
   catálogo da loja e gera `compreensao.json`. Rode sempre que um addon da loja mudar.
3. `ferramentas/criar_addon.py` (do app) empacota cada pasta de `fontes/`.

## Licenças dos dados

- **Lemas**: derivados de [lemmatization-lists](https://github.com/michmech/lemmatization-lists),
  de Michal Měchura, sob a Open Database License (ODbL 1.0). O addon de compreensão mantém
  a mesma licença.
- **Vetores**: derivados do pacote `pt_core_news_md` do [spaCy](https://spacy.io/models/pt)
  (Explosion), redistribuídos sob CC BY-SA 4.0.


## Padrões de frase (2.0)

Algumas ideias estão na **estrutura** da frase, e não nas palavras. "Quantos pedidos cada
cliente fez?" é um pedido de contar por grupo; "pedidos" e "cliente" são só o exemplo. A seção
`padroes` do `compreensao.json` guarda essas estruturas:

```json
"padroes": [
  {"padrao": "quantos|quantas * cada|por *", "conceitos": ["agrupar", "contar", "por grupo"]},
  {"padrao": "os|as <n> * mais *", "conceitos": ["limitar", "primeiros", "ordenar"]}
]
```

Peças: a palavra, alternativas `a|b`, a lacuna `*` (de 1 a 3 palavras: o exemplo) e `<n>` (um
número). O padrão é escrito já normalizado (sem acento). Quando ele casa, as palavras das lacunas
saem da busca e os conceitos entram: "quantos pedidos cada cliente fez" é buscado como "quantos
cada fez agrupar contar por grupo". Se a reescrita não acha nada, vale a pergunta original.

Os conceitos precisam ser palavras que os addons de conteúdo usam nos assuntos (`A:`): é assim
que a estrutura da frase chega ao fragmento certo.

### Quando a pergunta original vence o padrão (2.7)

A reescrita só fica se achar resposta, mas isso não basta: "os 3 primeiros caracteres de uma
**string**" bate no padrão `<n> primeiros` (limitar resultados), e a reescrita acha o LIMIT do SQL,
enquanto a pergunta original já achava "como fatiar string em python". Por isso a original vence
quando o 1º lugar dela:

1. tem no título uma palavra da pergunta que o título do 1º da reescrita não tem ("string"), **e**
2. tem confiança maior que a do 1º da reescrita.

As duas condições juntas: só a primeira deixava palavras comuns ("ver", "banco", "código")
decidirem e piorava três casos da homologação. O painel "Por que respondi isso?" mostra, na etapa
"Padrão de frase", a palavra que fez a original ficar.
