"""Figuras Plotly do portal. Cada função recebe o DataFrame já preparado (dominio.preparar) e devolve
uma figura, ou None quando não há dados para ela.

Formas escolhidas pelo que o leitor precisa fazer com o dado:
  - comparar distribuições (motor × auditor, por unidade, por diretriz/versão): barras 100% empilhadas;
  - ver como um todo se divide (convergentes por classificação): barra segmentada;
  - ranquear motivos: barras horizontais ordenadas, uma cor só;
  - comparar quantidades (casos por unidade/andar): colunas, uma cor só;
  - um percentual por linha (sepse por unidade): lista de medidores.
As contagens são as mesmas de antes; muda só a apresentação.
"""
import pandas as pd
import plotly.graph_objects as go

from portal import estilo
from portal.dominio import (CLASSES, COL_ANDAR, COL_DIRETRIZ, COL_NOME_VERSAO, COL_UNIDADE, CORES_CLASSE,
                            NAO_AVALIADO, NAO_CONFORME, comparaveis)

LEGENDA_TOPO = dict(orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0)
ROTULO_FORA = dict(size=14, color=estilo.TEXTO)
LINHA = 46          # altura de cada linha nas barras horizontais (px)
LINHAS_MINIMAS = 5  # cartões lado a lado ficam com a mesma altura


def _texto_dentro(cor):
    """Branco sobre cores escuras, texto escuro sobre as claras."""
    return "#FFFFFF" if cor in (estilo.AZUL, estilo.NAVY, estilo.NAO_CONFORME) else estilo.TEXTO


def _pct(valor):
    return f"{valor:.0%}".replace(".", ",")


def empilhadas_100(tabela, titulo, cores, altura_linha=LINHA + 6):
    """Barras horizontais 100% empilhadas a partir de um crosstab (linhas = categorias, colunas = séries)."""
    tabela = tabela.loc[tabela.sum(axis=1) > 0]
    if tabela.empty:
        return None
    totais = tabela.sum(axis=1)
    proporcao = tabela.div(totais, axis=0)
    linhas = [str(i) for i in tabela.index]
    barras = []
    for serie in tabela.columns:
        cor = cores.get(serie, estilo.CINZA)
        barras.append(go.Bar(
            name=str(serie), y=linhas, x=proporcao[serie], orientation="h",
            marker=dict(color=cor, line=dict(color="#FFFFFF", width=2)),
            text=[_pct(p) if p >= 0.07 else "" for p in proporcao[serie]], textposition="inside", textangle=0,
            insidetextanchor="middle", textfont=dict(size=14, color=_texto_dentro(cor)),
            customdata=list(zip(tabela[serie], totais)),
            hovertemplate=f"<b>%{{y}}</b> · {serie}<br>%{{customdata[0]}} de %{{customdata[1]}} casos"
                          f" (%{{x:.1%}})<extra></extra>"))
    figura = go.Figure(barras)
    figura.update_layout(
        title=dict(text=titulo), barmode="stack", bargap=0.38,
        legend=dict(orientation="h", yanchor="top", y=-0.04, xanchor="left", x=0),
        height=100 + altura_linha * len(linhas), margin=dict(t=10, b=10, l=8, r=8),
        xaxis=dict(range=[0, 1], tickformat=".0%", showgrid=False, showticklabels=False),
        yaxis=dict(autorange="reversed", showgrid=False, tickfont=dict(size=14, color=estilo.TEXTO)))
    return figura


def barras_ranqueadas(contagem, titulo=None, cor=estilo.AZUL):
    """Barras horizontais da maior para a menor. O nome fica acima de cada barra (cabe em qualquer largura,
    inclusive no celular) e a quantidade com o percentual ao lado."""
    contagem = contagem[contagem > 0].sort_values(ascending=False)
    if contagem.empty:
        return None
    total = contagem.sum()
    linhas = max(LINHAS_MINIMAS, len(contagem))
    posicoes = list(range(len(contagem)))
    figura = go.Figure([
        go.Bar(y=posicoes, x=[contagem.max()] * len(contagem), orientation="h", width=0.3,
               marker=dict(color=estilo.TRILHO), hoverinfo="skip", showlegend=False),
        go.Bar(y=posicoes, x=list(contagem.values), orientation="h", width=0.3, marker=dict(color=cor),
               showlegend=False, customdata=[str(i) for i in contagem.index],
               hovertemplate="<b>%{customdata}</b><br>%{x} casos<extra></extra>"),
    ])
    nomes = [dict(x=0, y=i - 0.2, xref="x", yref="y", xanchor="left", yanchor="bottom", showarrow=False,
                  text=str(nome), font=dict(size=14, color=estilo.TEXTO)) for i, nome in enumerate(contagem.index)]
    valores = [dict(x=1, y=i - 0.2, xref="paper", yref="y", xanchor="right", yanchor="bottom", showarrow=False,
                    text=f"<b>{v}</b>  <span style='color:{estilo.TEXTO_FRACO}'>{_pct(v / total)}</span>",
                    font=dict(size=14, color=estilo.TEXTO)) for i, v in enumerate(contagem.values)]
    figura.update_layout(
        title=dict(text=titulo) if titulo else None, barmode="overlay", height=30 + 58 * linhas,
        margin=dict(t=8, b=8, l=4, r=4), annotations=nomes + valores,
        xaxis=dict(range=[0, contagem.max()], showgrid=False, showticklabels=False, zeroline=False),
        yaxis=dict(range=[linhas - 0.55, -0.75], showgrid=False, showticklabels=False, zeroline=False))
    return figura


