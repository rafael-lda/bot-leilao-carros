"""Lista de monitoramento: leitura, triagem, descarte e devolução (feature 006; roadmap D-112; RF-03, RF-04)."""

from datetime import date

import pytest

from apoio import lista_de_teste
from bot_leilao.analise.lista import (ARQUIVO_ENCERRADOS, ErroLista, arquivar, devolver, ler_lista,
                                     numero_por_link, triar)

HOJE = date(2026, 10, 15)
LINK_3 = "https://www.claudiokussleiloes.com.br/lance/897/0/282622"


@pytest.fixture
def lista(raiz):
    return lista_de_teste(raiz)


def _blocos_por_numero(caminho):
    return {b.numero: b for b in ler_lista(caminho)}


def test_le_os_14_blocos_com_campos(lista):
    blocos = ler_lista(lista)
    assert [b.numero for b in blocos] == list(range(1, 15))
    kicks = blocos[0]
    assert kicks.id == "claudio-kuss-leiloes:282164"
    assert (kicks.titulo, kicks.ano) == ("NISSAN/KICKS S DRCT CVT", "2019")
    assert kicks.campos["Pátio"] == "Curitiba - PR"
    assert kicks.campos["Câmbio"] == ""
    assert kicks.campos["Alvo"].startswith("nissan-kicks-2018-2019")
    assert blocos[2].campos["Observações"].startswith("SINISTRADO")


def test_aprovado_ganha_a_linha_antes_do_link_e_o_resto_fica_igual(lista):
    antes = _blocos_por_numero(lista)
    triar(lista, 1, "aprovado", hoje=HOJE)
    depois = _blocos_por_numero(lista)
    linhas = depois[1].texto.splitlines()
    i = linhas.index("- **Triagem (15/10/2026):** aprovado")
    assert linhas[i + 1].startswith("- **Link:**")
    assert "<!-- lote: claudio-kuss-leiloes:282164 -->" in depois[1].texto
    assert all(depois[n].texto == antes[n].texto for n in range(2, 15))


def test_nova_triagem_substitui_a_anterior(lista):
    triar(lista, 5, "a-confirmar", falta="câmbio; lance", hoje=HOJE)
    triar(lista, 5, "aprovado", hoje=date(2026, 10, 20))
    texto = _blocos_por_numero(lista)[5].texto
    assert texto.count("**Triagem") == 1
    assert "- **Triagem (20/10/2026):** aprovado" in texto


def test_a_confirmar_diz_o_que_falta(lista):
    triar(lista, 5, "a-confirmar", falta="câmbio; lance", hoje=HOJE)
    assert "- **Triagem (15/10/2026):** a confirmar — câmbio; lance" in _blocos_por_numero(lista)[5].texto


def test_reprovado_vai_para_os_descartados_com_motivo_e_evidencia(lista):
    antes = _blocos_por_numero(lista)
    triar(lista, 2, "reprovado", motivo="câmbio manual", evidencia="título 'DYN 20M'", hoje=HOJE)

    depois = _blocos_por_numero(lista)
    assert 2 not in depois
    assert sorted(depois) == [1] + list(range(3, 15)), "os números dos outros não mudam"
    assert all(depois[n].texto == antes[n].texto for n in depois)

    descartados = (lista.parent / "lotes-descartados.md").read_text(encoding="utf-8")
    assert descartados.startswith("# Lotes descartados")
    assert "### 2. IMP RENAULT/FLUENCE DYN 20M — 2015" in descartados
    assert "<!-- lote: claudio-kuss-leiloes:282341 -->" in descartados
    assert "- **Descartado em 15/10/2026:** câmbio manual — título 'DYN 20M'" in descartados


def test_reprovado_exige_motivo_e_evidencia(lista):
    with pytest.raises(ErroLista, match="motivo"):
        triar(lista, 2, "reprovado", evidencia="x", hoje=HOJE)
    with pytest.raises(ErroLista, match="evid"):
        triar(lista, 2, "reprovado", motivo="x", hoje=HOJE)
    with pytest.raises(ErroLista, match="falta"):
        triar(lista, 2, "a-confirmar", hoje=HOJE)


