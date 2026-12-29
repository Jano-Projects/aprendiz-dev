# Ponte Jano — especificação (ponte 1)

Contrato que liga o Aprendiz às ferramentas do Projeto Jano (Calculadora RTC, JasperLivre e outras).
Tudo roda na própria máquina: nada sai para a rede.

## 1. Papéis

| Papel | Quem | O que faz |
|---|---|---|
| `assistente` | Aprendiz | Lê os manifestos, entende o pedido do usuário e chama as ações |
| `ferramenta` | Calculadora RTC, JasperLivre… | Declara suas ações, executa e mostra o resultado na própria tela |

## 2. Pasta de manifestos

| | Todos os usuários (instalação com admin) | Só o usuário (sem admin) |
|---|---|---|
| Linux | `/usr/share/jano/ferramentas/` | `$XDG_DATA_HOME/jano/ferramentas/` (padrão `~/.local/share/jano/ferramentas/`) |
| Windows | `%ProgramData%\Jano\ferramentas\` | `%LOCALAPPDATA%\Jano\ferramentas\` |

Regras:

1. **Todo instalador da Jano cria a pasta se ela não existir**, sem erro se já existir.
2. Cada programa grava **apenas** o próprio arquivo: `<id>.json`.
3. Na desinstalação, cada programa apaga **apenas** o próprio arquivo; a pasta só é removida se ficar vazia.
4. Instalação sem permissão de administrador: o instalador avisa e usa o nível do usuário.
5. O assistente lê os dois níveis; para o mesmo `id`, **o do usuário prevalece**.
6. Pasta ausente ou vazia = nenhuma integração; nunca é erro.
7. A pasta só guarda informação pública. **Nunca** token, senha ou dado do usuário.

## 3. Manifesto (`<id>.json`)

```json
{
  "ponte": 1,
  "papel": "ferramenta",
  "id": "calculadora-rtc",
  "nome": "Calculadora RTC Fácil",
  "versao": "1.7.0",
  "descricao": "Calcula tributos da Reforma Tributária (CBS, IBS, IS).",
  "addon_recomendado": "aplicacao-calculadora-rtc",
  "acoes": [
    {
      "nome": "comparar_tributacao",
      "descricao": "Compara a tributação de um item em duas datas.",
      "parametros": {
        "item":   { "tipo": "texto", "obrigatorio": true,  "descricao": "Produto ou NCM" },
        "data_1": { "tipo": "data",  "obrigatorio": true,  "descricao": "Primeira data" },
        "data_2": { "tipo": "data",  "obrigatorio": true,  "descricao": "Segunda data" }
      },
      "exemplos": [
        "qual a diferença de imposto do chocolate hoje e em 01/03/2027",
        "compara o imposto do café entre hoje e o ano que vem"
      ],
      "confirmar": false
    }
  ]
}
```

Campos:

- `id`: minúsculas, números e hífen; igual ao nome do arquivo.
- `addon_recomendado`: addon `.aprendiz` da loja oficial que tira as dúvidas sobre a ferramenta (opcional). No
  modo ferramenta, o assistente oferece instalá-lo (ou ativá-lo) com um clique e, entre respostas que cobrem a
  pergunta igualmente bem, prefere as dele.
- `exemplos`: frases que o addon usa para ligar a fala do usuário à ação.
- `palavras` (opcional): a frase precisa ter ao menos uma delas (ou uma data, se a ação recebe data) para virar
  esta ação. Evita que uma dúvida parecida com o comando seja executada: com `"palavras": ["imposto", "tributo",
  "cbs"]`, *qual a diferença entre CST e cClassTrib?* vai para a base de conhecimento, e não para a comparação.
- `confirmar: true`: ações que gravam, sobrescrevem ou apagam. O assistente **pergunta ao usuário antes** e envia `"confirmado": true`.

Tipos de parâmetro: `texto`, `inteiro`, `decimal`, `booleano`, `data` (`AAAA-MM-DD`), `lista` (com `"itens": {tipo}`), `escolha` (com `"opcoes": [...]`).

Desde o Aprendiz 2.25 há também `uf`: a sigla de um estado (`SP`, `BA`), reconhecida pela sigla ou pelo nome
("São Paulo", "para a Bahia"). Com `"lado": "origem"` ou `"lado": "destino"`, o Aprendiz decide qual estado vai
em cada parâmetro pelo que vem antes: *de*, *do*, *da*, *saindo de* indicam a origem; *para* (mesmo com palavras no
meio, como "para empresas do Paraná") indica o destino. Um estado só, sem lado, vale para os dois. Siglas em
minúsculas só contam depois de *de* ou *para*, para não confundir "a" e "o" com estados. Um Aprendiz anterior à
2.25 ignora o tipo e deixa o parâmetro sem preencher, por isso ele deve ser opcional.

Como o assistente tira um parâmetro `texto` da frase (quando a ação tem um só):

- o texto depois de **dois-pontos** vai exatamente como foi escrito: *usa esta consulta: select nome, valor
  from vendas* → `select nome, valor from vendas` (vírgulas, aspas e `*` preservados);
- um **código** com pontos ou com 8 dígitos ou mais vai inteiro, e não vira número: *inclui o 0901.21.00 na
  nota* → `0901.21.00`;
- o nome logo depois de *campo*, *coluna*, *parâmetro*, *variável* ou *fórmula* (2.32), mesmo que seja uma palavra
  comum: *filtra por período pelo campo DATA* → `DATA`;
- fora isso, as palavras que **não** estão nos `exemplos` da ação. Por isso os exemplos devem ser genéricos
  (*adiciona o campo*, e não *adiciona o campo cidade*): uma palavra do exemplo some do valor extraído.

### Manifesto do assistente (`aprendiz.json`)

```json
{
  "ponte": 1,
  "papel": "assistente",
  "id": "aprendiz",
  "nome": "Aprendiz",
  "versao": "2.10.0",
  "executavel": "/home/usuario/aprendiz/.venv/bin/python",
  "abrir_em_ferramenta": ["-m", "aprendiz", "--ferramenta", "{id}"],
  "pasta_trabalho": "/home/usuario/aprendiz"
}
```

- O **instalador** (`.msi`, `.deb`, `.rpm`) grava este arquivo no **nível da máquina**, com administrador
  (`aprendiz --registrar-ponte`), e o tira ao desinstalar (`--remover-ponte`). Assim ele vale para todos os
  usuários desde a instalação: numa empresa, quem instala (a conta da TI) não é quem usa.
- O Aprendiz também o grava no nível do usuário **a cada abertura** (só reescreve se algo mudou), então o
  caminho do executável fica certo mesmo numa instalação pelo código-fonte.
- No Windows, `executavel` aponta para o `pythonw.exe` (sem janela de console).
- `pasta_trabalho` (opcional): a pasta de onde o comando deve rodar. O Aprendiz precisa dela porque
  `python -m aprendiz` só acha o pacote de dentro da pasta do projeto. No executável empacotado,
  `abrir_em_ferramenta` é só `["--ferramenta", "{id}"]`.
- A ferramenta só mostra o botão **Perguntar ao Aprendiz** se este arquivo existir. Ao clicar, executa
  `executavel` com `abrir_em_ferramenta`, trocando `{id}` pelo próprio id, dentro de `pasta_trabalho`
(se houver). Se o processo terminar logo com erro, a ferramenta mostra o motivo em vez de ficar calada.
  Com o Aprendiz já aberto, o processo lançado entrega o pedido a ele e termina logo, **com código 0**:
  a ferramenta deve tratar só a saída com erro como falha.

### Repetir e corrigir

O assistente guarda o último pedido executado (mesmo o que falhou) e aceita, na mensagem seguinte, *de novo*
ou uma frase que começa com *agora*, *e com*, *e o*, *na verdade*, *não, era*… trazendo só o que muda (uma
data, um número, uma opção ou o texto). A ferramenta recebe um pedido comum, com todos os parâmetros: não há
nada a implementar do lado dela. Ações com `confirmar: true` pedem confirmação de novo.

### Vários comandos numa frase

*adiciona o café com valor 25,90 e calcula a nota* vira dois pedidos comuns, enviados um depois do outro
(cada um com a resposta da ferramenta antes do próximo). A ferramenta não precisa fazer nada de diferente.

### Frases do dono

O assistente pode aprender frases de cada pessoa para uma ação (*quando eu disser fecha a conta, é calcula a
nota*). Elas ficam no banco do assistente, junto dos `exemplos` do manifesto na hora de reconhecer o pedido,
e não mudam o manifesto nem a ferramenta.

### Desempate

Quando duas ações empatam na nota, vale a de exemplo mais parecido com a frase inteira: "resume a conferência da
nota" vai para `resumir_conferencia`, não para `resumir_nota` (2.25). Uma frase sem interrogação que forma um
comando completo e começa como os exemplos da ação ("compara o imposto… quem vende é a indústria") é comando,
mesmo com um "quem" no meio.

### Dúvida ou comando
Desde a 2.24, uma mensagem com várias partes ou que conta um caso é lida antes da Ponte (veja
[raciocínio](../estudo/raciocinio.md)). Ela só vira ação se todas as perguntas forem comandos completos, ditos
quase como nos `exemplos`. Um comando reconhecido pela metade, quando o addon da ferramenta responde
exatamente aquela pergunta, é tratado como dúvida. Desde a 2.26, também é dúvida uma pergunta que começa com "como", "por que", "o que"…
e não abre nem soa como um exemplo da ação, mesmo que forme um comando completo: "como numerar páginas no
jasper?" não numera as páginas, mas "por que a compilação falhou?", que é o exemplo de `explicar_compilacao`,
continua comando. Por isso, os `exemplos` devem trazer as perguntas que são mesmo pedidos, e não devem trazer
valores concretos (nomes de campo, produtos): as palavras dos exemplos não entram no parâmetro de texto.

### Homologação

Cada versão do assistente é homologada com as frases de `tests/dados/ponte/casos.json` e uma cópia do
manifesto de cada ferramenta (`tests/dados/ponte/<id>.json`). Ao mudar as ações, os exemplos ou as `palavras`
de uma ferramenta, atualize essa cópia e acrescente as frases novas ao arquivo de casos.

### Ações de consulta

Uma ação sem parâmetros e com `confirmar: false` que só **lê** o que está na tela é uma ação de consulta:
*descreve o relatório aberto*, *resume a nota*. É o jeito de o Aprendiz responder sobre o caso do usuário (os
campos deste relatório, os itens desta nota), e não sobre um caso genérico.

Desde o Aprendiz 2.27, a ferramenta declara essas ações com `"consulta": true` (opcional; quem não conhece o campo
o ignora). Com ele, a ação pode ter parâmetros opcionais (`nome`, para um item só), e o Aprendiz:

- chama a consulta quando a pergunta fala só do que ela mostra: toda palavra precisa estar nos `exemplos` ou nas
  `palavras`, ser vazia ("o", "do", "aberto") ou ser um nome do documento (`V_LOGO`). *quais parâmetros tem o
  relatório?* lista; *quais parâmetros devo criar?* é dúvida. Um número de até três dígitos é o do item (2.28); um
  ano ou uma data fala da regra, e *o que é…* pede o conceito: os dois são dúvida. Por isso, dê vários `exemplos` do jeito que se pergunta;
- **nunca** usa uma pergunta para mudar algo: *o relatório está em paisagem ou retrato?* e *mostra a consulta* não
  chamam uma ação sem `consulta`, a não ser que um exemplo dela comece com a mesma palavra. *Posso apagar um
  campo?* e *devo trocar a consulta?* também não (2.32): quem pergunta se pode ainda não mandou;
- não mostra quando a frase manda mudar (*troca o sql*).

Uma ação que muda a tela, mesmo sem parâmetros (*numera as páginas*), **não** é consulta. Nas ferramentas que não
declaram o campo, contam como consulta as ações sem parâmetros e sem confirmação cujo nome começa com `descrever_`,
`explicar_`, `resumir_`, `mostrar_`, `listar_` ou `conferir_`. A ferramenta não deve trazer a janela para a frente
numa consulta: ela cobriria a resposta.

### Erros de digitação

Desde a 2.27, letras trocadas numa das `palavras` das ações não atrapalham: "slq" vale "sql", "conulta" vale
"consulta". Isso só escolhe a ação; os valores dos parâmetros vão como a pessoa escreveu.

### Modo ferramenta

Aberto com `--ferramenta <id>`, o Aprendiz:

- abre numa janela estreita (painel ao lado da ferramenta) com um selo do nome da ferramenta no topo;
- envia o id em cada pergunta (`"ferramenta"` em `POST /api/chat`);
- mostra acima da caixa de mensagem uma sugestão clicável por ação (a primeira frase de `exemplos`), que
  preenche a caixa sem enviar;
- responde *o que posso pedir aqui?* (ou *quais comandos*, *ajuda*) com a lista das ações, a descrição e um exemplo;
- só nesse modo reconhece comandos da ferramenta: pergunta o que faltar, pede confirmação nas ações com
  `confirmar: true` e repassa as `opcoes` de um erro `ambiguo`.

`GET /api/ferramentas` (API do Aprendiz) lista as ferramentas instaladas.

## 4. Arquivo de execução (privado)

Enquanto está aberta, a ferramenta mantém um arquivo só do usuário dizendo onde e como falar com ela:

| Sistema | Pasta |
|---|---|
| Linux | `$XDG_STATE_HOME/jano/ponte/` (padrão `~/.local/state/jano/ponte/`), permissão `0700`; arquivo `0600` |
| Windows | `%LOCALAPPDATA%\Jano\ponte\` |

`<id>.json`:

```json
{ "ponte": 1, "id": "calculadora-rtc", "porta": 41873, "token": "…", "pid": 12345, "iniciado_em": "2026-12-03T10:52:00" }
```

- Porta escolhida pelo sistema ao abrir (porta 0), escutando **somente em `127.0.0.1`**.
- Token novo a cada abertura (`secrets.token_urlsafe(32)` ou equivalente).
- Ao fechar, a ferramenta apaga o arquivo. Se sobrar um arquivo antigo, o assistente o trata como "ferramenta fechada" quando `/ponte/saude` não responder.

## 5. Canal HTTP

### `GET /ponte/saude` (sem token)

```json
{ "ok": true, "id": "calculadora-rtc", "versao": "1.7.0", "ponte": 1 }
```

### `POST /ponte/acao`

Cabeçalho obrigatório: `Authorization: Bearer <token>`.

```json
{ "id_pedido": "a1b2", "acao": "comparar_tributacao",
  "parametros": { "item": "chocolate", "data_1": "2026-12-03", "data_2": "2027-03-01" },
  "confirmado": false }
