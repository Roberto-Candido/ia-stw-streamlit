"""
Carga dos dados do portal.

Origem de cada parte (variáveis de ambiente), separadas pela versão do motor:
  PORTAL_MOSTRAR_LEGADO  nao (padrão) → esconde a versão 1 (motor legado) no painel e na avaliação; a
                                        PORTAL_FONTE_ITU é ignorada e o portal não precisa de banco
                                        se PORTAL_FONTE_NOVAS=ficticio
                         sim          → mostra a ITU do legado ao lado da ITU do ia-stw
  PORTAL_FONTE_ITU    mysql (padrão)  → ITU do job legado (VERSAO_MOTOR = 1) lida de CCIH_AUDITORIA_PROCESSADA
                      ficticio        → ITU fictícia marcada como versão 1 (desenvolvimento sem banco)
  PORTAL_FONTE_NOVAS  ficticio (padrão) → todas as diretrizes do ia-stw, inclusive a ITU (VERSAO_MOTOR = 2),
                                          com dados fictícios (portal/ficticios.py)
                      mysql           → linhas publicadas pelo ia-stw (VERSAO_MOTOR = 2) no banco

Conexão: as variáveis MYSQL_* e o TLS de src/publicacao/repositorio_mysql.py. O portal só faz SELECT.
Funciona com a tabela antes da migração 001 (sem DIRETRIZ/VERSAO_MOTOR): as linhas são do job legado,
então valem ITU / versão 1.
"""
import json
import os

import pandas as pd

from portal import ficticios
from portal.dominio import COL_DIRETRIZ, COL_FICTICIO, COL_VERSAO
from src.motor.diretrizes import DIRETRIZES
from src.publicacao import repositorio_mysql
from src.publicacao.linha_auditoria import VERSAO_LEGADO, VERSAO_MOTOR

MYSQL, FICTICIO = "mysql", "ficticio"
SIM, NAO = ("sim", "s", "true", "1"), ("nao", "não", "n", "false", "0")
ITU = "ITU"
TABELA_EVOLUCAO = "EVOLUCAO_PACIENTE"
# Coluna usada para ficar com a evolução mais recente de cada atendimento (a primeira que existir).
ORDEM_EVOLUCAO = ("created_at", "updated_at", "dt_evolucao", "id")


class FonteInvalida(ValueError):
    pass


def configuracao(ambiente=None):
    ambiente = os.environ if ambiente is None else ambiente
    fontes = {"itu": (ambiente.get("PORTAL_FONTE_ITU") or MYSQL).lower(),
              "novas": (ambiente.get("PORTAL_FONTE_NOVAS") or FICTICIO).lower()}
    invalidas = {k: v for k, v in fontes.items() if v not in (MYSQL, FICTICIO)}
    if invalidas:
        raise FonteInvalida(f"Fonte inválida {invalidas}: use '{MYSQL}' ou '{FICTICIO}'.")
    return {**fontes, "legado": mostrar_legado(ambiente)}


def mostrar_legado(ambiente=None):
    """PORTAL_MOSTRAR_LEGADO: a versão 1 (motor legado) aparece no portal? Padrão: não."""
    ambiente = os.environ if ambiente is None else ambiente
    valor = (ambiente.get("PORTAL_MOSTRAR_LEGADO") or "nao").strip().lower()
    if valor not in SIM + NAO:
        raise FonteInvalida(f"PORTAL_MOSTRAR_LEGADO inválido: {valor!r}. Use 'sim' ou 'nao'.")
    return valor in SIM


def carregar(ambiente=None):
    """DataFrame com as linhas de todas as diretrizes, conforme a configuração das fontes."""
    fontes = configuracao(ambiente)
    if not fontes["legado"]:
        fontes["itu"] = None
    partes = []
    if MYSQL in (fontes["itu"], fontes["novas"]):
        banco = ler_banco(ambiente)
        manter = []
        if fontes["itu"] == MYSQL:
            manter.append(banco[COL_VERSAO] == VERSAO_LEGADO)
        if fontes["novas"] == MYSQL:
            manter.append(banco[COL_VERSAO] != VERSAO_LEGADO)
        partes.append(banco[pd.concat(manter, axis=1).any(axis=1)].assign(**{COL_FICTICIO: False}))

    if fontes["novas"] == FICTICIO:
        partes.append(_ficticias([d for d in DIRETRIZES if d.casos], VERSAO_MOTOR))
    if fontes["itu"] == FICTICIO:
        partes.append(_ficticias([d for d in DIRETRIZES if d.chave.upper() == ITU and d.casos], VERSAO_LEGADO))
    partes = [parte for parte in partes if not parte.empty]
    return _tipar(pd.concat(partes, ignore_index=True) if partes else pd.DataFrame())