def test_devolver_traz_o_bloco_de_volta_para_o_fim(lista):
    triar(lista, 2, "reprovado", motivo="câmbio manual", evidencia="título 'DYN 20M'", hoje=HOJE)
    devolver(lista, 2)
    blocos = ler_lista(lista)
    assert blocos[-1].numero == 2
    assert "Descartado em" not in blocos[-1].texto
    assert "### 2." not in (lista.parent / "lotes-descartados.md").read_text(encoding="utf-8")


def test_dois_descartes_acumulam_no_arquivo(lista):
    triar(lista, 2, "reprovado", motivo="câmbio manual", evidencia="título 'DYN 20M'", hoje=HOJE)
    triar(lista, 3, "reprovado", motivo="sinistro", evidencia="observação 'SINISTRADO'", hoje=HOJE)
    descartados = (lista.parent / "lotes-descartados.md").read_text(encoding="utf-8")
    assert descartados.index("### 2.") < descartados.index("### 3.")


@pytest.mark.parametrize("chamada", [
    lambda c: triar(c, 99, "aprovado", hoje=HOJE),
    lambda c: triar(c, 1, "talvez", hoje=HOJE),
    lambda c: devolver(c, 1),
])
def test_numero_inexistente_ou_veredito_invalido_e_erro(lista, chamada):
    original = lista.read_bytes()
    with pytest.raises(ErroLista):
        chamada(lista)
    assert lista.read_bytes() == original


def test_numero_pelo_link(lista):
    assert numero_por_link(lista, LINK_3) == 3
    with pytest.raises(ErroLista):
        numero_por_link(lista, "https://exemplo.com/lote/1")


def test_escrita_atomica_nao_deixa_temporario(lista):
    triar(lista, 1, "aprovado", hoje=HOJE)
    assert sorted(p.name for p in lista.parent.iterdir()) == ["lotes-a-monitorar.md"]


# --- Ajuste de 2026-10-15 (pedido do Rafael): anotar um campo do bloco -----------------------------------

from bot_leilao.analise.lista import (CAMPOS_ANOTAVEIS, anotar_campo, destacar,  # noqa: E402
                                     reaparicoes)


def test_anotar_campo_existente_substitui_o_valor(lista):
    antes = _blocos_por_numero(lista)
    anotar_campo(lista, 1, "Câmbio", "CVT (título \"S DRCT CVT\")")
    depois = _blocos_por_numero(lista)
    assert depois[1].campos["Câmbio"] == "CVT (título \"S DRCT CVT\")"
    assert depois[1].texto.count("**Câmbio:**") == 1
    assert all(depois[n].texto == antes[n].texto for n in range(2, 15))


def test_anotar_patio_substitui_a_uf_pela_cidade(lista):
    """A Vip põe só "PR" no card da busca; a cidade vem da página e é o que destrava o frete."""
    anotar_campo(lista, 1, "Pátio", "Colombo - PR")
    assert "- **Pátio:** Colombo - PR" in lista.read_text(encoding="utf-8")


def test_anotar_campo_novo_entra_antes_do_link(lista):
    anotar_campo(lista, 1, "Resultado do pregão", "13/10: último lance presencial; valor não divulgado pelo site")
    linhas = _blocos_por_numero(lista)[1].texto.splitlines()
    i = next(n for n, l in enumerate(linhas) if l.startswith("- **Resultado do pregão:**"))
    assert linhas[i + 1].startswith("- **Link:**")


def test_so_campos_conhecidos(lista):
    assert {"Câmbio", "Resultado do pregão", "Pátio"} <= set(CAMPOS_ANOTAVEIS)
    with pytest.raises(ErroLista, match="campo"):
        anotar_campo(lista, 1, "Link", "outro")
    with pytest.raises(ErroLista, match="valor"):
        anotar_campo(lista, 1, "Câmbio", "  ")


