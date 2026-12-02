"""
Regras do portal, sem Streamlit nem banco: padronização dos vereditos, sepse, categorias de motivo,
convergência entre o motor e o auditor e aplicação dos filtros.

Correções em relação ao portal antigo (iastw production-portal/app.py):
  - veredito por palavra inteira: "NO" dentro de "NORMAL" ou "NOVO" deixava de ser lido como não conforme
    por engano; o código 4 do auditor (parcial por indisponibilidade) é reconhecido;
  - sepse por valor exato: str.contains('SIM|S|TRUE|1') contava "FALSE" e "NÃO SE APLICA" como sepse;
  - convergência só entre casos avaliados pelos dois: "Não Avaliado" = "Não Avaliado" contava como acerto;
  - motivo do motor novo vem de MOTIVO_MOTOR; a busca por palavra-chave fica só para as linhas antigas.
"""
import unicodedata

import pandas as pd

from src.motor import avaliacao
from src.motor.fallback_llm import MOTIVO_LLM
from src.publicacao.linha_auditoria import VERSAO_LEGADO, VERSAO_MOTOR

CONFORME = "Conforme"
PARCIAL = "Parcialmente Conforme"
NAO_CONFORME = "Não Conforme"
NAO_AVALIADO = "Não Avaliado"
CLASSES = (CONFORME, PARCIAL, NAO_CONFORME)
CORES_CLASSE = {CONFORME: "#1C55AA", PARCIAL: "#6E9DE2", NAO_CONFORME: "#E0605E", NAO_AVALIADO: "#CBD3DE"}

# Colunas de CCIH_AUDITORIA_PROCESSADA usadas pelo portal.
COL_IA = "CRITERIO_CONFORMIDADE"
COL_IA_JUSTIFICATIVA = "JUSTIFICATIVA_CONFORMIDADE"
COL_AUDITOR = "AVALIACAO_AUDITOR"
COL_AUDITOR_JUSTIFICATIVA = "JUSTIFICATIVA_AUDITOR"
COL_SEPSE = "TEM_SEPSE"
COL_UNIDADE = "TIPO_UNIDADE_CATEGORIA"
COL_ANDAR = "LOCAL_INTERNACAO_ANDAR_NUMERO"
COL_TOPOGRAFIA = "TOPOGRAFIA"
COL_DIRETRIZ = "DIRETRIZ"
COL_VERSAO = "VERSAO_MOTOR"
COL_MOTIVO = "MOTIVO_MOTOR"
COL_DATA = "DT_ATENDIMENTO"
COL_NOME = "NM_PACIENTE"
COL_PACIENTE = "CD_PACIENTE"
COL_ATENDIMENTO = "CD_ATENDIMENTO"
COL_FICTICIO = "_FICTICIO"  # marcada por fontes.py nas linhas geradas por ficticios.py

COL_NOME_VERSAO = "_VERSAO"

# VERSAO_MOTOR (migração infra/mysql/001) → nome exibido.
NOMES_VERSAO = {VERSAO_LEGADO: "Regras Automatizadas legado", VERSAO_MOTOR: "Regras Automatizadas"}
VERSAO_DESCONHECIDA = "Versão não informada"

CODIGOS = {"1": CONFORME, "2": PARCIAL, "3": NAO_CONFORME, "4": PARCIAL}
PALAVRAS_NEGATIVAS = {"NAO", "INCONFORME", "INCONFORMIDADE", "INADEQUADO", "INADEQUADA", "NO", "FALSE",
                      "ERRADO", "NEGATIVO", "REPROVADO"}
PALAVRAS_POSITIVAS = {"CONFORME", "CONFORMIDADE", "SIM", "S", "YES", "TRUE", "ADEQUADO", "ADEQUADA",
                      "CORRETO", "OK", "NORMAL", "TOTAL", "INTEGRAL", "APROVADO"}
SEM_DECISAO = {"SEM REGRA", "SEM RECOMENDACAO MEDICAMENTOSA", "PENDENTE LLM"}
VERDADEIROS = {"SIM", "S", "TRUE", "1", "VERDADEIRO", "YES"}