def barra_segmentada(contagem, titulo, cores):
    """Um todo dividido em partes: uma única barra, cada parte com seu percentual e quantidade."""
    contagem = contagem[contagem > 0]
    if contagem.empty:
        return None
    total = contagem.sum()
    barras = []
    for categoria, valor in contagem.items():
        cor = cores.get(categoria, estilo.CINZA)
        parte = valor / total
        barras.append(go.Bar(
            name=str(categoria), y=["Convergentes"], x=[parte], orientation="h",
            marker=dict(color=cor, line=dict(color="#FFFFFF", width=3)), width=0.9,
            text=[f"<b>{_pct(parte)}</b><br>{valor} casos" if parte >= 0.12 else _pct(parte) if parte >= 0.06 else ""],
            textposition="inside", insidetextanchor="middle", textangle=0,
            textfont=dict(size=15, color=_texto_dentro(cor)),
            hovertemplate=f"<b>{categoria}</b><br>{valor} de {total} casos ({parte:.1%})<extra></extra>"))
    figura = go.Figure(barras)
    figura.update_layout(
        title=dict(text=titulo), barmode="stack", legend=dict(orientation="h", yanchor="top", y=-0.02,
                                                              xanchor="left", x=0),
        height=30 + 58 * LINHAS_MINIMAS, margin=dict(t=30, b=10, l=8, r=8),
        xaxis=dict(range=[0, 1], showgrid=False, showticklabels=False),
        yaxis=dict(showticklabels=False, showgrid=False),
        annotations=[dict(text=f"<b>{total}</b> casos convergentes", x=0, y=1.0, xref="paper", yref="paper",
                          xanchor="left", yanchor="bottom", showarrow=False,
                          font=dict(size=14, color=estilo.TEXTO_SUAVE))])
    return figura


def colunas(contagem, titulo, cor=estilo.AZUL):
    """Colunas de quantidade, uma cor só, com o valor escrito no topo."""
    figura = go.Figure(go.Bar(
        x=[str(i) for i in contagem.index], y=list(contagem.values), text=list(contagem.values),
        marker=dict(color=cor), width=0.55, textposition="outside", cliponaxis=False, textfont=ROTULO_FORA,
        hovertemplate="<b>%{x}</b><br>%{y} casos<extra></extra>"))
    figura.update_layout(title=dict(text=titulo), yaxis_title="Casos", height=360,
                         margin=dict(t=24, b=8, l=8, r=8), xaxis=dict(tickfont=dict(size=14, color=estilo.TEXTO)),
                         yaxis=dict(range=[0, contagem.max() * 1.18]))
    return figura


def medidores(partes, totais, titulo, cor=estilo.AZUL):
    """Lista de medidores: um percentual por linha, sobre um trilho de 100%, com 'n de N' ao lado."""
    linhas = [str(i) for i in totais.index]
    proporcao = (partes / totais).fillna(0)
    figura = go.Figure([
        go.Bar(y=linhas, x=[1] * len(linhas), orientation="h", marker=dict(color=estilo.TRILHO), width=0.42,
               hoverinfo="skip", showlegend=False),
        go.Bar(y=linhas, x=list(proporcao), orientation="h", marker=dict(color=cor), width=0.42, showlegend=False,
               customdata=list(zip(partes, totais)),
               hovertemplate="<b>%{y}</b><br>%{customdata[0]} de %{customdata[1]} casos (%{x:.1%})<extra></extra>"),
    ])
    figura.update_layout(
        title=dict(text=titulo), barmode="overlay", height=90 + (LINHA + 6) * len(linhas),
        margin=dict(t=24, b=10, l=8, r=150),
        xaxis=dict(range=[0, 1], showgrid=False, showticklabels=False),
        yaxis=dict(autorange="reversed", showgrid=False, tickfont=dict(size=14, color=estilo.TEXTO)),
        annotations=[dict(x=1.0, y=linha, xref="paper", yref="y", xanchor="left", xshift=14, showarrow=False,
                          text=f"<b>{_pct(p)}</b>  <span style='color:{estilo.TEXTO_FRACO}'>{n} de {t}</span>",
                          font=dict(size=14, color=estilo.TEXTO))
                     for linha, p, n, t in zip(linhas, proporcao, partes, totais)])
    return figura


