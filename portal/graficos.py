"""Figuras Plotly do portal. Cada função recebe o DataFrame já preparado (dominio.preparar) e devolve
uma figura, ou None quando não há dados para ela."""
import pandas as pd
import plotly.graph_objects as go

from portal import estilo

from portal.dominio import (CLASSES, COL_ANDAR, COL_DIRETRIZ, COL_NOME_VERSAO, COL_UNIDADE, CORES_CLASSE,
                            NAO_AVALIADO, NAO_CONFORME, comparaveis)

CORES_UNIDADE = {"UTI": estilo.NAVY, "ENFERMARIA": estilo.AZUL_CLARO, "PS": estilo.TEAL, "OUTRO": estilo.CINZA}
PALETA = estilo.SERIES
LEGENDA = dict(orientation="h", yanchor="top", y=-0.04, xanchor="left", x=0)
# Barras: legenda no topo, alinhada à esquerda, acima da área do gráfico.
LEGENDA_BARRAS = dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0)
ROTULO_BARRA = dict(size=11, color=estilo.TEXTO_SUAVE)


def pizza(contagem, titulo=None, cores=None):
    """Pizza a partir de uma Series categoria → quantidade."""
    contagem = contagem[contagem > 0]
    if contagem.empty:
        return None
    cores = [(cores or {}).get(c, PALETA[i % len(PALETA)]) for i, c in enumerate(contagem.index)]
    figura = go.Figure(go.Pie(
        labels=list(contagem.index), values=list(contagem.values), hole=0.62, sort=False,
        marker=dict(colors=cores, line=dict(color="#FFFFFF", width=3)),
        texttemplate=[("%{percent}" if v / contagem.sum() >= 0.05 else "") for v in contagem.values],
        textposition="outside", textfont=dict(size=12, color=estilo.TEXTO_SUAVE), automargin=True,
        hovertemplate="<b>%{label}</b><br>Quantidade: %{value}<br>Percentual: %{percent}<extra></extra>"))
    figura.update_layout(title=dict(text=titulo) if titulo else None, legend=LEGENDA, height=estilo.ALTURA_ROSCA,
                         margin=dict(t=24, b=8, l=24, r=24),
                         annotations=[dict(text=f"<b>{int(contagem.sum())}</b><br><span style='font-size:11px;"
                                                f"color:{estilo.TEXTO_FRACO}'>casos</span>",
                                           x=0.5, y=0.5, showarrow=False,
                                           font=dict(size=26, family=estilo.FONTE, color=estilo.TEXTO))])
    return figura


def barras_empilhadas(tabela, titulo, cores, eixo_x):
    """Barras empilhadas a partir de um crosstab (linhas = eixo x, colunas = séries)."""
    if tabela.empty:
        return None
    figura = go.Figure([go.Bar(name=str(serie), x=[str(i) for i in tabela.index], y=tabela[serie],
                               marker=dict(color=cores.get(serie)))
                        for serie in tabela.columns])
    figura.update_layout(title=dict(text=titulo), barmode="stack", legend=LEGENDA_BARRAS,
                         xaxis_title=eixo_x, yaxis_title="Casos", height=estilo.ALTURA_BARRAS,
                         margin=dict(t=36, b=8, l=8, r=8))
    return figura


def distribuicao_vereditos(df, coluna):
    contagem = df[coluna].value_counts().reindex(CLASSES, fill_value=0)
    return pizza(contagem, cores=CORES_CLASSE)


def convergencia_por_classe(resumo):
    return pizza(pd.Series(resumo["por_classe"]), "Convergência por classificação", CORES_CLASSE)


def motivos_divergencia(df):
    base = comparaveis(df)
    divergentes = base[base["_IA"] != base["_AUDITOR"]]
    return pizza(divergentes["_MOTIVO"].value_counts(), "Divergência: motivo do motor")


def motivos_motor(df):
    return pizza(df.loc[df["_IA"] == NAO_CONFORME, "_MOTIVO"].value_counts())


def motivos_auditor(df):
    return pizza(df.loc[df["_AUDITOR"] == NAO_CONFORME, "_MOTIVO_AUDITOR"].value_counts())


def conformidade_por_diretriz(df):
    avaliados = df[df["_IA"] != NAO_AVALIADO]
    tabela = pd.crosstab(avaliados[COL_DIRETRIZ], avaliados["_IA"]).reindex(columns=CLASSES, fill_value=0)
    return barras_empilhadas(tabela, "Veredito do motor por diretriz", CORES_CLASSE, "Diretriz")


def conformidade_por_versao(df):
    avaliados = df[df["_IA"] != NAO_AVALIADO]
    tabela = pd.crosstab(avaliados[COL_NOME_VERSAO], avaliados["_IA"]).reindex(columns=CLASSES, fill_value=0)
    return barras_empilhadas(tabela, "Veredito por versão do motor", CORES_CLASSE, "Versão do motor")


def conformidade_por_unidade(df):
    if COL_UNIDADE not in df:
        return None
    avaliados = df[(df["_IA"] != NAO_AVALIADO) & df[COL_UNIDADE].notna()]
    tabela = pd.crosstab(avaliados[COL_UNIDADE], avaliados["_IA"]).reindex(columns=CLASSES, fill_value=0)
    return barras_empilhadas(tabela, "Veredito do motor por tipo de unidade", CORES_CLASSE, "Tipo de unidade")


def sepse_por_unidade(df):
    if COL_UNIDADE not in df:
        return None
    base = df[df[COL_UNIDADE].notna()]
    tabela = pd.crosstab(base[COL_UNIDADE], base["_SEPSE"].map({True: "Com sepse", False: "Sem sepse"}))
    return barras_empilhadas(tabela, "Sepse por tipo de unidade", {"Com sepse": estilo.VERMELHO, "Sem sepse": estilo.TEAL},
                             "Tipo de unidade")


def casos_por_unidade(df):
    if COL_UNIDADE not in df:
        return None
    contagem = df[COL_UNIDADE].dropna().value_counts()
    if contagem.empty:
        return None
    figura = go.Figure(go.Bar(x=list(contagem.index), y=list(contagem.values), text=list(contagem.values),
                              marker=dict(color=[CORES_UNIDADE.get(u, estilo.CINZA) for u in contagem.index]),
                              textposition="outside", cliponaxis=False, textfont=ROTULO_BARRA))
    figura.update_layout(title=dict(text="Casos por tipo de unidade"),
                         yaxis_title="Casos", height=estilo.ALTURA_BARRAS, margin=dict(t=36, b=8, l=8, r=8))
    return figura


def casos_por_andar(df):
    if COL_ANDAR not in df:
        return None
    contagem = pd.to_numeric(df[COL_ANDAR], errors="coerce").dropna().astype(int).value_counts().sort_index()
    if contagem.empty:
        return None
    figura = go.Figure(go.Bar(x=[f"{a}º andar" for a in contagem.index], y=list(contagem.values),
                              text=list(contagem.values), marker=dict(color=estilo.AZUL_CLARO),
                              textposition="outside", cliponaxis=False, textfont=ROTULO_BARRA))
    figura.update_layout(title=dict(text="Casos por andar"),
                         yaxis_title="Casos", height=estilo.ALTURA_BARRAS, margin=dict(t=36, b=8, l=8, r=8))
    return figura
