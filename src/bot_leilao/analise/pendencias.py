"""Pendências de triagem na lista de monitoramento (emenda de 2026-12-08, pedido do Rafael).

A lista `1OUTPUT/lotes-a-monitorar.md` já guarda a data do pregão de cada lote e já guarda o veredito da
triagem, mas ninguém juntava as duas coisas. Entre 17/11 e 08/12/2026 treze lotes com a versão automática dos
modelos-alvo — seis Fluence DYN20A, dois Sentra 20SL CVT, um Kicks SV CVT — venceram sem que a página de
nenhum deles fosse aberta. Não foi preço, câmbio nem sinistro: foi ninguém olhar. O digest só falava quando
achava lote novo, então num dia sem novidade a varredura varria 2.600 lotes e ficava calada.

Este módulo faz uma coisa só: lê a lista e diz quais lotes ainda esperam decisão e quando é o pregão deles.
Quem decide o que é urgente, e quem escreve a mensagem, é `bot_leilao.notificacao.cobranca`.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, tzinfo
from pathlib import Path

from bot_leilao.analise.lista import Bloco, ler_lista

# Estados que ainda esperam uma decisão do Rafael, do mais urgente para o menos.
# `aprovado` entra porque é o caso em que ele precisa agir, não só olhar: o lote passou na triagem e o pregão
# está chegando. `reprovado` e `encerrado` não entram — e nem aparecem na lista, que a triagem já esvaziou.
APROVADO = "aprovado"
SEM_TRIAGEM = "sem triagem"
A_CONFIRMAR = "a confirmar"
ORDEM_ESTADOS = (APROVADO, SEM_TRIAGEM, A_CONFIRMAR)

_PREGAO = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})(?:[^\d]+(\d{1,2}):(\d{2}))?")


@dataclass(frozen=True)
class LotePendente:
    """Um lote da lista que ainda espera decisão, com a data do pregão já interpretada."""

    numero: int
    titulo: str
    ano: str | None
    estado: str
    pregao_em: datetime
    leiloeiro_id: str
    link: str | None = None

    @property
    def prioridade(self) -> int:
        return ORDEM_ESTADOS.index(self.estado)


def _data_do_pregao(valor: str | None, fuso: tzinfo) -> datetime | None:
    """`09/12/2026 10:00` e `09/12/2026` valem; "a confirmar" e campo vazio não."""
    if not valor:
        return None
    achado = _PREGAO.search(valor)
    if achado is None:
        return None
    dia, mes, ano, hora, minuto = achado.groups()
    try:
        return datetime(int(ano), int(mes), int(dia), int(hora or 0), int(minuto or 0), tzinfo=fuso)
    except ValueError:      # 31/02, hora 25: o campo está escrito errado, não há o que cobrar
        return None


def _estado(triagem: str | None) -> str | None:
    """`None` quando o lote já tem veredito e não há o que decidir."""
    if not triagem:
        return SEM_TRIAGEM
    texto = triagem.strip().lower()
    if texto.startswith(APROVADO):
        return APROVADO
    if texto.startswith(("a confirmar", "a-confirmar")):
        return A_CONFIRMAR
    return None


class InventarioDePendencias:
    """Lê a lista de monitoramento e devolve os lotes que ainda esperam decisão, na ordem do pregão.

    Recebe a leitura por parâmetro (`ler`) em vez de chamar o arquivo direto: assim o teste injeta blocos
    prontos e este módulo não precisa saber onde a lista mora.
    """

    def __init__(self, caminho: Path, fuso: tzinfo,
                 ler: Callable[[Path], Sequence[Bloco]] = ler_lista) -> None:
        self._caminho = caminho
        self._fuso = fuso
        self._ler = ler

    def pendentes(self) -> list[LotePendente]:
        pendentes = [p for p in (self._pendente(b) for b in self._ler(self._caminho)) if p is not None]
        return sorted(pendentes, key=lambda p: (p.pregao_em, p.numero))

    def _pendente(self, bloco: Bloco) -> LotePendente | None:
        estado = _estado(bloco.campos.get("Triagem"))
        if estado is None:
            return None
        pregao = _data_do_pregao(bloco.campos.get("Pregão"), self._fuso)
        if pregao is None:      # sem data não há prazo a cobrar; o lote continua na lista como sempre
            return None
        return LotePendente(numero=bloco.numero, titulo=bloco.titulo, ano=bloco.ano, estado=estado,
                            pregao_em=pregao, leiloeiro_id=bloco.id.split(":")[0],
                            link=bloco.campos.get("Link") or None)