def test_campo_de_triagem_sai_sem_a_data_no_nome(lista):
    triar(lista, 1, "aprovado", hoje=HOJE)
    assert _blocos_por_numero(lista)[1].campos["Triagem"] == "aprovado (15/10/2026)"
    triar(lista, 2, "reprovado", motivo="câmbio manual", evidencia="título 'DYN 20M'", hoje=HOJE)
    (descartado,) = ler_lista(lista.parent / "lotes-descartados.md")
    assert descartado.campos["Descartado"] == "câmbio manual — título 'DYN 20M' (15/10/2026)"


def test_reconferencia_grava_lance_atual_e_pregao_e_retria(lista):
    """Emenda de 2026-10-15 (RF-14, D-121): o "a confirmar" é relido; lance e pregão entram no bloco e a triagem
    nova substitui a antiga."""
    triar(lista, 4, "a-confirmar", hoje=date(2026, 10, 15), falta="data e lance (aguardando classificação)")
    anotar_campo(lista, 4, "Lance atual", "R$ 21.000 (lido em 16/10/2026)")
    anotar_campo(lista, 4, "Pregão", "22/10/2026 10:00")
    triar(lista, 4, "a-confirmar", hoje=date(2026, 10, 16), falta="câmbio")
    bloco = _blocos_por_numero(lista)[4]
    assert bloco.campos["Lance atual"] == "R$ 21.000 (lido em 16/10/2026)"
    assert bloco.campos["Pregão"] == "22/10/2026 10:00"
    assert bloco.campos["Triagem"] == "a confirmar — câmbio (16/10/2026)"
    assert bloco.texto.count("**Triagem (") == 1
    assert bloco.texto.count("**Lance atual:**") == 1


def test_encerrado_fica_na_lista_com_o_resultado(lista):
    """Emenda de 2026-10-16 (D-124): pregão acabado não é "aprovado"; o lote fica como registro."""
    assert triar(lista, 1, "encerrado", hoje=date(2026, 10, 16), motivo="vendido em 13/10; valor não divulgado") == \
        "lotes-a-monitorar.md"
    assert _blocos_por_numero(lista)[1].campos["Triagem"] == "encerrado — vendido em 13/10; valor não divulgado (16/10/2026)"
    with pytest.raises(ErroLista, match="encerrado exige"):
        triar(lista, 2, "encerrado", hoje=date(2026, 10, 16))


# Marca do Rafael no topo do bloco: dele, não da triagem — por isso não é veredito nem campo.


def test_destacar_poe_a_marca_no_topo_do_bloco(lista):
    assert destacar(lista, 1) == "MONITORAR"
    texto = lista.read_text(encoding="utf-8")
    corpo = texto.split("### 1.", 1)[1]
    linhas = [l for l in corpo.splitlines() if l.strip()]
    assert linhas[1] == "**MONITORAR**", "a marca é a primeira linha depois do título"
    assert corpo.index("**MONITORAR**") < corpo.index("<!-- lote:"), "acima do comentário, fora dos campos"


def test_destacar_nao_entra_nos_campos_do_bloco(lista):
    from bot_leilao.analise.lista import ler_lista

    destacar(lista, 1)
    bloco = next(b for b in ler_lista(lista) if b.numero == 1)
    assert "MONITORAR" not in bloco.campos
    assert bloco.titulo and bloco.id, "título e id seguem legíveis"


def test_destacar_duas_vezes_nao_duplica_a_marca(lista):
    destacar(lista, 1)
    destacar(lista, 1, "comprar")
    texto = lista.read_text(encoding="utf-8")
    assert texto.count("**MONITORAR**") == 0
    assert texto.count("**COMPRAR**") == 1, "a marca é trocada, não empilhada; e vira caixa alta"


def test_destacar_remove_a_marca(lista):
    destacar(lista, 1)
    antes = lista.read_text(encoding="utf-8")
    assert destacar(lista, 1, None) is None
    assert "**MONITORAR**" not in lista.read_text(encoding="utf-8")
    assert len(lista.read_text(encoding="utf-8")) < len(antes)


def test_destacar_nao_mexe_nos_outros_blocos(lista):
    antes = lista.read_text(encoding="utf-8").split("\n---\n")
    destacar(lista, 1)
    depois = lista.read_text(encoding="utf-8").split("\n---\n")
    assert antes[2:] == depois[2:], "só o bloco marcado muda"