# Motivos do motor novo (MOTIVO_MOTOR) → categoria exibida.
CATEGORIA_POR_MOTIVO = {
    avaliacao.MOTIVO_POSOLOGIA_DIVERGENTE: "Posologia divergente",
    avaliacao.MOTIVO_POSOLOGIA_NAO_INFORMADA: "Posologia não informada",
    avaliacao.MOTIVO_ESQUEMA_INCOMPLETO: "Esquema incompleto",
    avaliacao.MOTIVO_NENHUM_DA_DIRETRIZ: "Antibiótico fora da diretriz",
    avaliacao.MOTIVO_NAO_RECOMENDADO: "Antibiótico não recomendado",
    avaliacao.MOTIVO_SEM_INDICACAO: "Sem indicação de antimicrobiano",
    avaliacao.MOTIVO_FORA_DO_CENARIO: "Fora do cenário clínico",
    MOTIVO_LLM: "Decidido pela LLM",
}
# Linhas antigas (job legado): categoria pela 1ª palavra-chave da justificativa, na ordem do portal antigo.
CATEGORIA_POR_PALAVRA = (
    (("DOSAGEM", "DOSE"), "Posologia divergente"),
    (("DURACAO", "TEMPO", "DIAS"), "Duração incorreta"),
    (("DIRETRIZ", "PROTOCOLO", "ANTIMICROBIANO", "INDICACAO"), "Antibiótico fora da diretriz"),
    (("TOPOGRAFIA", "SITIO", "FOCO"), "Topografia / foco"),
)
OUTROS = "Outros motivos"

# JUSTIFICATIVA_AUDITOR → categoria, por gravidade (o primeiro trecho que casar vence).
CATEGORIA_AUDITOR = (
    (("INDICACAO",), "Indicação inadequada"),
    (("POSOLOGIA",), "Posologia inadequada"),
    (("VIA", "ADMINISTRACAO"), "Via de administração inadequada"),
    (("DURACAO",), "Duração de tratamento inadequada"),
    (("JUSTIFICATIVA", "INCOMPLETA"), "Justificativa incompleta"),
)


def normalizar(texto):
    """Maiúsculas, sem acento e sem espaços nas pontas; None para vazio."""
    if texto is None or (isinstance(texto, float) and pd.isna(texto)):
        return None
    sem_acento = unicodedata.normalize("NFKD", str(texto)).encode("ASCII", "ignore").decode("ASCII")
    return sem_acento.strip().upper() or None


def _palavras(texto):
    for separador in "-_|/.,;:()":
        texto = texto.replace(separador, " ")
    return set(texto.split())


def padronizar_veredito(valor):
    """Conforme / Parcialmente Conforme / Não Conforme / Não Avaliado para os formatos do motor e do auditor
    ("CONFORME", "3||NÃO CONFORMIDADE", "2 - Parcial", "SEM REGRA"...)."""
    texto = normalizar(valor)
    if texto is None or texto.replace("_", " ") in SEM_DECISAO:
        return NAO_AVALIADO
    codigo = texto.split("|")[0].split("-")[0].strip()
    if codigo in CODIGOS:
        return CODIGOS[codigo]
    palavras = _palavras(texto)
    if any(p.startswith("PARCIAL") for p in palavras):
        return PARCIAL
    if palavras & PALAVRAS_NEGATIVAS:
        return NAO_CONFORME
    if palavras & PALAVRAS_POSITIVAS:
        return CONFORME
    return NAO_AVALIADO


def tem_sepse(valor):
    return normalizar(valor) in VERDADEIROS


def categorizar_motivo(motivo_motor, justificativa):
    """Categoria do motivo de não conformidade do motor: MOTIVO_MOTOR (motor novo) ou palavra-chave
    da justificativa (job legado)."""
    if isinstance(motivo_motor, str) and motivo_motor in CATEGORIA_POR_MOTIVO:
        return CATEGORIA_POR_MOTIVO[motivo_motor]
    texto = normalizar(justificativa)
    if texto is None:
        return OUTROS
    for trechos, categoria in CATEGORIA_POR_PALAVRA:
        if any(t in texto for t in trechos):
            return categoria
    return OUTROS


def categorizar_motivo_auditor(justificativa):
    texto = normalizar(justificativa)
    if texto is None:
        return "Não especificado"
    for trechos, categoria in CATEGORIA_AUDITOR:
        if all(t in texto for t in trechos):
            return categoria
    return OUTROS


def nome_versao(versao):
    """'v2 · Motor ia-stw' a partir do número gravado em VERSAO_MOTOR."""
    if versao is None or pd.isna(versao):
        return VERSAO_DESCONHECIDA
    numero = int(versao)
    return f"v{numero} · {NOMES_VERSAO.get(numero, 'Regras Automatizadas')}"


def versoes(df):
    """Números de VERSAO_MOTOR presentes no DataFrame, em ordem."""
    if COL_VERSAO not in df:
        return []
    return sorted(int(v) for v in df[COL_VERSAO].dropna().unique())


