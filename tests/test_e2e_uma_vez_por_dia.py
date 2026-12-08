"""`--uma-vez-por-dia` (emenda de 2026-12-08).

A tarefa do Windows roda seg/qua/sex às 08:00 com `StartWhenAvailable`, mas o Agendador guarda **uma**
execução atrasada e a descarta quando o gatilho seguinte chega primeiro. Foi assim que 13/11 e 27/11/2026, as
duas sextas, se perderam: PC desligado às 08:00, e na segunda às 08:00 o gatilho normal disparou no lugar.

A correção é dar à tarefa um gatilho de inicialização além do de horário. Para isso a varredura precisa ser
idempotente no dia, senão todo boot vira uma varredura nova nos sites dos leiloeiros.
"""

from apoio import pagina_vazia, pagina_vip


def test_segunda_varredura_do_dia_sai_sem_varrer(cenario):
    cenario.vip = pagina_vip()
    cenario.varrer()
    chamadas = len(cenario.chamadas)

    resultado = cenario.varrer(uma_vez_por_dia=True)

    assert (resultado.veredito, resultado.motivo) == ("recusada", "ja_varreu_hoje")
    assert resultado.codigo_saida == 0, "já ter varrido não é erro: a tarefa do Windows não deve acusar falha"
    assert len(cenario.chamadas) == chamadas, "nenhuma requisição nova aos leiloeiros"


def test_sem_a_opcao_a_segunda_varredura_roda(cenario):
    """Varredura à mão continua varrendo quando o Rafael pede, tenha havido outra hoje ou não."""
    cenario.vip = pagina_vip()
    cenario.varrer()
    chamadas = len(cenario.chamadas)

    assert cenario.varrer().veredito == "sucesso"
    assert len(cenario.chamadas) > chamadas


def test_no_dia_seguinte_volta_a_varrer(cenario):
    cenario.vip = pagina_vip()
    cenario.varrer()
    cenario.agora.avancar(days=1)

    assert cenario.varrer(uma_vez_por_dia=True).veredito == "sucesso"


def test_dia_que_falhou_merece_segunda_tentativa(cenario):
    """O 18/11/2026 falhou com `nenhuma_busca_coletada`: o boot seguinte precisa poder tentar de novo."""
    cenario.vip = 500
    assert cenario.varrer().veredito == "falha"

    cenario.vip = pagina_vazia()
    assert cenario.varrer(uma_vez_por_dia=True).veredito == "sucesso"


def test_dry_run_nao_conta_como_varredura_do_dia(cenario):
    cenario.vip = pagina_vip()
    cenario.varrer(dry_run=True)

    assert cenario.varrer(uma_vez_por_dia=True).veredito == "sucesso"


def test_a_dispensa_fica_registrada_no_banco(cenario):
    cenario.vip = pagina_vip()
    cenario.varrer()
    cenario.varrer(uma_vez_por_dia=True)

    dispensa = cenario.execucoes()[-1]
    assert (dispensa["veredito"], dispensa["motivo"]) == ("recusada", "ja_varreu_hoje")
    assert dispensa["finalizado_em"] is not None, "a execução já nasce fechada, como a recusa por trava"
