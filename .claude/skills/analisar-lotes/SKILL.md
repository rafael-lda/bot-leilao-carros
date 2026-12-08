---
name: analisar-lotes
description: Triagem e custo na garagem dos lotes de leilão da lista do Bot Leilão Carros (1OUTPUT/lotes-a-monitorar.md). Confere cada lote contra o veículo-alvo (câmbio, sinistro, sucata, mecânica, km, teto, versão), reconfere a cada execução os "a confirmar" (lance atual, data do pregão), anota e informa por leiloeiro o resultado dos pregões que já passaram e as reaparições, move os reprovados para lotes-descartados.md com motivo e evidência, e para os aprovados consulta a FIPE e calcula o custo com o carro na garagem em Londrina e o lance máximo. Use sempre que o Rafael pedir /analisar-lotes, "analisa os lotes", "triagem da lista", "quais lotes servem", "quanto fica esse carro na garagem", "vale a pena o lote 5", "FIPE do lote", "lance máximo", "devolve o lote 2", "como foram os pregões", "o que vendeu", ou quiser revisar, limpar ou avaliar a lista de monitoramento, mesmo sem dizer "skill".
---

# Analisar lotes

O bot acrescenta à lista `1OUTPUT/lotes-a-monitorar.md` todo lote que casa com um veículo-alvo, mas só filtra o que o site informa em campo: marca, modelo, ano, lance e às vezes km. O resto vem em texto livre ("SINISTRADO", "DYN 20M", "MECÂNICA COM PROBLEMAS") ou só na página do lote. Esta skill faz o pente fino que o bot não consegue: decide, lote a lote, se o carro serve, e calcula quanto ele custa na garagem.

**Divisão de trabalho:** você julga; a linha de comando do bot lê, calcula e escreve. Nunca edite a lista à mão, nem faça conta de cabeça. A lista tem um formato que o bot e o Rafael usam (números, comentário `<!-- lote: ... -->`), e os comandos escrevem sem estragar nada, com a trava da varredura.

## Comandos

Rode da raiz do projeto com o Python do projeto: `venv\Scripts\python.exe` no Windows, `.venv/bin/python` (ou `venv/bin/python`) no Linux. Todos aceitam `--raiz <pasta>` (padrão: a atual) e respondem JSON na saída padrão; erro vem como `{"erro": "..."}`.

| Comando | Para quê |
|---------|----------|
| `python -m bot_leilao analise lotes [--numero N \| --link URL]` | Lotes com os campos e o alvo (critérios e texto `triagem`) |
| `python -m bot_leilao analise pagina <número ou link>` | Lê o lote no site pelo acesso do bot: campos e texto da página |
| `python -m bot_leilao analise triar <n> --veredito aprovado` | Marca aprovado |
| `python -m bot_leilao analise triar <n> --veredito a-confirmar --falta "câmbio; lance"` | Marca a confirmar |
| `python -m bot_leilao analise triar <n> --veredito reprovado --motivo "..." --evidencia "..."` | Move para `lotes-descartados.md` |
| `python -m bot_leilao analise triar <n> --veredito encerrado --motivo "<resultado>"` | Pregão acabou: grava o resultado e o lote sai da lista no fim da triagem |
| `python -m bot_leilao analise devolver <n>` | Traz um descartado de volta |
| `python -m bot_leilao analise destacar <n> [--marca TEXTO \| --remover]` | Marca o bloco no topo (padrão `**MONITORAR**`) |
| `python -m bot_leilao analise anotar <n> --campo "Câmbio" --valor "..."` | Grava um campo (`Câmbio`, `Resultado do pregão`, `Lance atual`, `Pregão`, `Pátio`, `Km`, `Procedência`, `Lance de arremate` ou `Reaparição`) |
| `python -m bot_leilao analise reaparicoes` | Lotes que são o mesmo carro (mesmo modelo e ano, mesma km ou final de placa) |
| `python -m bot_leilao analise arquivar [--lotes 1-20 \| 1,6,9]` | Move os encerrados para `lotes-encerrados.md` (histórico de preço) |
| `python -m bot_leilao analise fipe-candidatos --marca M --modelo "termos" --ano A` | Versões FIPE daquele ano com valor e código |
| `python -m bot_leilao analise fipe-valor --codigo C --ano A` | Valor de um código FIPE |
| `python -m bot_leilao analise custo --lance L [--despesa D] --patio "Cidade - UF" [--documento-uf UF] [--fipe F] [--reparos-extra R --motivo-reparos "..."]` | Custo na garagem, % da FIPE, lance máximo |
| `python -m bot_leilao analise anotar-custo <n> --json -` | Grava FIPE e custo no bloco (JSON pela entrada padrão) |

