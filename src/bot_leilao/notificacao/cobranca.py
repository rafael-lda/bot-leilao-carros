"""Cobrança de triagem no digest (emenda de 2026-12-08, pedido do Rafael).

Até aqui o digest tinha uma regra só: "sem lote novo, nenhuma mensagem". Em 3 das 15 varreduras entre 04/11 e
07/12/2026 o bot varreu mais de 2.600 lotes, não achou nada novo e não disse nada — e o silêncio não
distinguia "nada novo" de "nada acontecendo". Nesse intervalo treze lotes automáticos dos modelos-alvo
venceram sem triagem.

Esta classe muda a condição de envio: o bot fala quando acha carro **ou** quando o Rafael está a ponto de
perder carro. Ela só decide urgência e escreve o texto; quem lê a lista é `bot_leilao.analise.pendencias`.

Modo HTML do Telegram, como o resto do pacote: só `<`, `>` e `&` precisam de escape.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta

from bot_leilao.analise.pendencias import APROVADO, LotePendente
from bot_leilao.notificacao.digest import escapar_html

JANELA_PADRAO = timedelta(hours=48)
LIMITE_ITENS = 10          # a janela de 48h raramente passa disso; o resto vai como contagem
CHAMADA = "Rode <b>/analisar-lotes</b> antes do pregão."
AVISO_APROVADO = "APROVADO — dê o lance"


def _quando(falta: timedelta) -> str:
    minutos = int(falta.total_seconds() // 60)
    if minutos < 60:
        return f"em {max(minutos, 0)} min"
    return f"em {minutos // 60}h"


class CobrancaDeTriagem:
    """Cobra a triagem dos lotes cujo pregão está perto e que ainda não têm decisão.

    `janela` é a antecedência que vale a pena cobrar: 48h é o prazo em que o Rafael ainda consegue abrir a
    página, calcular o custo e dar lance. Pregão já vencido não entra — não há o que fazer, e cobrar todos os
    vencidos viraria ruído diário.
    """

    def __init__(self, janela: timedelta = JANELA_PADRAO, limite_itens: int = LIMITE_ITENS) -> None:
        self._janela = janela
        self._limite = limite_itens

    def vencendo(self, pendentes: Sequence[LotePendente], agora: datetime) -> list[LotePendente]:
        limite = agora + self._janela
        dentro = [p for p in pendentes if agora <= p.pregao_em <= limite]
        return sorted(dentro, key=lambda p: (p.prioridade, p.pregao_em, p.numero))

    def montar(self, pendentes: Sequence[LotePendente], agora: datetime,
               nomes: Mapping[str, str] | None = None) -> str | None:
        """Mensagem pronta para o Telegram, ou `None` quando não há nada a cobrar."""
        itens = self.vencendo(pendentes, agora)
        if not itens:
            return None
        total = len(itens)
        cabecalho = (f"<b>⚠ {total} {'lote' if total == 1 else 'lotes'} com pregão em até "
                     f"{int(self._janela.total_seconds() // 3600)}h e sem decisão</b>")
        blocos = [self._texto_item(item, agora, nomes or {}) for item in itens[:self._limite]]
        if total > self._limite:
            restantes = total - self._limite
            blocos.append(f"… e mais {restantes} {'lote' if restantes == 1 else 'lotes'} na mesma janela.")
        return "\n\n".join([cabecalho, *blocos, CHAMADA])

    def _texto_item(self, item: LotePendente, agora: datetime, nomes: Mapping[str, str]) -> str:
        primeira = f"{item.numero}. {escapar_html(item.titulo)}" + (f" — {item.ano}" if item.ano else "")
        estado = AVISO_APROVADO if item.estado == APROVADO else item.estado
        partes = (f"pregão {item.pregao_em:%d/%m %H:%M} ({_quando(item.pregao_em - agora)})",
                  nomes.get(item.leiloeiro_id, item.leiloeiro_id), estado)
        linhas = [primeira, "   " + " — ".join(escapar_html(p) for p in partes if p)]
        if item.link:
            linhas.append(f"   {escapar_html(item.link)}")
        return "\n".join(linhas)