# Reaparição: carro que não vende volta em outro evento, com outro número e outro link. Só o cruzamento acha.

CABECALHO_REAP = "# Lotes a monitorar\n\nTeste.\n"


def _lista_reap(raiz, blocos):
    caminho = raiz / "1OUTPUT" / "lotes-a-monitorar.md"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(CABECALHO_REAP + "\n---\n" + "\n---\n".join(blocos), encoding="utf-8")
    return caminho


def _bloco_reap(numero, titulo, ano, **campos):
    linhas = [f"### {numero}. {titulo} — {ano}", "", f"<!-- lote: teste:{numero} -->", ""]
    linhas += [f"- **{c}:** {v}" for c, v in campos.items()]
    linhas.append("- **Link:** https://exemplo/%s" % numero)
    return "\n".join(linhas) + "\n"


def test_reaparicoes_acha_o_mesmo_carro_pela_km(raiz):
    caminho = _lista_reap(raiz, [
        _bloco_reap(1, "Renault Fluence Dyn20A", 2013, Km="179.768 km"),
        _bloco_reap(2, "I/RENAULT FLUENCE DYN20A", 2013, Km="179.768 km"),
        _bloco_reap(3, "Renault Fluence Dyn20A", 2013, Km="88.000 km"),
    ])
    grupos = reaparicoes(caminho)
    assert len(grupos) == 1
    assert grupos[0]["lotes"] == [1, 2] and grupos[0]["motivo"] == "mesma km"
    assert grupos[0]["modelo"] == "FLUENCE DYN20A", "prefixo de importado e marca saem do modelo"


def test_reaparicoes_acha_pelo_final_de_placa(raiz):
    caminho = _lista_reap(raiz, [
        _bloco_reap(1, "NISSAN/KICKS S CVT", 2018, Documento="Placa G\\_\\_-\\_\\_\\_5"),
        _bloco_reap(2, "NISSAN/KICKS S CVT", 2018, Documento="Placa G\\_\\_-\\_\\_\\_5"),
    ])
    grupos = reaparicoes(caminho)
    assert [g["lotes"] for g in grupos] == [[1, 2]]
    assert grupos[0]["motivo"] == "mesmo final de placa"


def test_reaparicoes_nao_junta_modelos_diferentes_com_a_mesma_mascara(raiz):
    """A máscara do leiloeiro repete entre carros diferentes: sem exigir modelo e ano, daria falso positivo."""
    caminho = _lista_reap(raiz, [
        _bloco_reap(1, "I/RENAULT FLUENCE DYN20A", 2014, Documento="Placa F\\_\\_-\\_\\_\\_2"),
        _bloco_reap(2, "NISSAN/VERSA 16SL CVT", 2019, Documento="Placa F\\_\\_-\\_\\_\\_2"),
        _bloco_reap(3, "I/RENAULT FLUENCE DYN20A", 2012, Documento="Placa F\\_\\_-\\_\\_\\_2"),
    ])
    assert reaparicoes(caminho) == [], "modelo igual com ano diferente, e ano igual com modelo diferente, não casam"


def test_reaparicoes_da_lista_real_acha_os_dois_fluence_repetidos(lista):
    """A lista de 2026-10-15 tem dois carros repetidos, e é de onde vem o exemplo da skill."""
    grupos = reaparicoes(lista)
    assert [g["lotes"] for g in grupos] == [[2, 14], [3, 13]]
    assert [g["marca"] for g in grupos] == ["O**-**35", "F**-**35"], "a placa não leva a vírgula do endereço"
    assert {g["motivo"] for g in grupos} == {"mesmo final de placa"}


def test_reaparicoes_nao_repete_o_grupo_quando_km_e_placa_casam(raiz):
    caminho = _lista_reap(raiz, [
        _bloco_reap(1, "NISSAN/KICKS S CVT", 2018, Km="60.000 km", Documento="Placa G\\_\\_-\\_\\_\\_5"),
        _bloco_reap(2, "NISSAN/KICKS S CVT", 2018, Km="60.000 km", Documento="Placa G\\_\\_-\\_\\_\\_5"),
    ])
    assert [g["lotes"] for g in reaparicoes(caminho)] == [[1, 2]], "um grupo por carro, não um por critério"


