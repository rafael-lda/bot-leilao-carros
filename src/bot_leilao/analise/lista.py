"""Lista de monitoramento: leitura e escrita por bloco (feature 006; roadmap D-112, D-117; interfaces/cli-analise.md).

Formato (emenda E002 da 003): cabeçalho, depois blocos separados por linhas `---`, cada um com `### N. TÍTULO — ANO`,
o comentário `<!-- lote: id -->` e as linhas `- **Campo:** valor`. Só o bloco alterado muda; os outros ficam
byte a byte iguais. Toda escrita é atômica (arquivo temporário + rename).
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

SEPARADOR = "\n---\n"
ARQUIVO_DESCARTADOS = "lotes-descartados.md"
ARQUIVO_ENCERRADOS = "lotes-encerrados.md"
CABECALHO_DESCARTADOS = (
    "# Lotes descartados\n\n"
    "Lotes tirados de `lotes-a-monitorar.md` pela triagem (skill `analisar-lotes`), com o motivo e a evidência.\n"
    "Para devolver um lote à lista: `python -m bot_leilao analise devolver <número>`, ou peça ao agente.\n"
)
CABECALHO_ENCERRADOS = (
    "# Lotes encerrados\n\n"
    "Pregões que já aconteceram, tirados de `lotes-a-monitorar.md` por "
    "`python -m bot_leilao analise arquivar`.\n"
    "Ficam aqui com todos os dados (resultado, FIPE, % da FIPE) para estudar preço de arremate: é o "
    "histórico\nque calibra o teto de cada alvo. Nada aqui está disponível para lance.\n"
)
# "encerrado" (emenda de 2026-10-16, D-124): o pregão acabou; o lote fica na lista como registro, com o resultado.
VEREDITOS = ("aprovado", "a-confirmar", "reprovado", "encerrado")
# Ajuste de 2026-10-15: campos que a skill pode gravar fora da triagem e do custo. Emenda do mesmo dia (RF-14, D-121):
# na reconferência dos "a confirmar", o lance e a data do pregão lidos no site.
# Emenda de 2026-11-07 (pedido do Rafael): a skill passa a buscar no site todo campo que falta e a gravar de
# onde o dado veio. `Km` e `Procedência` (financiamento, sinistro, média/grande monta) decidem critério;
# `Lance de arremate` guarda o valor final do pregão; `Reaparição` liga o lote ao carro que já não vendeu.
CAMPOS_ANOTAVEIS = ("Câmbio", "Resultado do pregão", "Lance atual", "Pregão", "Pátio", "Km",
                    "Procedência", "Lance de arremate", "Reaparição")
_TITULO = re.compile(r"^### (\d+)\. (.*?)(?: — (\S+))?\s*$", re.M)
_ID = re.compile(r"<!-- lote: (.+?) -->")
_CAMPO = re.compile(r"^- \*\*(.+?):\*\* ?(.*)$", re.M)
_REAIS = re.compile(r"R\$ ([\d.]+)")
_DATADO = re.compile(r"^(Triagem|Descartado)(?: em| \()\s*([\d/]+)\)?$")
# Marca do Rafael no topo do bloco (`**MONITORAR**`): linha inteira, em negrito e caixa alta.
_MARCA = re.compile(r"^\*\*[A-ZÁÂÃÀÉÊÍÓÔÕÚÇ0-9 ]+\*\*\s*$")


class ErroLista(Exception):
    """Lista ausente, número inexistente ou pedido inválido: nada é escrito."""


@dataclass
class Bloco:
    numero: int
    id: str
    titulo: str
    ano: str | None
    texto: str
    campos: dict[str, str] = field(default_factory=dict)


def _bloco(texto: str) -> Bloco | None:
    titulo = _TITULO.search(texto)
    if titulo is None:
        return None
    identificador = _ID.search(texto)
    campos = {}
    for m in _CAMPO.finditer(texto):
        nome, valor = m.group(1), m.group(2).strip()
        datado = _DATADO.match(nome)   # "Triagem (15/10/2026)" e "Descartado em 15/10/2026": a data vai para o valor
        if datado:
            nome, valor = datado.group(1), f"{valor} ({datado.group(2)})"
        campos[nome] = valor
    return Bloco(numero=int(titulo.group(1)), id=identificador.group(1) if identificador else "",
                 titulo=titulo.group(2).strip(), ano=titulo.group(3), texto=texto, campos=campos)


def _partes(caminho: Path) -> tuple[str, list[str]]:
    if not caminho.exists():
        raise ErroLista(f"lista não encontrada: {caminho}")
    partes = caminho.read_text(encoding="utf-8").split(SEPARADOR)
    return partes[0], partes[1:]


def _gravar(caminho: Path, cabecalho: str, blocos: list[str]) -> None:
    temporario = caminho.with_name(f".{caminho.name}.tmp")
    temporario.write_text(SEPARADOR.join([cabecalho, *blocos]), encoding="utf-8", newline="\n")
    os.replace(temporario, caminho)


def ler_lista(caminho: Path) -> list[Bloco]:
    _, blocos = _partes(caminho)
    return [b for b in (_bloco(t) for t in blocos) if b is not None]


def _indice(blocos: list[str], numero: int, caminho: Path) -> int:
    for i, texto in enumerate(blocos):
        bloco = _bloco(texto)
        if bloco is not None and bloco.numero == numero:
            return i
    raise ErroLista(f"o lote {numero} não está em {caminho.name}")


def numero_por_link(caminho: Path, link: str) -> int:
    for bloco in ler_lista(caminho):
        if bloco.campos.get("Link", "").strip() == link.strip():
            return bloco.numero
    raise ErroLista(f"nenhum lote de {caminho.name} tem o link {link}")


def _sem_linhas(texto: str, prefixo: str) -> str:
    return "".join(l for l in texto.splitlines(keepends=True) if not l.startswith(prefixo))


def _inserir_antes_do_link(texto: str, linha: str) -> str:
    linhas = texto.splitlines(keepends=True)
    for i, atual in enumerate(linhas):
        if atual.startswith("- **Link:**"):
            return "".join(linhas[:i] + [linha + "\n"] + linhas[i:])
    return texto.rstrip("\n") + "\n" + linha + "\n"


def triar(caminho: Path, numero: int, veredito: str, *, hoje: date, motivo: str | None = None,
          evidencia: str | None = None, falta: str | None = None) -> str:
    """Escreve o veredito no bloco; o reprovado vai para `lotes-descartados.md`. Devolve o arquivo de destino."""
    if veredito not in VEREDITOS:
        raise ErroLista(f"veredito '{veredito}' inválido; aceitos: {', '.join(VEREDITOS)}")
    if veredito == "reprovado" and not (motivo or "").strip():
        raise ErroLista("reprovado exige --motivo")
    if veredito == "reprovado" and not (evidencia or "").strip():
        raise ErroLista("reprovado exige --evidencia (trecho do título, observação ou página)")
    if veredito == "a-confirmar" and not (falta or "").strip():
        raise ErroLista("a confirmar exige --falta (o que falta para decidir)")
    if veredito == "encerrado" and not (motivo or "").strip():
        raise ErroLista("encerrado exige --motivo (o resultado do pregão, ex.: 'vendido em 14/10 por R$ 43.500')")
    cabecalho, blocos = _partes(caminho)
    i = _indice(blocos, numero, caminho)
    data = f"{hoje:%d/%m/%Y}"
    texto = _sem_linhas(blocos[i], "- **Triagem (")
    if veredito == "reprovado":
        descartado = _inserir_antes_do_link(texto, f"- **Descartado em {data}:** {motivo.strip()} — {evidencia.strip()}")
        destino = caminho.with_name(ARQUIVO_DESCARTADOS)
        cab_d, blocos_d = _partes(destino) if destino.exists() else (CABECALHO_DESCARTADOS, [])
        _gravar(destino, cab_d, [*blocos_d, descartado])
        _gravar(caminho, cabecalho, blocos[:i] + blocos[i + 1:])
        return ARQUIVO_DESCARTADOS
    linha = {"aprovado": f"- **Triagem ({data}):** aprovado",
             "a-confirmar": f"- **Triagem ({data}):** a confirmar — {(falta or '').strip()}",
             "encerrado": f"- **Triagem ({data}):** encerrado — {(motivo or '').strip()}"}[veredito]
    blocos[i] = _inserir_antes_do_link(texto, linha)
    _gravar(caminho, cabecalho, blocos)
    return caminho.name


def devolver(caminho: Path, numero: int) -> None:
    """Traz o bloco de `lotes-descartados.md` de volta para o fim da lista, sem a linha de descarte."""
    origem = caminho.with_name(ARQUIVO_DESCARTADOS)
    if not origem.exists():
        raise ErroLista(f"não há {ARQUIVO_DESCARTADOS} para devolver o lote {numero}")
    cab_d, blocos_d = _partes(origem)
    i = _indice(blocos_d, numero, origem)
    cabecalho, blocos = _partes(caminho)
    _gravar(caminho, cabecalho, [*blocos, _sem_linhas(blocos_d[i], "- **Descartado em ")])
    _gravar(origem, cab_d, blocos_d[:i] + blocos_d[i + 1:])


def arquivar(caminho: Path, numeros: list[int] | None = None) -> dict:
    """Move os blocos **encerrados** para `lotes-encerrados.md`, com todos os dados.

    Emenda de 2026-11-08 (pedido do Rafael): a skill arquiva no fim de toda triagem, sem esperar comando. A lista
    `lotes-a-monitorar.md` mostra só o que ainda pode ser arrematado; o preço de arremate não se perde, fica aqui
    com resultado, FIPE e % da FIPE. `numeros=None` arquiva todos os encerrados; com a lista, só os pedidos — é
    assim que um encerrado fica na lista quando o Rafael pede para segurá-lo. Um lote que não está encerrado é
    ignorado, não movido: a triagem é quem decide o veredito.

    Devolve {"movidos": [...], "ignorados": [{"numero": n, "motivo": ...}]}; não renumera nada.
    """
    cabecalho, blocos = _partes(caminho)
    pedidos = None if numeros is None else list(dict.fromkeys(numeros))
    movidos, ignorados, restantes, arquivados = [], [], [], []
    numeros_na_lista = set()
    for texto in blocos:
        bloco = _bloco(texto)
        if bloco is None:
            restantes.append(texto)
            continue
        numeros_na_lista.add(bloco.numero)
        encerrado = (bloco.campos.get("Triagem") or "").strip().startswith("encerrado")
        pedido = pedidos is None or bloco.numero in pedidos
        if pedido and encerrado:
            arquivados.append(texto)
            movidos.append(bloco.numero)
        else:
            if pedido and pedidos is not None:
                ignorados.append({"numero": bloco.numero, "motivo": "não está encerrado"})
            restantes.append(texto)
    for numero in pedidos or []:
        if numero not in numeros_na_lista:
            ignorados.append({"numero": numero, "motivo": "não está na lista"})
    if arquivados:
        destino = caminho.with_name(ARQUIVO_ENCERRADOS)
        cab_e, blocos_e = _partes(destino) if destino.exists() else (CABECALHO_ENCERRADOS, [])
        _gravar(destino, cab_e, [*blocos_e, *arquivados])
        _gravar(caminho, cabecalho, restantes)
    return {"movidos": movidos, "ignorados": sorted(ignorados, key=lambda i: i["numero"]),
            "destino": ARQUIVO_ENCERRADOS}


def anotar_campo(caminho: Path, numero: int, campo: str, valor: str) -> None:
    """Grava um campo do bloco (câmbio deduzido, resultado do pregão, lance atual, pregão, pátio): substitui a
    linha se ela existe, senão a insere antes de `- **Link:**`.

    `Pátio` é anotável porque vários leiloeiros põem só a UF no card da busca e o endereço completo na
    página do lote: sem a cidade não há distância, e sem distância o frete fica fora do custo."""
    if campo not in CAMPOS_ANOTAVEIS:
        raise ErroLista(f"campo '{campo}' não pode ser anotado; aceitos: {', '.join(CAMPOS_ANOTAVEIS)}")
    if not (valor or "").strip():
        raise ErroLista("o valor do campo não pode ser vazio")
    cabecalho, blocos = _partes(caminho)
    i = _indice(blocos, numero, caminho)
    if campo in (_bloco(blocos[i]).campos or {}):
        blocos[i] = _trocar_campo(blocos[i], campo, valor.strip())
    else:
        blocos[i] = _inserir_antes_do_link(blocos[i], f"- **{campo}:** {valor.strip()}")
    _gravar(caminho, cabecalho, blocos)


# Marcas escritas pelos leiloeiros antes do modelo ("NISSAN/KICKS", "I/RENAULT FLUENCE", "IMP NISSAN/SENTRA").
_MARCAS_NO_TITULO = ("NISSAN", "RENAULT", "HYUNDAI", "CHEVROLET", "FIAT", "VOLKSWAGEN", "VW", "FORD", "TOYOTA",
                     "HONDA", "JEEP", "PEUGEOT", "CITROEN", "MITSUBISHI", "KIA", "CAOA", "CHERY")
_SEM_ACENTO = str.maketrans("ÁÂÃÀÉÊÍÓÔÕÚÜÇ", "AAAAEEIOOOUUC")


def _modelo(titulo: str) -> str:
    """Modelo e versão comparáveis entre leiloeiros: "I/RENAULT FLUENCE DYN20A" e "Renault Fluence Dyn20A" viram
    "FLUENCE DYN20A".

    Cada leiloeiro escreve o mesmo carro de um jeito: prefixo de importado, marca junto do modelo, caixa e
    pontuação diferentes. Sem igualar isso não há como notar que dois lotes são o mesmo carro.
    """
    texto = (titulo or "").upper().translate(_SEM_ACENTO)
    texto = re.sub(r"\bANO \d{4}/\d{4}\b|\bIMP\b|\bI/", " ", texto)
    for marca in _MARCAS_NO_TITULO:
        texto = re.sub(r"\b" + marca + r"\b", " ", texto)
    return " ".join(re.sub(r"[^A-Z0-9]+", " ", texto).split())


def _placa(campos: dict) -> str | None:
    """Final de placa mascarado do campo Documento ("Placa G\\_\\_-\\_\\_\\_5" → "G_ _-_ _ _5" sem os escapes)."""
    achado = re.search(r"Placa\s+([^\s,;]+)", campos.get("Documento") or "")
    return achado.group(1).replace("\\", "") if achado else None


def _km(campos: dict) -> int | None:
    achado = re.search(r"([\d.]+)\s*km", campos.get("Km") or "", re.IGNORECASE)
    return int(achado.group(1).replace(".", "")) if achado else None


def reaparicoes(caminho: Path) -> list[dict]:
    """Grupos de lotes que são o mesmo carro: mesmo modelo e ano, com a mesma km ou o mesmo final de placa.

    Um carro que não vende volta em outro evento, com outro número de lote e outro link, então o link antigo
    morre e só o cruzamento acha a volta. Exigir modelo e ano iguais junto com a km (ou a placa) evita o falso
    positivo da máscara: finais de placa como "F\\_\\_-\\_\\_\\_2" se repetem entre carros diferentes.

    Devolve um grupo por carro, com `lotes` em ordem e o `motivo` do casamento, para a skill anotar
    `Reaparição` em cada bloco e contar no resumo.
    """
    grupos: dict[tuple, list] = {}
    for bloco in ler_lista(caminho):
        modelo, ano = _modelo(bloco.titulo), bloco.ano
        if not modelo or not ano:
            continue
        for motivo, marca in (("mesma km", _km(bloco.campos)), ("mesmo final de placa", _placa(bloco.campos))):
            if marca is not None:
                grupos.setdefault((modelo, ano, motivo, marca), []).append(bloco)
    vistos: set[tuple] = set()
    achados = []
    for (modelo, ano, motivo, marca), blocos in grupos.items():
        numeros = tuple(sorted(b.numero for b in blocos))
        if len(numeros) < 2 or numeros in vistos:
            continue
        vistos.add(numeros)
        achados.append({"modelo": modelo, "ano": ano, "motivo": motivo, "marca": str(marca),
                        "lotes": list(numeros),
                        "titulos": {b.numero: b.titulo for b in sorted(blocos, key=lambda b: b.numero)}})
    return sorted(achados, key=lambda g: g["lotes"])


def destacar(caminho: Path, numero: int, marca: str | None = "MONITORAR") -> str | None:
    """Põe (ou tira) uma marca em caixa alta na primeira linha do bloco, logo abaixo do título.

    Serve para o Rafael varrer a lista de relance e achar os lotes que ele quer acompanhar de perto; é dele, não
    da triagem, e por isso não é um veredito nem um campo `- **Campo:** valor`. Fica acima do `<!-- lote: -->`
    para não entrar no `campos` do bloco e para sobreviver a qualquer reescrita de campo.

    `marca=None` tira a marca. Devolve a marca gravada, ou None quando foi removida.
    """
    marca = (marca or "").strip().upper() or None
    cabecalho, blocos = _partes(caminho)
    i = _indice(blocos, numero, caminho)
    linhas = [l for l in blocos[i].splitlines(keepends=True) if not _MARCA.match(l)]
    if marca is not None:
        titulo = next(j for j, l in enumerate(linhas) if l.startswith("### "))
        linhas.insert(titulo + 1, f"\n**{marca}**\n")
    blocos[i] = "".join(linhas)
    _gravar(caminho, cabecalho, blocos)
    return marca


# --- Anotação de custo (D-117) --------------------------------------------------------------------------


def reais(valor) -> str:
    inteiro = int(Decimal(str(valor)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return "R$ " + f"{inteiro:,}".replace(",", ".")


def _percentual(parte: Decimal, todo: Decimal) -> int:
    return int((parte / todo * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _com_sinal(valor) -> str:
    """Reais com o sinal à mostra: folga negativa é aviso, não pode sair parecendo valor positivo."""
    numero = Decimal(str(valor))
    return ("-" + reais(-numero)) if numero < 0 else reais(numero)


def _faixa(valores: list, escrever) -> str:
    """Um valor, ou a faixa entre o menor e o maior quando a versão da FIPE ainda não está decidida."""
    menor, maior = min(valores), max(valores)
    return escrever(menor) if menor == maior else f"{escrever(menor)} a {escrever(maior)}"


def _trocar_campo(texto: str, campo: str, valor: str) -> str:
    padrao = re.compile(rf"^- \*\*{re.escape(campo)}:\*\*.*$", re.M)
    novo = f"- **{campo}:** {valor}"
    return padrao.sub(lambda _m: novo, texto, count=1) if padrao.search(texto) else texto


def anotar_custo(caminho: Path, numero: int, dados: dict) -> None:
    """Preenche FIPE, % da FIPE do lance ao entrar, Despesas admin. (se vazia), Frete, Manutenções, Valor estimado
    na garagem, Lance máximo e Folga.

    `dados`: {"fipe": {...} | None, "candidatas": {...} | None, "custo": {...} | [{...}, ...] | None,
    "suposta": bool}. Em `custo` cabe mais de um cenário (a versão mais barata e a mais cara, quando a versão da
    FIPE é desconhecida): o total é o mesmo nos dois, e o % da FIPE, o lance máximo e a folga saem como faixa.
    """
    cabecalho, blocos = _partes(caminho)
    i = _indice(blocos, numero, caminho)
    texto = blocos[i]
    fipe, candidatas, custo = dados.get("fipe"), dados.get("candidatas"), dados.get("custo")
    valor_fipe = Decimal(str(fipe["valor"])) if fipe else None
    if fipe:
        origem = ", FIPE fora do ar: valor guardado" if fipe.get("cache_desatualizado") else ""
        texto = _trocar_campo(texto, "FIPE", f"{reais(valor_fipe)} — {fipe['versao']} ({fipe['codigo']}, "
                                             f"{fipe['mes_referencia']}{origem})")
        lance = _lance_ao_entrar(texto)
        if lance is not None:
            texto = _trocar_campo(texto, "Lance ao entrar",
                                  f"{reais(lance)} ({_percentual(lance, valor_fipe)}% da FIPE)")
    elif candidatas and candidatas.get("candidatas"):
        opcoes = "; ".join(f"{c['versao']} {reais(c['valor'])} ({c['codigo']})" for c in candidatas["candidatas"])
        texto = _trocar_campo(texto, "FIPE", f"_a escolher_: {opcoes} — {candidatas['mes_referencia']}")
    cenarios = [c for c in (custo if isinstance(custo, list) else [custo]) if c]
    if cenarios:
        # Mais de um cenário = a versão da FIPE ainda não está decidida: as parcelas e o total não dependem da
        # FIPE, só o % da FIPE, o lance máximo e a folga, que então saem como faixa e marcados como suposta.
        base = cenarios[0]
        suposta = len(cenarios) > 1 or bool(dados.get("suposta"))
        p = base["parcelas"]
        campos = _bloco(texto).campos
        if not campos.get("Despesas admin.") and p.get("despesa") is not None:
            sufixo = " (padrão)" if p.get("despesa_padrao") else ""
            texto = _trocar_campo(texto, "Despesas admin.", reais(p["despesa"]) + sufixo)
        if p.get("frete") is not None:
            por_km = f"{Decimal(str(p['frete_por_km'])):.2f}".replace(".", ",")
            frete = f"{reais(p['frete'])} ({p['frete_km']} km × R$ {por_km}, estimativa)"
            if base.get("frete_acima_do_maximo"):
                frete += " — ACIMA DO FRETE MÁXIMO"
            texto = _trocar_campo(texto, "Frete", frete)
        manutencoes = f"{reais(p['reparos'])} (reserva)"
        if p.get("reparos_extra"):
            manutencoes += f" + {reais(p['reparos_extra'])} ({p.get('motivo_reparos')})"
        texto = _trocar_campo(texto, "Manutenções", manutencoes)
        garagem = reais(base["total"])
        percentuais = [c["percentual_fipe"] for c in cenarios if c.get("percentual_fipe") is not None]
        if percentuais:
            garagem += f" ({_faixa(percentuais, lambda v: str(v) + chr(37))} da FIPE)"
        texto = _trocar_campo(texto, "Valor estimado na garagem", garagem)
        texto = _sem_linhas(texto, "- **Lance máximo (")
        texto = _sem_linhas(texto, "- **Folga:**")
        maximos = [Decimal(str(c["lance_maximo"])) for c in cenarios if c.get("lance_maximo") is not None]
        if maximos:
            sufixo = " — versão suposta" if suposta else ""
            linhas = [f"- **Lance máximo (margem {base['margem_percentual']}%):** "
                      f"{_faixa(maximos, reais)}{sufixo}"]
            folgas = [m - Decimal(str(p["lance"])) for m in maximos]
            aviso = " — LANCE ACIMA DO MÁXIMO" if min(folgas) < 0 else sufixo
            linhas.append(f"- **Folga:** {_faixa(folgas, _com_sinal)}{aviso}")
            texto = re.sub(r"^(- \*\*Valor estimado na garagem:\*\*.*)$",
                           lambda m: m.group(1) + "\n" + "\n".join(linhas), texto, count=1, flags=re.M)
    blocos[i] = texto
    _gravar(caminho, cabecalho, blocos)


def _lance_ao_entrar(texto: str) -> Decimal | None:
    """Valor em reais da linha "Lance ao entrar", ou None se for "Preço a confirmar"."""
    linha = re.search(r"^- \*\*Lance ao entrar:\*\* (.*)$", texto, re.M)
    achado = _REAIS.search(linha.group(1)) if linha else None
    return Decimal(achado.group(1).replace(".", "")) if achado else None
