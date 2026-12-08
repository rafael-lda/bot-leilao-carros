"""Cobrança de triagem no digest (emenda de 2026-12-08).

O caso real que originou a emenda: na varredura de 07/12/2026 às 08:00 o lote 88 (I/NISSAN SENTRA 20SL CVT,
automático, modelo-alvo) tinha pregão no dia seguinte às 10:00 e nenhuma triagem. Não havia lote novo naquele
dia, então o bot não mandou mensagem nenhuma e o lote venceu sem ninguém abrir a página.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from bot_leilao.analise.lista import Bloco
from bot_leilao.analise.pendencias import (
    A_CONFIRMAR,
    APROVADO,
    SEM_TRIAGEM,
    InventarioDePendencias,
    LotePendente,
)
from bot_leilao.notificacao.cobranca import CobrancaDeTriagem

SP = timezone(timedelta(hours=-3))
AGORA = datetime(2026, 12, 7, 8, 0, tzinfo=SP)
LISTA = Path("1OUTPUT/lotes-a-monitorar.md")   # nunca lido: a leitura entra por injeção


def _bloco(numero=88, titulo="I/NISSAN SENTRA 20SL CVT", ano="2016",
           identificador="freitas-leiloeiro:8219-121", **campos):
    base = {"Pregão": "08/12/2026 10:00", "Link": "https://exemplo/88"}
    base.update(campos)
    return Bloco(numero=numero, id=identificador, titulo=titulo, ano=ano, texto="", campos=base)


def _inventario(*blocos):
    return InventarioDePendencias(LISTA, SP, ler=lambda _caminho: list(blocos))


def _pendente(numero=88, estado=SEM_TRIAGEM, pregao=datetime(2026, 12, 8, 10, 0, tzinfo=SP), **campos):
    base = dict(titulo="I/NISSAN SENTRA 20SL CVT", ano="2016", leiloeiro_id="freitas-leiloeiro",
                link="https://exemplo/88")
    base.update(campos)
    return LotePendente(numero=numero, estado=estado, pregao_em=pregao, **base)


# ---------------------------------------------------------------- inventário

def test_lote_sem_linha_de_triagem_fica_pendente():
    (pendente,) = _inventario(_bloco()).pendentes()
    assert (pendente.numero, pendente.estado) == (88, SEM_TRIAGEM)
    assert pendente.pregao_em == datetime(2026, 12, 8, 10, 0, tzinfo=SP)
    assert pendente.leiloeiro_id == "freitas-leiloeiro"
    assert pendente.link == "https://exemplo/88"


@pytest.mark.parametrize("triagem, esperado", [
    ("a confirmar — câmbio (17/11/2026)", A_CONFIRMAR),
    ("a-confirmar — lance (17/11/2026)", A_CONFIRMAR),
    ("aprovado (17/11/2026)", APROVADO),
])
def test_triagem_sem_decisao_continua_pendente(triagem, esperado):
    """`a confirmar` espera informação e `aprovado` espera lance: os dois precisam do aviso."""
    (pendente,) = _inventario(_bloco(Triagem=triagem)).pendentes()
    assert pendente.estado == esperado


@pytest.mark.parametrize("triagem", [
    "reprovado — câmbio manual (17/11/2026)",
    "encerrado — vendido por R$ 22.000 (17/11/2026)",
])
def test_lote_com_veredito_nao_e_cobrado(triagem):
    assert _inventario(_bloco(Triagem=triagem)).pendentes() == []


def test_lote_sem_data_de_pregao_nao_e_cobrado():
    """Os 8 lotes da Copart em 'Aguardando classificação' não têm data: não há prazo a cobrar."""
    assert _inventario(_bloco(**{"Pregão": ""})).pendentes() == []
    assert _inventario(_bloco(**{"Pregão": "a confirmar"})).pendentes() == []


def test_data_impossivel_nao_derruba_a_leitura():
    assert _inventario(_bloco(**{"Pregão": "31/02/2026 10:00"})).pendentes() == []


def test_pregao_sem_hora_vale_como_meia_noite():
    (pendente,) = _inventario(_bloco(**{"Pregão": "08/12/2026"})).pendentes()
    assert pendente.pregao_em == datetime(2026, 12, 8, 0, 0, tzinfo=SP)


def test_pendentes_saem_na_ordem_do_pregao():
    blocos = (_bloco(numero=89, **{"Pregão": "09/12/2026 10:00"}),
              _bloco(numero=87, **{"Pregão": "07/12/2026 10:00"}),
              _bloco(numero=88, **{"Pregão": "08/12/2026 10:00"}))
    assert [p.numero for p in _inventario(*blocos).pendentes()] == [87, 88, 89]


# ---------------------------------------------------------------- cobrança

def test_sem_pendencia_nenhuma_mensagem():
    assert CobrancaDeTriagem().montar([], AGORA) is None


def test_pregao_fora_da_janela_nao_entra():
    longe = _pendente(pregao=datetime(2026, 12, 20, 10, 0, tzinfo=SP))
    assert CobrancaDeTriagem().montar([longe], AGORA) is None


def test_pregao_ja_vencido_nao_entra():
    """Lote vencido não tem o que cobrar; cobrar os 23 vencidos viraria ruído diário."""
    vencido = _pendente(pregao=datetime(2026, 12, 4, 10, 0, tzinfo=SP))
    assert CobrancaDeTriagem().montar([vencido], AGORA) is None


def test_o_caso_do_lote_88():
    """O que o Rafael teria recebido em 07/12/2026 às 08:00."""
    texto = CobrancaDeTriagem().montar([_pendente()], AGORA, {"freitas-leiloeiro": "Freitas Leiloeiro"})
    linhas = texto.split("\n")
    assert linhas[0] == "<b>⚠ 1 lote com pregão em até 48h e sem decisão</b>"
    assert "88. I/NISSAN SENTRA 20SL CVT — 2016" in linhas
    assert "   pregão 08/12 10:00 (em 26h) — Freitas Leiloeiro — sem triagem" in linhas
    assert "   https://exemplo/88" in linhas
    assert texto.endswith("Rode <b>/analisar-lotes</b> antes do pregão.")


def test_cabecalho_no_plural():
    itens = [_pendente(numero=88), _pendente(numero=89, pregao=datetime(2026, 12, 8, 14, 0, tzinfo=SP))]
    assert CobrancaDeTriagem().montar(itens, AGORA).startswith("<b>⚠ 2 lotes com pregão")


def test_aprovado_vem_primeiro_e_pede_lance():
    """Aprovado é o único caso em que falta ação, não informação: ele encabeça a lista."""
    itens = [_pendente(numero=84, estado=SEM_TRIAGEM, pregao=datetime(2026, 12, 7, 10, 0, tzinfo=SP)),
             _pendente(numero=88, estado=APROVADO, pregao=datetime(2026, 12, 8, 10, 0, tzinfo=SP))]
    texto = CobrancaDeTriagem().montar(itens, AGORA)
    assert texto.index("88.") < texto.index("84.")
    assert "APROVADO — dê o lance" in texto


def test_faltando_menos_de_uma_hora_conta_em_minutos():
    item = _pendente(pregao=datetime(2026, 12, 7, 8, 40, tzinfo=SP))
    assert "(em 40 min)" in CobrancaDeTriagem().montar([item], AGORA)


def test_leiloeiro_desconhecido_sai_pelo_id():
    """Milan está `ativo: false`: o nome não vem no mapa, e o id ainda identifica a origem."""
    item = _pendente(leiloeiro_id="milan-leiloes")
    assert "milan-leiloes" in CobrancaDeTriagem().montar([item], AGORA, {})


def test_titulo_e_link_sao_escapados():
    item = _pendente(titulo="Fiat <Uno> & Cia", link="https://exemplo/l?a=1&b=2")
    texto = CobrancaDeTriagem().montar([item], AGORA)
    assert "Fiat &lt;Uno&gt; &amp; Cia" in texto
    assert "https://exemplo/l?a=1&amp;b=2" in texto


def test_lista_longa_e_cortada_com_a_contagem_do_resto():
    itens = [_pendente(numero=n) for n in range(60, 74)]
    texto = CobrancaDeTriagem(limite_itens=10).montar(itens, AGORA)
    assert texto.count("pregão 08/12 10:00") == 10
    assert "… e mais 4 lotes na mesma janela." in texto


def test_janela_e_configuravel_e_aparece_no_cabecalho():
    item = _pendente(pregao=datetime(2026, 12, 7, 20, 0, tzinfo=SP))
    assert CobrancaDeTriagem(janela=timedelta(hours=24)).montar([item], AGORA).startswith(
        "<b>⚠ 1 lote com pregão em até 24h")
    assert CobrancaDeTriagem(janela=timedelta(hours=6)).montar([item], AGORA) is None