# ─── Gráficos do painel ───────────────────────────────────────────────────────

def parecer_motor_auditor(df):
    """Distribuição dos vereditos do motor e do auditor, uma barra 100% para cada, para comparar lado a lado."""
    tabela = pd.DataFrame({
        "Regras Automatizadas": df["_IA"].value_counts().reindex(CLASSES, fill_value=0),
        "Auditor": df["_AUDITOR"].value_counts().reindex(CLASSES, fill_value=0),
    }).T
    return empilhadas_100(tabela, "Distribuição dos vereditos", CORES_CLASSE, altura_linha=64)


def convergencia_por_classe(resumo):
    return barra_segmentada(pd.Series(resumo["por_classe"]), "Convergência por classificação", CORES_CLASSE)


def motivos_divergencia(df):
    base = comparaveis(df)
    divergentes = base[base["_IA"] != base["_AUDITOR"]]
    return barras_ranqueadas(divergentes["_MOTIVO"].value_counts(), "Divergência: motivo das Regras Automatizadas")


def motivos_motor(df):
    return barras_ranqueadas(df.loc[df["_IA"] == NAO_CONFORME, "_MOTIVO"].value_counts(), cor=estilo.NAO_CONFORME)


def motivos_auditor(df):
    return barras_ranqueadas(df.loc[df["_AUDITOR"] == NAO_CONFORME, "_MOTIVO_AUDITOR"].value_counts(),
                             cor=estilo.NAO_CONFORME)


def conformidade_por_diretriz(df):
    avaliados = df[df["_IA"] != NAO_AVALIADO]
    tabela = pd.crosstab(avaliados[COL_DIRETRIZ], avaliados["_IA"]).reindex(columns=CLASSES, fill_value=0)
    return empilhadas_100(tabela, "Veredito das Regras Automatizadas por diretriz", CORES_CLASSE)


def conformidade_por_versao(df):
    avaliados = df[df["_IA"] != NAO_AVALIADO]
    tabela = pd.crosstab(avaliados[COL_NOME_VERSAO], avaliados["_IA"]).reindex(columns=CLASSES, fill_value=0)
    return empilhadas_100(tabela, "Veredito por versão das Regras Automatizadas", CORES_CLASSE)


def conformidade_por_unidade(df):
    if COL_UNIDADE not in df:
        return None
    avaliados = df[(df["_IA"] != NAO_AVALIADO) & df[COL_UNIDADE].notna()]
    tabela = pd.crosstab(avaliados[COL_UNIDADE], avaliados["_IA"]).reindex(columns=CLASSES, fill_value=0)
    return empilhadas_100(tabela, "Veredito das Regras Automatizadas por tipo de unidade", CORES_CLASSE)


def sepse_por_unidade(df):
    if COL_UNIDADE not in df:
        return None
    base = df[df[COL_UNIDADE].notna()]
    tabela = pd.crosstab(base[COL_UNIDADE], base["_SEPSE"].map({True: "Com sepse", False: "Sem sepse"}))
    if tabela.empty:
        return None
    com_sepse = tabela["Com sepse"] if "Com sepse" in tabela else pd.Series(0, index=tabela.index)
    return medidores(com_sepse, tabela.sum(axis=1), "Sepse por tipo de unidade", cor=estilo.NAVY)


def casos_por_unidade(df):
    if COL_UNIDADE not in df:
        return None
    contagem = df[COL_UNIDADE].dropna().value_counts()
    if contagem.empty:
        return None
    return colunas(contagem, "Casos por tipo de unidade")


def casos_por_andar(df):
    if COL_ANDAR not in df:
        return None
    contagem = pd.to_numeric(df[COL_ANDAR], errors="coerce").dropna().astype(int).value_counts().sort_index()
    if contagem.empty:
        return None
    contagem.index = [f"{a}º andar" for a in contagem.index]
    return colunas(contagem, "Casos por andar", cor=estilo.AZUL_CLARO)
