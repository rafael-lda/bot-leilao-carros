# Resultado do pregão, por leiloeiro

O que cada site mostra depois que o pregão acaba e o que `analise pagina` devolve em `campos.resultado`. Investigado em 2026-10-15 com lotes reais; corrigido em 2026-12-08 com o que a prática mostrou (ver "Correções de 2026-12-08" no fim). Quando um site mostrar algo diferente, conte ao Rafael e proponha atualizar este arquivo (e, se for o caso, o código em `src/bot_leilao/analise/pagina.py`).

Em nenhum caso grave o apelido de quem deu lance: Kuss, Freitas e Milan o mostram, e a leitura já o descarta.

| Leiloeiro | O que o site mostra depois do pregão | `campos.resultado` | Valor final? |
|-----------|--------------------------------------|--------------------|--------------|
| Claudio Kuss | O lote continua no evento; o histórico de lances traz a situação final e o valor do último lance | `condicional; último lance R$ 22.000`, `vendido; último lance R$ 19.000` ou `sem lance` | **Sim, o último lance.** Vem de `json_lance_historico.php` com `loteado=S` |
| Copart | O lote some da busca pública logo depois do leilão. A página de detalhe é barrada pelo Imperva | `saiu da busca pública da Copart (...); resultado não divulgado sem login` | Não |
| Vip | O anúncio continua no ar com a situação final (ex.: "Condicional negada", "Sem ofertas") e o último lance | `condicional negada; último lance R$ 13.000` | Sim, o último lance (a venda pode estar condicional ou negada) |
| Freitas | Status do lote ("VENDIDO", "SEM LICITANTES") e o maior lance, nas mesmas chamadas públicas que a página faz — **enquanto o leilão estiver no ar** | `vendido; maior lance R$ 43.500` ou `sem licitantes; sem lance` | Sim, o maior lance. Perde-se se o leilão for removido (ver abaixo) |
| Milan | Etiqueta de estado ("VENDIDO", "CONDICIONAL"); o lance vira "R$ ---" | `vendido; valor não divulgado pelo site` | Não (antes do fim mostra o lance; depois esconde) |

## Como ler

- **Condicional** (Kuss, Vip, Milan): o lance não atingiu o mínimo do vendedor; a venda depende da aprovação dele. "Condicional negada" quer dizer que o vendedor recusou. Condicional **não é** lote disponível: o pregão acabou.
- **Sem lance / sem licitantes:** ninguém deu lance. É comum o carro voltar em outro evento (ver reaparições na skill).
- **Sem ofertas** (Vip): houve lance, mas nenhum cobriu o mínimo do vendedor. O valor que aparece é o maior lance recebido, e costuma ser muito abaixo da FIPE — o lote 50 fechou em R$ 14.600, 26% da FIPE. Trate como pregão encerrado, com valor.
- **Data:** a página do Vip depois do pregão não mostra a data do leilão (verificado em 2026-10-16). Use o campo Pregão do bloco; se estiver vazio, escreva "data não informada pelo site (lido em DD/MM/AAAA)".
- **Texto escondido no Vip:** o texto da página traz "(Direito de Preferência)", "Vencendo!" e "Vencedor!" de elementos escondidos (modelos que o site só mostra em certos casos). Não são o resultado: o que vale é `campos.resultado`.
- **Depois de anotar:** o lote vira `encerrado — <resultado>` e, no fim da triagem, o `analise arquivar` o move para `lotes-encerrados.md` (emenda de 2026-11-08). Ele sai da lista: `lotes-a-monitorar.md` mostra só o que ainda pode ser arrematado. Quem reprova antes disso manda o lote para `lotes-descartados.md`.
- **Antes do fim:** enquanto o lote recebe lance, não vem `resultado`; vem `lance_corrente`, que vai para **Lance atual** na reconferência.
- **Valor do último lance × FIPE:** quando o site dá o valor (Kuss, Vip, Freitas), mostre no resumo o % da FIPE do lote, se o bloco tiver FIPE. É o dado que o Rafael usa para avaliar a viabilidade.

## O `http_500` do Freitas é por leilão, não por lote

Quando a página de um lote do Freitas devolve `http_500`, **não** quer dizer "tarde demais para este lote": quer dizer que o **leilão inteiro** saiu do ar. O Freitas remove o leilão (`leilaoId`) alguns dias depois do pregão, e aí todos os lotes dele morrem juntos, independentemente da data de cada um.

Medido em 17/11/2026: os leilões 8149 e 8168 tinham sido removidos (levando os lotes 46 e 49), enquanto 8169, 8178 e 8179 continuavam respondendo normalmente — inclusive o lote 53, cujo pregão foi **antes** do lote 46.

O que fazer:

- `http_500` num lote do Freitas → grave `_não divulgado pelo site_` e siga; não é falha sua nem do bot.
- Não tente de novo mais tarde: leilão removido não volta.
- Os outros lotes do **mesmo** `leilaoId` vão falhar igual. Não gaste leitura com eles; lotes de outros leilões continuam valendo a tentativa.
- O `leilaoId` está no link: `.../LoteDetalhes?leilaoId=8219&loteNumero=121`.

Consequência prática: resultado do Freitas tem prazo. Lote do Freitas com pregão passado é o primeiro a ler na triagem, antes que o leilão saia do ar e o preço de arremate se perca de vez.

## Correções de 2026-12-08

O que este arquivo dizia errado, e por quê importa (a skill decide com base nele):

1. **Kuss, "valor final? Não".** Era verdade até 2026-11-06, quando a leitura usava `json_edital.php` com `op=T` e o valor vinha vazio em 7 dos 9 lotes. O código passou a usar `json_lance_historico.php` com `loteado=S` e **o valor vem**. Provas na própria `lotes-encerrados.md`: lotes 43 (R$ 22.000), 48 (R$ 19.000), 50 (R$ 14.600) e 54 (R$ 22.000), todos do Kuss, todos com valor. O item de backlog "captura do último lance perto do fim", que esta tabela citava, não é mais necessário.
2. **`http_500` do Freitas.** Era tratado como lote velho; é leilão removido. Seção acima.
3. **Situação "sem ofertas" do Vip.** Não estava prevista. Apareceu no lote 50.
4. **"O lote vira encerrado (fica na lista)".** Deixou de ser verdade na emenda de 2026-11-08, quando o arquivamento passou a ser automático no fim de toda triagem.

## Evidências

- Kuss: evento 897 (13/10/2026), 179 lances presenciais, 163 online, 4 sem lance, nenhum valor — pelo endpoint antigo. Pelo novo (`json_lance_historico.php`, `loteado=S`), lotes 43, 48, 50 e 54 com valor em 17/11/2026.
- Copart: lote 1141180 com `total 0` na busca depois do leilão.
- Vip: anúncio 310800 (`tests/fixtures/analise/vip_anuncio_310800.html`).
- Freitas: 8103/3 vendido por R$ 43.500 e 8103/124 sem licitantes (pregão de 14/10/2026; `tests/fixtures/analise/freitas_8103_3_*`). Remoção por leilão: 8149 e 8168 fora do ar em 17/11/2026, com 8169, 8178 e 8179 no ar no mesmo dia.