Código de saída 3 significa varredura em andamento: pare, avise o Rafael e não tente de novo sozinho.

## O que preencher em cada lote

A regra é uma só: **lote com campo vazio é lote incompleto.** Não espere o Rafael apontar o que falta nem pedir
conta de distância, de frete ou de FIPE: vá à página do lote, procure o dado e preencha. A sequência inteira é
sua; ele só precisa voltar à conversa para o que exige decisão dele.

Em cada lote que entra na análise:

| Campo | De onde vem | Quando o site não traz |
|-------|-------------|------------------------|
| **Km** | página do lote | `_não fornecido pelo site_` |
| **Câmbio** | título, página | `_não fornecido pelo site_` |
| **Pregão** | página | fica vazio, e o lote vira "a confirmar — data" |
| **Resultado do pregão** e **Lance de arremate** | página, depois do pregão | `_não divulgado pelo site_` |
| **Procedência** | observações, comitente, página | `_não informada pelo site_` |
| **Pátio** | endereço da página, reduzido a "Cidade - UF" | fica só a UF, e o frete sai "a confirmar" |
| **FIPE** | `analise fipe-candidatos` / `fipe-valor` | `_pendente_`, para a próxima execução |
| **Lance atual** | página | mantém o que o bloco já tem |
| **Frete**, **Valor estimado na garagem**, **Lance máximo**, **Folga** | `analise custo` | o que falta fica fora do total, marcado |

**A procedência de cada número vai escrita no próprio valor.** O Rafael decide lance com esses campos e precisa
saber em qual confiar:

- `- **Km:** 137.496 km (leiloeiro)` — veio do site, é informação do vendedor;
- `- **Frete:** R$ 2.696 (599 km × R$ 4,50, estimativa)` — foi calculado por rota, não é orçamento;
- `- **FIPE:** R$ 73.192 — KICKS S 1.6 16V Flex 5p Aut. (023156-8, outubro/2026)` — veio da tabela oficial;
- `- **Câmbio:** _não fornecido pelo site_` — foi procurado e não existe.

Campo vazio e campo "não informado" são coisas diferentes para quem decide: o primeiro parece esquecimento, o
segundo é resposta. Nunca deixe vazio o que você já procurou.

**Se o próprio leiloeiro publicar a FIPE**, grave o valor dele marcado e, ao lado, o da tabela quando conseguir
consultar: `R$ 68.000 (leiloeiro) · R$ 73.192 (023156-8, outubro/2026)`. A diferença entre os dois interessa —
leiloeiro que anuncia FIPE baixa está inflando o desconto aparente do lote.

## Triagem

### 1. Ler

`analise lotes` (ou só o lote pedido). Entram na análise:

- lotes sem linha **Triagem**;
- lotes com **Triagem** "a confirmar": são reconferidos em toda execução (seção 3), porque a informação que faltava (lance, data, câmbio) costuma aparecer depois;
- lotes cujo **Pregão** já passou e que ainda não estão **encerrados** (inclusive os aprovados).

Pule os encerrados e os aprovados com pregão por vir, a menos que o Rafael peça para refazer. Lote sem alvo (`"alvo": null`) é de um alvo desativado: deixe "a confirmar — alvo desativado" e siga.