```

Sucesso:

```json
{ "ok": true, "id_pedido": "a1b2",
  "resultado": { "...": "dados estruturados" },
  "mensagem": "Texto curto para o assistente mostrar no chat." }
```

Falha:

```json
{ "ok": false, "id_pedido": "a1b2",
  "erro": { "codigo": "parametro_invalido", "mensagem": "Data fora do período da reforma.", "campo": "data_2",
            "opcoes": ["chocolate em barra", "bombom", "achocolatado em pó"] } }
```

`campo` e `opcoes` são opcionais. Com `opcoes`, o assistente pergunta ao usuário qual delas e repete o pedido.

| Código | HTTP | Significado |
|---|---|---|
| `nao_autorizado` | 401 | Token ausente ou errado |
| `rota_desconhecida` | 404 | Caminho inexistente |
| `pedido_invalido` | 400 | JSON malformado |
| `acao_desconhecida` | 400 | Ação não declarada no manifesto |
| `parametro_ausente` | 400 | Falta parâmetro obrigatório (`campo` indica qual) |
| `parametro_invalido` | 400 | Valor fora do tipo ou do domínio |
| `ambiguo` | 409 | Mais de uma interpretação; ver `opcoes` |
| `precisa_confirmacao` | 409 | Ação com `confirmar: true` chegou sem `confirmado: true` |
| `falha_execucao` | 500 | Erro interno da ferramenta |

A ferramenta executa a ação **e atualiza a própria tela** (preenche os campos, destaca o resultado).
O assistente só mostra a `mensagem` no chat.

O arquivo de execução pode aparecer antes de a janela ficar pronta. Um pedido que chega nesse meio-tempo deve
**esperar** a ferramenta terminar de abrir (o JasperLivre 1.0 espera até 10 s), e não falhar: o assistente aguarda a
resposta por até 45 s.

## 6. Segurança

- Escutar só em `127.0.0.1`; nunca em `0.0.0.0`.
- Comparar o token em tempo constante.
- **Não** enviar cabeçalhos CORS: assim uma página aberta no navegador não consegue chamar a ponte.
- Validar todos os parâmetros pelo manifesto antes de executar: ação declarada, obrigatórios, tipos e `opcoes` (sem
  diferenciar maiúsculas nem acentos). Um pedido recusado não muda nada na tela.
- Conferir de novo a confirmação: a ação com `confirmar: true` sem `"confirmado": true` é recusada com
  `precisa_confirmacao`, mesmo que o assistente já devesse ter perguntado.

## 7. Versão da ponte

`"ponte": 1` só muda quando um campo obrigatório muda ou some. Campos novos e opcionais não mudam o número;
quem lê ignora campos que não conhece.