def resumo_por_versao(df):
    """Uma linha por versão do motor: casos, distribuição dos vereditos e convergência com o auditor."""
    if COL_VERSAO not in df:
        return pd.DataFrame()
    linhas = []
    for versao, grupo in df.groupby(COL_VERSAO, sort=True):
        resumo = resumo_convergencia(grupo)
        avaliados = grupo[grupo["_IA"] != NAO_AVALIADO]
        linha = {"Versão das Regras Automatizadas": nome_versao(versao), "Casos": resumo["total"],
                 "Diretrizes": ", ".join(sorted(grupo[COL_DIRETRIZ].dropna().astype(str).unique()))
                 if COL_DIRETRIZ in grupo else ""}
        for classe in CLASSES:
            linha[classe] = percentual(int((avaliados["_IA"] == classe).sum()), len(avaliados))
        linha["Avaliados pelos dois"] = resumo["comparaveis"]
        linha["Convergência com o auditor"] = percentual(resumo["convergentes"], resumo["comparaveis"])
        linhas.append(linha)
    return pd.DataFrame(linhas)


def preparar(df):
    """Acrescenta as colunas derivadas usadas em métricas, filtros e gráficos."""
    df = df.copy()
    df[COL_NOME_VERSAO] = df[COL_VERSAO].map(nome_versao) if COL_VERSAO in df else VERSAO_DESCONHECIDA
    df["_IA"] = df[COL_IA].map(padronizar_veredito) if COL_IA in df else NAO_AVALIADO
    df["_AUDITOR"] = df[COL_AUDITOR].map(padronizar_veredito) if COL_AUDITOR in df else NAO_AVALIADO
    df["_SEPSE"] = df[COL_SEPSE].map(tem_sepse) if COL_SEPSE in df else False
    motivo = df[COL_MOTIVO] if COL_MOTIVO in df else pd.Series(None, index=df.index)
    justificativa = df[COL_IA_JUSTIFICATIVA] if COL_IA_JUSTIFICATIVA in df else pd.Series(None, index=df.index)
    df["_MOTIVO"] = [categorizar_motivo(m, j) for m, j in zip(motivo, justificativa)]
    df["_MOTIVO_AUDITOR"] = (df[COL_AUDITOR_JUSTIFICATIVA].map(categorizar_motivo_auditor)
                             if COL_AUDITOR_JUSTIFICATIVA in df else "Não especificado")
    if COL_FICTICIO not in df:
        df[COL_FICTICIO] = False
    return df


def comparaveis(df):
    """Casos em que o motor e o auditor deram veredito."""
    return df[(df["_IA"] != NAO_AVALIADO) & (df["_AUDITOR"] != NAO_AVALIADO)]


def resumo_convergencia(df):
    """Totais de convergência entre o motor e o auditor, só entre os casos comparáveis."""
    base = comparaveis(df)
    iguais = base[base["_IA"] == base["_AUDITOR"]]
    return {
        "total": len(df),
        "comparaveis": len(base),
        "convergentes": len(iguais),
        "divergentes": len(base) - len(iguais),
        "por_classe": {classe: int((iguais["_IA"] == classe).sum()) for classe in CLASSES},
        "sepse": int(df["_SEPSE"].sum()),
    }


def percentual(parte, total):
    return f"{parte} ({parte / total:.1%})" if total else f"{parte} (—)"


def aplicar_filtros(df, filtros):
    """Aplica o dicionário de filtros montado pela tela; chaves ausentes ou vazias não filtram."""
    def contem(coluna, texto):
        return df[coluna].astype(str).str.contains(texto, case=False, na=False, regex=False)

    mascara = pd.Series(True, index=df.index)
    if filtros.get("diretrizes"):
        mascara &= df[COL_DIRETRIZ].isin(filtros["diretrizes"])
    if filtros.get("versoes"):
        mascara &= df[COL_VERSAO].isin(filtros["versoes"])
    if filtros.get("nome") and COL_NOME in df:
        mascara &= contem(COL_NOME, filtros["nome"].strip())
    if filtros.get("codigo"):
        codigo = filtros["codigo"].strip()
        mascara &= contem(COL_ATENDIMENTO, codigo) | contem(COL_PACIENTE, codigo)
    if filtros.get("sepse") == "Com sepse":
        mascara &= df["_SEPSE"]
    elif filtros.get("sepse") == "Sem sepse":
        mascara &= ~df["_SEPSE"]
    for chave, coluna in (("unidades", COL_UNIDADE), ("andares", COL_ANDAR), ("topografias", COL_TOPOGRAFIA),
                          ("vereditos_ia", "_IA"), ("vereditos_auditor", "_AUDITOR")):
        if filtros.get(chave) and coluna in df:
            mascara &= df[coluna].isin(filtros[chave])
    if COL_DATA in df:
        datas = pd.to_datetime(df[COL_DATA], errors="coerce").dt.date
        if filtros.get("data_inicio"):
            mascara &= datas >= filtros["data_inicio"]
        if filtros.get("data_fim"):
            mascara &= datas <= filtros["data_fim"]
    return df[mascara]