**Comece pelos lotes cujo pregão está mais perto, não pelo número do lote.** Quem tem pregão nas próximas 48h é
o único que ainda pode ser arrematado; quem já venceu só rende histórico de preço. Entre 17/11 e 08/12/2026 a
triagem não rodou e treze lotes com a versão automática dos modelos-alvo — seis Fluence DYN20A, dois Sentra
20SL CVT, um Kicks SV CVT — venceram sem que a página de nenhum deles fosse aberta. Desde a emenda de
08/12/2026 a varredura cobra isso no Telegram ("⚠ N lotes com pregão em até 48h e sem decisão"): quando o
Rafael chega com essa mensagem, são esses os lotes a tratar primeiro, na ordem do pregão.

### 2. Julgar cada lote

Cada lote recebe um veredito:

- **aprovado:** nada no que se sabe contraria o alvo;
- **reprovado:** uma evidência clara contraria um critério;
- **a confirmar:** falta informação para decidir;
- **encerrado:** o pregão acabou e nada reprova o lote; o resultado é gravado no bloco, e o bloco vai para `lotes-encerrados.md` no fim da triagem (seção "Arquivar os encerrados").

**Na dúvida, a confirmar.** Um reprovado sai da lista e o Rafael pode nunca mais olhar; um "a confirmar" custa só uma olhada. Reprove só com evidência que você consegue citar (trecho do título, da observação ou da página).

Confira os critérios nesta ordem; o primeiro que reprovar decide o motivo, e os outros podem entrar na evidência:

| Critério | De onde vem | Reprova quando | A confirmar quando |
|----------|-------------|----------------|--------------------|
| Lote retirado | Observações, página | "RETIRADO" | — |
| Tipo de leilão | `alvo.tipos_leilao`; observações e comitente | Texto diz outra origem (ex.: seguradora quando o alvo só aceita financiamento) | — |
| Ano de modelo | `alvo.ano_min`/`ano_max`; título | Fora da faixa | — |
| Teto | `alvo.preco_maximo` × Lance atual (senão Lance ao entrar) | Lance acima do teto | "Preço a confirmar" não reprova |
| Km | `alvo.quilometragem_maxima`; campo Km, página | Acima do máximo | Sem km e o alvo tem máximo |
| Câmbio | `criterios.cambio`; campo Câmbio, título, página | Câmbio conhecido fora da lista | Título e página não dizem |
| Sinistro | `criterios.aceitar_sinistro` | "SINISTRADO", "RECUPERADO DE SINISTRO", média ou grande monta | — |
| Sucata | `criterios.aceitar_sucata` | "SUCATA", "BAIXA PERMANENTE" | — |
| Mecânica | `criterios.aceitar_mecanica_com_problema` | "MECÂNICA COM PROBLEMAS", "NÃO FUNCIONA", "MOTOR BATENDO", "CÂMBIO DANDO TRANCO" | — |
| Avarias | `criterios.aceitar_pequenas_avarias` | "PEQUENOS AMASSADOS" com o critério falso | Dano com local e sem tamanho ("TRASEIRO", "FRONTAL"), "NÃO AVALIÁVEL" |
| Versão preferida | `alvo.triagem` (texto do Rafael) | Título mostra claramente outra versão ou motor | Título não diz a versão |
| Documento | Observações, página | "SEM DOCUMENTO", "DOCUMENTO BAIXADO" | — |

"Motor dá partida e engrena" é bom sinal, não problema.

**Procedência: financiamento, sinistro e monta.** Grave sempre no campo `Procedência`, porque é o que decide o
critério e também o preço de revenda:

- **recuperado de financiamento** — carro retomado por falta de pagamento. Não bateu, o documento fica limpo. É o
  que os alvos pedem (`tipos_leilao: [financiamento]`).
- **média monta** — sinistro recuperável: volta a circular depois de consertado e vistoriado, **mas o CRLV passa a
  trazer "recuperado de média monta" para sempre**. Essa observação derruba a revenda em 15 a 30% e complica
  financiamento e seguro. Reprovado por `aceitar_sinistro: false`.
- **grande monta** — irrecuperável, com **baixa permanente** do registro: não pode ser licenciado nunca mais, só
  vale como peça. Reprovado.
- **avaria sem monta** — lata amassada, colisão leve. **Não existe "leve monta"**: a lei só reconhece média e
  grande. Carro assim tem documento limpo e fica na lista (`aceitar_pequenas_avarias: true`), com reserva de
  reparo no custo.

