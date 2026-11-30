"""Tabela de registros do portal e exportação (CSV/Excel), com nomes de coluna legíveis.

As colunas exibidas são uma lista explícita (o portal antigo escolhia por trecho do nome e
pegava colunas erradas ou repetidas)."""
import io

import pandas as pd

from portal.dominio import CONFORME, NAO_CONFORME, PARCIAL

NOMES = {
    "DIRETRIZ": "Diretriz",
    "_VERSAO": "Versão do motor",
    "NM_PACIENTE": "Paciente",
    "CD_PACIENTE": "Código do paciente",
    "CD_ATENDIMENTO": "Atendimento",
    "DT_ATENDIMENTO": "Data do atendimento",
    "TOPOGRAFIA": "Topografia",
    "ANTB1": "Antibióticos prescritos",
    "_IA": "Avaliação do motor 🤖",
    "JUSTIFICATIVA_CONFORMIDADE": "Justificativa do motor 🤖",
    "_MOTIVO": "Motivo (motor) 🤖",
    "DETALHES_MOTOR": "Detalhes do motor 🤖",
    "METODO_ANALISE": "Método",
    "_AUDITOR": "Avaliação do auditor",
    "JUSTIFICATIVA_AUDITOR": "Justificativa do auditor",
    "CRITERIO_CONFORMIDADE_EVOLUCAO": "Avaliação IA (evolução) 🤖",
    "JUSTIFICATIVA_CONFORMIDADE_EVOLUCAO": "Justificativa IA (evolução) 🤖",
    "FONTE_EVOLUCAO": "Fonte (evolução)",
    "_SEPSE": "Sepse",
    "TIPO_UNIDADE_CATEGORIA": "Tipo de unidade",
    "LOCAL_INTERNACAO_ANDAR": "Andar",
    "LOCAL_INTERNACAO_COMPLETO": "Local de internação",
    "TIPO_FICHA": "Ficha",
    "LOTE_EXECUCAO": "Lote",
}
RESUMIDAS = ("DIRETRIZ", "NM_PACIENTE", "CD_ATENDIMENTO", "DT_ATENDIMENTO", "TOPOGRAFIA", "ANTB1", "_IA", "_MOTIVO",
             "JUSTIFICATIVA_CONFORMIDADE", "_AUDITOR", "JUSTIFICATIVA_AUDITOR", "CRITERIO_CONFORMIDADE_EVOLUCAO",
             "JUSTIFICATIVA_CONFORMIDADE_EVOLUCAO", "_SEPSE", "TIPO_UNIDADE_CATEGORIA", "LOCAL_INTERNACAO_ANDAR")
# Brutas que já aparecem padronizadas (_IA, _AUDITOR, _SEPSE) ou que só servem ao portal.
OCULTAS = {"CRITERIO_CONFORMIDADE", "AVALIACAO_AUDITOR", "TEM_SEPSE", "_MOTIVO_AUDITOR", "_FICTICIO", "VERSAO_MOTOR"}
# Com mais de uma versão do motor nos registros, a versão entra logo depois da diretriz.
COL_VERSAO_EXIBIDA = "_VERSAO"

ESTILO_VEREDITO = {
    CONFORME: "background-color: #E8F5E9; color: #1B5E20; font-weight: bold",
    PARCIAL: "background-color: #FFF8E1; color: #E65100; font-weight: bold",
    NAO_CONFORME: "background-color: #FFEBEE; color: #B71C1C; font-weight: bold",
}
ESTILO_UNIDADE = {"UTI": "background-color: #FFF3E0; color: #E65100; font-weight: bold",
                  "ENFERMARIA": "background-color: #E1F5FE; color: #01579B",
                  "PS": "background-color: #FCE4EC; color: #880E4F"}


def montar(df, todas_as_colunas=False):
    """Colunas na ordem de exibição, com nomes legíveis e datas em DD/MM/AAAA."""
    principais = [c for c in _resumidas(df) if c in df]
    if todas_as_colunas:
        colunas = principais + [c for c in df if c not in principais and c not in OCULTAS
                                and not df[c].isna().all()]
    else:
        colunas = principais
    tabela = df[colunas].copy()
    if "_SEPSE" in tabela:
        tabela["_SEPSE"] = tabela["_SEPSE"].map({True: "SIM", False: "NÃO"})
    for coluna in tabela.select_dtypes(include=["datetime"]):
        tabela[coluna] = tabela[coluna].dt.strftime("%d/%m/%Y")
    return tabela.rename(columns=NOMES).reset_index(drop=True)


def _resumidas(df):
    if COL_VERSAO_EXIBIDA not in df or df[COL_VERSAO_EXIBIDA].nunique() < 2:
        return RESUMIDAS
    posicao = RESUMIDAS.index("DIRETRIZ") + 1
    return (*RESUMIDAS[:posicao], COL_VERSAO_EXIBIDA, *RESUMIDAS[posicao:])


def estilizar(tabela):
    estilo = tabela.style
    for coluna in (NOMES["_IA"], NOMES["_AUDITOR"]):
        if coluna in tabela:
            estilo = estilo.map(lambda v: ESTILO_VEREDITO.get(v, ""), subset=[coluna])
    if NOMES["_SEPSE"] in tabela:
        estilo = estilo.map(lambda v: "background-color: #FFEBEE; color: #D32F2F; font-weight: bold"
                            if v == "SIM" else "", subset=[NOMES["_SEPSE"]])
    if NOMES["TIPO_UNIDADE_CATEGORIA"] in tabela:
        estilo = estilo.map(lambda v: ESTILO_UNIDADE.get(v, ""), subset=[NOMES["TIPO_UNIDADE_CATEGORIA"]])
    return estilo


def para_csv(tabela):
    return tabela.to_csv(index=False, sep=";").encode("utf-8-sig")


def para_excel(tabela):
    from openpyxl.styles import Alignment, Font, PatternFill

    saida = io.BytesIO()
    with pd.ExcelWriter(saida, engine="openpyxl") as escritor:
        tabela.to_excel(escritor, index=False, sheet_name="Auditoria")
        planilha = escritor.sheets["Auditoria"]
        for celula in planilha[1]:
            celula.fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            celula.font = Font(bold=True, color="FFFFFF")
            celula.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for coluna in planilha.columns:
            maior = max((len(str(c.value)) for c in coluna if c.value is not None), default=10)
            planilha.column_dimensions[coluna[0].column_letter].width = min(maior + 2, 80)
    return saida.getvalue()
