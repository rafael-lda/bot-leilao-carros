"""A cobrança de triagem de ponta a ponta (emenda de 2026-12-08).

O que se prova aqui é a mudança de condição de envio: antes a varredura só falava quando achava lote novo.
Em 3 das 15 varreduras entre 04/11 e 07/12/2026 ela varreu mais de 2.600 lotes, não achou novidade e ficou
calada — e nesse silêncio treze lotes automáticos dos modelos-alvo venceram sem triagem.

O relógio do cenário é 05/10/2026 08:00 em São Paulo.
"""

import re

from apoio import escrever, pagina_vazia, pagina_vip

CABECALHO = "# Lotes a monitorar\n"
BLOCO = """
### 88. I/NISSAN SENTRA 20SL CVT — 2016

<!-- lote: freitas-leiloeiro:8219-121 -->

- **Lance ao entrar:** R$ 18.000
- **Pregão:** {pregao}
- **Pátio:** Londrina - PR{triagem}
- **Link:** https://www.freitasleiloeiro.com.br/Leiloes/LoteDetalhes?leilaoId=8219&loteNumero=121
"""


def _lista(raiz, pregao="06/10/2026 10:00", triagem=None):
    linha = f"\n- **Triagem (04/10/2026):** {triagem}" if triagem else ""
    bloco = BLOCO.format(pregao=pregao, triagem=linha)
    return escrever(raiz / "1OUTPUT" / "lotes-a-monitorar.md", CABECALHO + "\n---\n" + bloco)


def test_sem_lote_novo_a_cobranca_e_a_unica_mensagem(cenario):
    """O caso do lote 88: pregão em 26h, nenhuma triagem, nenhum lote novo na varredura."""
    _lista(cenario.raiz)
    cenario.vip = pagina_vazia()

    resultado = cenario.varrer()

    assert resultado.veredito == "sucesso"
    (mensagem,) = cenario.mensagens
    assert mensagem.startswith("<b>⚠ 1 lote com pregão em até 48h e sem decisão</b>")
    assert "88. I/NISSAN SENTRA 20SL CVT — 2016" in mensagem
    # O cenário só tem o Vip em `leiloeiros.yaml`, então o nome do Freitas não está no mapa e sai o id —
    # é o que acontece de verdade com um leiloeiro `ativo: false`, como o Milan. A antecedência exata depende
    # de quanto a varredura simulada levou; quem fixa o formato dela é `test_cobranca_triagem`.
    assert re.search(r"pregão 06/10 10:00 \(em \d+h\) — freitas-leiloeiro — sem triagem", mensagem)
    assert "Rode <b>/analisar-lotes</b> antes do pregão." in mensagem
    assert cenario.execucoes()[-1]["digest_enviado"] == 0, \
        "não havia lote novo a confirmar: a coluna continua valendo só para o digest"


def test_com_lote_novo_o_digest_vem_primeiro_e_a_cobranca_depois(cenario):
    cenario.vip = pagina_vazia()
    cenario.varrer()                      # semeia a busca
    _lista(cenario.raiz)
    cenario.vip = pagina_vip(titulo="VERSA 1.6 SV - 2017/2018", valor_atual="R$ 41.900,00")

    resultado = cenario.varrer()

    assert resultado.veredito == "sucesso"
    digest, cobranca = cenario.mensagens
    assert "1 lote novo" in digest
    assert cobranca.startswith("<b>⚠ 1 lote")
    assert cenario.notificados() == ["vip-leiloes:400001"], "o lote novo continua sendo confirmado"
    assert cenario.execucoes()[-1]["digest_enviado"] == 1


def test_lote_ja_decidido_nao_gera_mensagem(cenario):
    _lista(cenario.raiz, triagem="reprovado — câmbio manual (título 'MT')")
    cenario.vip = pagina_vazia()

    cenario.varrer()

    assert cenario.mensagens == []


def test_pregao_distante_nao_gera_mensagem(cenario):
    _lista(cenario.raiz, pregao="30/10/2026 10:00")
    cenario.vip = pagina_vazia()

    cenario.varrer()

    assert cenario.mensagens == []


def test_lista_ausente_nao_derruba_a_varredura(cenario):
    """A varredura roda em máquina sem `1OUTPUT/` ainda: cobrar triagem é conveniência, não requisito."""
    cenario.vip = pagina_vazia()

    resultado = cenario.varrer()

    assert resultado.veredito == "sucesso"
    assert resultado.cobranca is None
    assert cenario.mensagens == []


def test_dry_run_mostra_a_cobranca_sem_enviar(cenario):
    _lista(cenario.raiz)
    cenario.vip = pagina_vazia()

    resultado = cenario.varrer(dry_run=True)

    assert cenario.mensagens == []
    assert resultado.cobranca is not None
    assert "88. I/NISSAN SENTRA 20SL CVT — 2016" in resultado.cobranca