O que reprova não é a batida, é a marca no documento. Por isso a procedência vale mais que a foto do dano.

**Pregão que já passou não reprova.** O Rafael está investigando a viabilidade dos leilões e quer ver o resultado desses lotes. Rode `analise pagina <n>`: se vier `campos.resultado`, grave com `analise anotar <n> --campo "Resultado do pregão" --valor "<data do pregão>: <resultado>"`; se não vier, `"<data>: resultado não informado pelo site"`. Quando o resultado tem valor e você sabe a FIPE da versão (bloco ou `analise fipe-candidatos`), acrescente o percentual: `"14/10: vendido; maior lance R$ 43.500 (65% da FIPE R$ 66.872)"`; é o dado que o Rafael usa para calibrar o teto. Depois julgue pelos critérios: com evidência que reprova, reprove (anote o resultado antes, para ele ir junto para os descartados); senão, `triar <n> --veredito encerrado --motivo "<resultado curto>"`, nunca "aprovado": um carro vendido ou com o pregão fechado não está disponível. Nunca grave apelido de quem deu lance.

Cada leiloeiro mostra uma coisa diferente depois do pregão (o Kuss não divulga valor; a Copart tira o lote da busca; Vip, Freitas e Milan mostram a situação final). O que cada um mostra, e como ler, está em `references/resultados-por-leiloeiro.md`: leia esse arquivo quando houver pregão passado. Se a página mostrar algo que o arquivo não prevê (situação nova, valor que antes não aparecia), conte ao Rafael no resumo e proponha atualizar o arquivo.

**Lendo câmbio pelo título:** "CVT", "AT", "AUT", "AUTOM", "AUTOMÁTICO" → automático ou CVT; "MT", "MEC", "MANUAL" → manual. Na Renault e em importados do Kuss, o sufixo da motorização diz o câmbio: "DYN 20A" é 2.0 automático, "DYN 20M" é 2.0 manual. "1.6 16V" sozinho não diz nada: o mesmo motor tem versões manuais e CVT. A Copart não escreve câmbio em campo nenhum — mas o preço dela denuncia a versão (regra abaixo).

**Câmbio da Copart pela FIPE que ela mesma publica** (descoberto em 17/11/2026). A Copart não informa câmbio,
mas **quando classifica um lote ela publica o valor FIPE daquele lote**. Como as versões de um mesmo modelo e
ano têm valores diferentes na tabela, o valor identifica a versão — e a versão diz o câmbio. É dedução por
eliminação, com evidência citável, e é a única forma de tirar um lote da Copart do limbo:

1. Pegue o valor FIPE que a Copart publica no lote (campo da página ou das observações).
2. `analise fipe-candidatos --marca M --modelo "termos" --ano A` para listar as versões daquele ano com valor.
3. Compare. Se o valor da Copart casa com **uma** versão, o câmbio dela é o câmbio do lote.

Caso que provou a regra: lote 30, Duster 2022, FIPE da Copart R$ 71.631. Na tabela, só
`DUSTER Zen 1.6 16V Flex Mec.` (025303-0) tinha esse valor; as automáticas iam de R$ 78.025 a R$ 85.020. Logo
manual, reprovado — dois dias antes do pregão, que era em 19/11 com lance em R$ 33.350.

Grave citando a conta:
`analise anotar <n> --campo "Câmbio" --valor "manual (FIPE da Copart R$ 71.631 = Zen 1.6 Mec. 025303-0; as automáticas vão de R$ 78.025 a R$ 85.020)"`

Quando o valor casa com **mais de uma** versão, ou quando as versões manual e automática daquele ano têm o
mesmo valor, a regra não decide: continua "a confirmar — câmbio". E lote em **"Aguardando classificação"**
ainda não tem FIPE publicada; é por isso que os lotes 4, 5, 6, 7, 9, 41, 56 e 58 estão parados desde outubro.
Reconfira-os a cada execução: a FIPE aparece quando a Copart classifica, e aí o câmbio sai sozinho.