def _ficticias(diretrizes, versao):
    return pd.DataFrame(ficticios.gerar(diretrizes, versao=versao)).assign(**{COL_FICTICIO: True})


def ler_banco(ambiente=None):
    """CCIH_AUDITORIA_PROCESSADA com a evolução do paciente (quando a tabela existir)."""
    import pymysql
    from pymysql.cursors import DictCursor

    tabela = repositorio_mysql.tabela(ambiente)
    conexao = pymysql.connect(**repositorio_mysql.configuracao(ambiente), cursorclass=DictCursor)
    try:
        with conexao.cursor() as cursor:
            cursor.execute(f"SELECT * FROM `{tabela}`")
            df = pd.DataFrame(cursor.fetchall())
            evolucao = _ler_evolucao(cursor)
    finally:
        conexao.close()
    df = completar_identificacao(df)
    return juntar_evolucao(df, evolucao)


def completar_identificacao(df):
    """Antes da migração 001 não há DIRETRIZ/VERSAO_MOTOR: tudo é do job legado (ITU, versão 1)."""
    if COL_DIRETRIZ not in df:
        df[COL_DIRETRIZ] = ITU
    if COL_VERSAO not in df:
        df[COL_VERSAO] = VERSAO_LEGADO
    return df


def _ler_evolucao(cursor):
    cursor.execute("SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                   "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s", (TABELA_EVOLUCAO,))
    colunas = {linha["COLUMN_NAME"].lower() for linha in cursor.fetchall()}
    if not {"cd_atendimento", "texto_da_evolucao"} <= colunas:
        return pd.DataFrame()
    ordem = next((c for c in ORDEM_EVOLUCAO if c in colunas), "cd_atendimento")
    fonte = ", tipo_fonte_antibiotico" if "tipo_fonte_antibiotico" in colunas else ""
    cursor.execute(f"SELECT cd_atendimento, texto_da_evolucao{fonte} FROM `{TABELA_EVOLUCAO}` ORDER BY `{ordem}`")
    return pd.DataFrame(cursor.fetchall())


def ler_parecer_evolucao(texto):
    """(conformidade, justificativa) do JSON gravado pelo patient-evolution-job; (None, None) se não for JSON."""
    if not isinstance(texto, str) or not texto.strip():
        return None, None
    try:
        dados = json.loads(texto)
    except json.JSONDecodeError:
        return None, None
    if not isinstance(dados, dict):
        return None, None
    return dados.get("conformidade"), dados.get("justificativa")


def juntar_evolucao(df, evolucao):
    """Acrescenta o parecer da evolução mais recente de cada atendimento (a última na ordem lida)."""
    if evolucao.empty or "CD_ATENDIMENTO" not in df:
        return df
    evolucao = evolucao.assign(cd_atendimento=_codigo(evolucao["cd_atendimento"]))
    evolucao = evolucao.drop_duplicates(subset=["cd_atendimento"], keep="last").copy()
    pareceres = evolucao["texto_da_evolucao"].map(ler_parecer_evolucao)
    evolucao["CRITERIO_CONFORMIDADE_EVOLUCAO"] = [p[0] for p in pareceres]
    evolucao["JUSTIFICATIVA_CONFORMIDADE_EVOLUCAO"] = [p[1] for p in pareceres]
    evolucao = evolucao.drop(columns=["texto_da_evolucao"]).rename(
        columns={"tipo_fonte_antibiotico": "FONTE_EVOLUCAO"})
    # Na EVOLUCAO_PACIENTE o atendimento é texto; na tabela processada, número.
    chave = _codigo(df["CD_ATENDIMENTO"]).rename("cd_atendimento")
    juntado = df.join(chave).merge(evolucao, on="cd_atendimento", how="left")
    return juntado.drop(columns=["cd_atendimento"])


def _codigo(serie):
    return pd.to_numeric(serie, errors="coerce").astype("Int64")


def _tipar(df):
    for coluna in ("DT_ATENDIMENTO", "DT_NASCIMENTO", "DH_DOCUMENTO"):
        if coluna in df:
            df[coluna] = pd.to_datetime(df[coluna], errors="coerce")
    if COL_VERSAO in df:
        df[COL_VERSAO] = pd.to_numeric(df[COL_VERSAO], errors="coerce").astype("Int64")
    return df