@pytest.mark.parametrize("campo, valor", [
    ("Km", "137.496 km (leiloeiro)"),
    ("Procedência", "recuperado de financiamento (comitente BV Financeira)"),
    ("Lance de arremate", "R$ 53.500 (73% da FIPE)"),
    ("Reaparição", "mesmo carro do lote 31, não vendeu em 23/10"),
])
def test_campos_novos_sao_anotaveis_e_entram_antes_do_link(lista, campo, valor):
    assert campo in CAMPOS_ANOTAVEIS
    anotar_campo(lista, 1, campo, valor)
    linhas = next(b for b in ler_lista(lista) if b.numero == 1).texto.splitlines()
    i = linhas.index(f"- **{campo}:** {valor}")
    assert linhas[i + 1].startswith("- **Link:**"), "campo novo entra logo antes do Link"


# Arquivar: o encerrado fica na lista servindo de referência de preço até o Rafael mandar guardar.


def _encerrar(caminho, *numeros):
    for n in numeros:
        triar(caminho, n, "encerrado", motivo=f"vendido por R$ {n}.000", hoje=HOJE)


def test_arquivar_move_so_os_encerrados(lista):
    _encerrar(lista, 2, 5)
    triar(lista, 7, "aprovado", hoje=HOJE)
    resultado = arquivar(lista)
    assert resultado["movidos"] == [2, 5] and resultado["destino"] == ARQUIVO_ENCERRADOS
    assert [b.numero for b in ler_lista(lista)] == [1, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14]
    guardados = ler_lista(lista.with_name(ARQUIVO_ENCERRADOS))
    assert [b.numero for b in guardados] == [2, 5], "o número do lote não muda ao ser arquivado"


def test_arquivar_guarda_o_bloco_inteiro_para_estudo(lista):
    _encerrar(lista, 3)
    arquivar(lista)
    bloco = ler_lista(lista.with_name(ARQUIVO_ENCERRADOS))[0]
    assert bloco.campos["Triagem"].startswith("encerrado"), "o resultado do pregão vai junto"
    assert bloco.campos["Observações"].startswith("SINISTRADO")
    assert bloco.id and bloco.campos["Link"], "id e link seguem, para achar o carro de novo"
    cabecalho = lista.with_name(ARQUIVO_ENCERRADOS).read_text(encoding="utf-8")
    assert "histórico" in cabecalho and "Nada aqui está disponível para lance" in cabecalho


def test_arquivar_com_faixa_move_so_os_pedidos(lista):
    _encerrar(lista, 2, 5, 9, 12)
    assert arquivar(lista, [1, 2, 3, 4, 5])["movidos"] == [2, 5]
    assert [b.numero for b in ler_lista(lista)] == [1, 3, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14]
    assert arquivar(lista, [9])["movidos"] == [9]
    assert [b.numero for b in ler_lista(lista.with_name(ARQUIVO_ENCERRADOS))] == [2, 5, 9]


def test_arquivar_ignora_o_que_nao_esta_encerrado_em_vez_de_mover(lista):
    _encerrar(lista, 2)
    resultado = arquivar(lista, [2, 4, 99])
    assert resultado["movidos"] == [2]
    assert resultado["ignorados"] == [{"numero": 4, "motivo": "não está encerrado"},
                                      {"numero": 99, "motivo": "não está na lista"}]
    assert 4 in [b.numero for b in ler_lista(lista)], "lote aberto não sai da lista por engano"


def test_arquivar_sem_encerrado_nao_cria_arquivo(lista):
    assert arquivar(lista)["movidos"] == []
    assert not lista.with_name(ARQUIVO_ENCERRADOS).exists()


def test_arquivar_nao_mexe_nos_blocos_que_ficam(lista):
    _encerrar(lista, 2)
    antes = {b.numero: b.texto for b in ler_lista(lista)}
    arquivar(lista)
    for bloco in ler_lista(lista):
        assert bloco.texto == antes[bloco.numero], "só o bloco arquivado sai; os outros ficam iguais"