**Câmbio deduzido:** quando o título ou a página diz o câmbio e o campo Câmbio do bloco está vazio, grave com `analise anotar <n> --campo "Câmbio" --valor "automático (título 'DYN 20A')"`, citando de onde veio. Assim o Rafael não precisa deduzir de novo.

**Reaparições:** rode `analise reaparicoes` uma vez por execução, em vez de comparar os blocos a olho. Ele
agrupa os lotes que são o mesmo carro — mesmo modelo e ano, com a mesma km ou o mesmo final de placa — e exige os
três juntos, porque a máscara do leiloeiro se repete entre carros diferentes ("F\*\*-\*\*35" aparece em modelos
que nada têm a ver).

Para cada grupo, grave no bloco mais novo:
`analise anotar <n> --campo "Reaparição" --valor "mesmo carro do lote 31, não vendeu em 23/10 por R$ 53.500"`.

Isso é campo, não observação de resumo: carro que volta é carro que ninguém quis pelo preço pedido, e é a margem
de negociação do Rafael. Quando o carro volta, **o número do lote e a URL mudam** — o link antigo morre, não há o
que monitorar nele, e é a varredura que pega a volta.

### 3. Reconferir os "a confirmar"

Para cada lote "a confirmar", rode `analise pagina <n>` e compare com o bloco:

- **Lance:** se `campos.lance_corrente` veio e difere do **Lance atual** do bloco, grave `analise anotar <n> --campo "Lance atual" --valor "R$ <valor> (lido em <dd/mm/aaaa>)"`. Na Copart, "Aguardando classificação" ainda não tem lance: não grave nada.
- **Pregão:** se `campos.pregao_em` veio e o bloco não tem **Pregão** ou tem outro, grave `analise anotar <n> --campo "Pregão" --valor "<dd/mm/aaaa hh:mm>"`.
- **Resultado:** se veio `campos.resultado`, o pregão acabou: siga a regra do pregão passado acima.
- **Pátio:** se o bloco tem só a UF (`PR`, `MA`) e `campos.patio` veio com cidade, grave `analise anotar <n> --campo "Pátio" --valor "Colombo - PR"`. Veja "Pátio só com a UF" abaixo.
- **Julgue de novo** com o que chegou: o lote pode virar aprovado, reprovado (ex.: lance passou do teto) ou continuar a confirmar com outra pendência. Grave sempre com `analise triar`: a linha Triagem nova substitui a antiga e leva a data de hoje, para o Rafael ver que foi reconferido.

Leia todos os "a confirmar", mesmo os da Copart e do Milan; no Milan, avise o custo (~US$ 0,08 por página) no resumo. Se a página não trouxe nada novo, mantenha o veredito e diga "sem novidade" no resumo; regrave a triagem só se a pendência mudou.

### 3b. Pátio só com a UF

Vários leiloeiros põem só a UF no card da busca (a Vip escreve "Local do Lote: PR") e o endereço completo na
página do lote ("Localização RUA CASTELO BRANCO, 480, CANGUIRI, COLOMBO, PR - CEP: 83412580"). Com só a UF não
há distância, e sem distância o frete fica fora do custo — num lote em Colombo - PR isso são R$ 1.818 que
sumiram da conta, o bastante para o lance máximo sair errado.

Por isso: **lote cujo Pátio tem só duas letras é um lote incompleto.** Rode `analise pagina <n>`; a leitura já
devolve `campos.patio` com a cidade ("Colombo - PR"), e você grava com `analise anotar <n> --campo "Pátio"`.
Depois use essa cidade no `--patio` do `analise custo`.

A distância vem do `analise custo`, que tenta nesta ordem: a tabela `distancias` do `custos.yaml` (correção do
Rafael), o cache `dados/distancias.json` e, por último, geocodificação e rota por OpenStreetMap. **É estimativa
de rota, não precisa ser exata** — serve para saber se o frete inviabiliza o lote. Se a cidade não for
encontrada, o frete fica "a confirmar": diga isso no resumo, não chute.

### 4. Ler a página dos outros só quando ela pode decidir

Se o bloco não basta (ex.: câmbio desconhecido num lote do Vip, cuja página traz "Câmbio Automático"), rode `analise pagina <n>`. Não abra o site no navegador: Milan (Cloudflare) e Copart (Imperva) barram robô, e a regra do projeto é passar só pelo acesso do bot. No Milan cada página custa cerca de US$ 0,08 (`"pago": true`): leia só quando a página pode mudar o veredito, e some no resumo. Na Copart a "página" é a busca pelo número do lote, sem câmbio — mas com a FIPE, quando o lote já foi classificado, e daí sai o câmbio pela regra da FIPE acima. Erro de acesso não reprova: o lote fica a confirmar.

**A página do Vip publica mais do que o bloco mostra.** Quando ler um lote do Vip, aproveite estes três, que a
busca não traz e o parser ainda não extrai (leia no texto da página):

- **`Funcionando na Entrada`** (Sim/Não) — "Não" é reprova direta por `aceitar_mecanica_com_problema: false`. Foi
  o que reprovou o lote 47, que depois vendeu por R$ 14.800, 38% da FIPE.
- **`Procedência`** — ex.: "Recuperado Financiamento (Conservado)". Vai para o campo `Procedência` do bloco.
- **`Comitente`** — quem mandou o carro para o leilão (BV FINANCEIRA, BRADESCO FINANCIAMENTOS). Confirma o tipo de
  leilão quando `alvo.tipos_leilao` só aceita financiamento.

### 5. Mostrar o resumo antes de mover

Antes de gravar, mostre ao Rafael:

```
Triagem de <data>: <N> lotes
Aprovados (<n>): 1 Kicks S CVT 2019 ...
Reprovados (<n>), vão para lotes-descartados.md:
  2 Fluence DYN 20M 2015: câmbio manual (título "DYN 20M"); também "MECÂNICA COM PROBLEMAS"
A confirmar (<n>):
  5 Kicks 1.6 16V 2019 (Copart): câmbio; data e lance
Reconferidos (<n>): 4 Duster 2022 (Copart): pregão 22/10 10:00, lance R$ 21.000 → continua a confirmar (câmbio)
Encerrados (<n>): 15 HB20 Limited 2023 (Freitas): vendido em 14/10 por R$ 43.500 (65% da FIPE)
Arquivados (<n>) em lotes-encerrados.md: 15, 18, 22 — ficam <n> lotes na lista
Reaparições (<n>): 45 é o mesmo carro do 31 (placa G\_\_-\_\_\_5), que não vendeu em 23/10
Sem folga (<n>): 45 Kicks S CVT 2018: lance de entrada R$ 45.500 contra lance máximo R$ 46.394
Resultados dos pregões, por leiloeiro:
  Claudio Kuss: 1 Kicks S CVT 2019, 13/10: último lance presencial; valor não divulgado pelo site
  Freitas: ...
Páginas lidas: <n> (<n> pagas, ~US$ <total>)
```

Agrupe os resultados por leiloeiro, na ordem da lista, e diga em uma linha o que aquele leiloeiro divulga (ex.: "Kuss: só o tipo do último lance"; "Copart: lote some da busca, sem resultado público"). Inclua também, quando houver: as reaparições e o câmbio deduzido que vai ser gravado.

**Referência para os "a confirmar":** quando um lote está "a confirmar" só por falta de câmbio, versão ou lance, dê ao Rafael uma referência de viabilidade, sem gravar no bloco: a FIPE da versão automática mais barata daquele ano (`analise fipe-candidatos`) e o lance máximo para ela (`analise custo --lance 0 --patio ... --fipe <valor>`: com lance 0, só o `lance_maximo` interessa). Diga que é referência, com a versão suposta. Isso mostra quais pátios ficam inviáveis pelo frete antes de qualquer lance.

Pergunte se pode gravar. Se o Rafael já disse para aplicar direto, grave sem perguntar. Depois grave com `analise anotar` (câmbio, resultado, lance atual, pregão) e `analise triar`, um lote por vez, e confirme no fim quantos foram gravados.

## Custo na garagem (aprovados)

Lote encerrado não tem custo: o pregão acabou. Para ele, só o % da FIPE do resultado (seção "Pregão que já passou").

**Nenhum leiloeiro publica a FIPE.** Ela sempre vem de `analise fipe-candidatos` / `analise fipe-valor`, que consultam a tabela oficial; nunca de memória e nunca de um campo da página.

Faça para todo lote que você aprovar, na mesma execução da triagem, sem esperar o Rafael pedir: aprovado sem lance máximo não serve para decidir nada, e um bloco com **FIPE** `_pendente_` fica assim por semanas. Fora da triagem, faça quando ele pedir.

1. **FIPE:** `analise fipe-candidatos --marca <marca por extenso> --modelo "<termos>" --ano <ano de modelo>`. Termos: modelo e versão do título, sem "IMP", "I/", marca, ano ou códigos do leiloeiro (ex.: "NISSAN/KICKS S DRCT CVT" → `--marca Nissan --modelo "kicks s"`). Comece específico e vá tirando termos se não vier nada. Use o câmbio que você já sabe para eliminar versões. Ficou **uma** plausível: use-a. Ficaram **várias**: não escolha; anote as candidatas e não calcule custo (o Rafael escolhe).
2. **Custo:** `analise custo` com:
   - `--lance`: Lance atual; se vazio, o valor do Lance ao entrar; "Preço a confirmar" → não calcule e diga isso;
   - `--despesa`: Despesas admin., se houver (sem ela o padrão entra marcado);
   - `--patio`: o campo Pátio como está;
   - `--documento-uf`: a UF do documento (campo Documento ou página: "documento de SANTA CATARINA" → SC); sem pista, omita;
   - `--fipe`: o valor escolhido;
   - `--reparos-extra` e `--motivo-reparos`: só quando as observações citam avaria ou defeito, com estimativa conservadora e o motivo (ex.: 800, "pequenos amassados"). A reserva padrão já cobre o imprevisto comum.
3. **Gravar:** passe pela entrada padrão para `analise anotar-custo <n> --json -` o JSON `{"fipe": <saída do fipe-valor ou a candidata escolhida>, "custo": <saída do custo>}`; com várias candidatas, `{"fipe": null, "candidatas": <saída do fipe-candidatos>, "custo": null}`.

O `analise custo` devolve também a **folga** (lance máximo − lance), que o `anotar-custo` grava como
`- **Folga:**`. É a conta que decide o lance, e era a que o Rafael fazia de cabeça. Folga negativa sai marcada
`— LANCE ACIMA DO MÁXIMO`: o lote não fecha no lance de hoje.

**Quando o lote fecha pouco acima do nosso teto, não proponha baixar a margem.** A margem é o que paga o
trabalho, e um ponto dela quase nunca resolve: no lote 43, que fechou R$ 339 acima do teto, 10% → 9% ainda
perdia por R$ 69; só 8% fechava. Corrigir uma premissa que é chute declarado fecha o mesmo lote com a margem
intacta — `frete_por_km` está marcado "ESTIMATIVA" no `custos.yaml` e um orçamento real de guincho vale mais
que dois pontos de margem. Então, num caso desses, diga ao Rafael de quanto foi a diferença, qual premissa
pesou mais naquele lote (frete, revenda, reserva de reparos) e o que ele precisa medir para fechar. A
calibração por modelo está em `1OUTPUT/lotes-encerrados.md` ("Leitura rápida — 08/12/2026") e as contas em
`config/custos.yaml`. Mudar margem é decisão dele, não sugestão sua.

Com a versão da FIPE ainda indecisa, rode o `custo` duas vezes (a versão automática mais barata e a mais cara) e
passe os dois no `anotar-custo` como lista em `"custo"`: o total é o mesmo nos dois, e o % da FIPE, o lance máximo
e a folga saem como faixa, marcados `— versão suposta`. Assim o Rafael vê a ponta que o protege e a que o anima,
em vez de um número que finge certeza.

O `frete_maximo` do `custos.yaml` está em `100000`, isto é, **desligado de propósito**: o Rafael não quer triar por
frete, porque frete caro com lance muito baixo ainda pode compensar. Se ele baixar esse número, o frete acima dele
passa a sair marcado `— ACIMA DO FRETE MÁXIMO` e você cita no resumo — mas **não reprove por frete**, só marque.

A FIPE vem sempre da linha de comando, nunca de memória. A busca de versões custa uns 5 a 20 pedidos (menos com termos específicos, como "hb20 limited" em vez de "hb20"), e os pedidos ao site oficial são espaçados de 1 s: espere alguns segundos por busca. **Quando a FIPE está fora:** a FIPE não publica API, e o site oficial e a parallelum são o mesmo AJAX interno — quando ele responde `{"erro":"errointerno"}` as duas caem juntas (e a BrasilAPI junto). Não é falha do bot e não adianta repetir.

Nesse caso o comando usa sozinho o último mês guardado no cache e devolve `"cache_desatualizado": true`. O valor serve para decidir (a tabela varia ~1% ao mês), e o `anotar-custo` escreve no bloco de onde ele veio: `R$ 37.876 — ... (025174-7, outubro/2026, FIPE fora do ar: valor guardado)`. **Diga isso no resumo** e avise que vale reconferir quando a FIPE voltar.

Se vier `FIPE fora do ar e este veículo não está no cache`, aí não há valor nenhum: siga sem custo e deixe a **FIPE** como `_pendente_` para a próxima execução.

## Arquivar os encerrados

`analise arquivar` move os blocos **encerrados** para `lotes-encerrados.md`, com todos os dados — resultado, lance
de arremate, FIPE e % da FIPE. É o histórico que calibra o teto de cada alvo: preço de arremate repetido vale mais
que estimativa.

**Rode sempre, no fim de toda triagem, sem perguntar e sem `--lotes`:** todo encerrado sai da lista. Essa é a
última ação da execução, depois de gravar os vereditos e os custos — nunca antes, porque um lote que você acabou
de encerrar precisa ter o resultado e o % da FIPE no bloco para o arquivo servir de histórico.

A lista `lotes-a-monitorar.md` existe para o Rafael abrir no celular e ver **o que ele ainda pode arrematar**.
Carro vendido não é decisão, é histórico: misturado aos abertos, ele faz o Rafael rolar a tela por lotes que não
existem mais. O preço de arremate não se perde ao sair — ele fica em `lotes-encerrados.md` com resultado, lance de
arremate, FIPE e % da FIPE, que é exatamente o material que calibra o teto de cada alvo, e você o consulta de lá
quando precisar comparar (`analise lotes --raiz` lê a lista; o arquivo de encerrados é leitura direta).

Só não arquive quando o Rafael pedir para segurar um lote na lista. Aí use `--lotes` com o resto:
`--lotes 1-20`, `--lotes 1,6,9`, `--lotes 1-5,9`.

Lote que não está encerrado é **ignorado, não movido** (a triagem é quem decide veredito), e o comando não
renumera nada. Diga no resumo quantos foram arquivados e quais foram ignorados e por quê.

## Destacar um lote

`analise destacar <n>` põe `**MONITORAR**` logo abaixo do título do bloco; `--marca "<texto>"` usa outra palavra
(vira caixa alta) e `--remover` tira. A marca é do Rafael, não da triagem: serve para ele varrer a lista de
relance e achar o que quer acompanhar. Por isso ela **não** é veredito nem campo, não entra nos `campos` do
bloco e sobrevive a qualquer reescrita de campo.

Use quando ele pedir ("escreve monitorar no 45"). Não marque por conta própria: o veredito da triagem é o seu
canal para dizer o que acha do lote.

## Devolver um lote

`analise devolver <n>` quando o Rafael discordar de um descarte. O bloco volta para o fim da lista, sem a linha de descarte.

## Limites

Esta skill só lê e anota. Não dá lance, não faz login e não contorna proteção de site. Os critérios vivem em `config/veiculos-alvo.yaml` (bloco `padrao` e texto `triagem` de cada alvo) e os custos em `config/custos.yaml`: se o Rafael quiser mudar uma regra, aponte o arquivo em vez de aplicar a regra só nesta conversa.
