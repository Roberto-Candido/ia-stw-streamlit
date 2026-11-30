"""
Monta a linha de CCIH_AUDITORIA_PROCESSADA a partir de uma linha do dataset pivotado e do
veredito do ia-stw (src.motor.avaliacao.Avaliacao).

O formato segue o job legado (veredict-engine/job_main.py), que é o que o portal atual lê:
  - identificação do paciente/atendimento copiada das colunas de índice do pivot;
  - veredito em CRITERIO_CONFORMIDADE / JUSTIFICATIVA_CONFORMIDADE / METODO_ANALISE;
  - sepse, justificativa do auditor, local de internação e tipo de ficha com as mesmas regras do job.

Colunas da migração infra/mysql/001_diretriz_versao_motor.sql: DIRETRIZ, VERSAO_MOTOR,
LOTE_EXECUCAO, MOTIVO_MOTOR e DETALHES_MOTOR.

Sem I/O: a gravação fica em repositorio_mysql.py.
"""
from datetime import datetime

from src.motor import avaliacao
from src.motor.dataset import COLUNA_AUDITOR, COLUNA_PRESCRITO, para_texto, vazio
from src.motor.fallback_llm import MOTIVO_LLM
from src.publicacao import local_internacao

# Versões do motor gravadas em VERSAO_MOTOR.
VERSAO_LEGADO = 1  # job veredict-engine (ITU); preenchida pelo DEFAULT da migração
VERSAO_MOTOR = 2   # este projeto

# Só os vereditos com decisão vão para o portal (o job legado também só grava linhas avaliadas);
# SEM REGRA e SEM RECOMENDAÇÃO apareceriam no portal como "Não Avaliado".
PUBLICAVEIS = avaliacao.DECIDE

METODO = {"regras": "RULES_ENGINE", "llm": "LLM"}

# Copiadas da linha do dataset como estão (as colunas de índice do pivot e as que o job também grava).
COLUNAS_COPIADAS = (
    "CD_PACIENTE", "CD_ATENDIMENTO", "CD_CID", "DT_ATENDIMENTO", "NM_PACIENTE", "TP_SEXO",
    "DT_NASCIMENTO", "CD_PIS_PASEP", "CD_CNS", "DH_DOCUMENTO", "CONFORMIDADE", "DS_CID",
    "CD_DOCUMENTO", "NOME_DO_DOCUMENTO", "DESCRICAO_DO_CAMPO", "VALOR", "CD_EDITOR_REGISTRO",
)
COLUNAS_INTEIRAS = ("CD_PACIENTE", "CD_ATENDIMENTO", "CD_DOCUMENTO")
COLUNAS_DATA = ("DT_ATENDIMENTO", "DT_NASCIMENTO", "DH_DOCUMENTO")

COLUNAS = (
    *COLUNAS_COPIADAS,
    "ANTB1", "TOPOGRAFIA", "AVALIACAO_AUDITOR", "TEM_SEPSE", "JUSTIFICATIVA_AUDITOR",
    *local_internacao.vazio(),
    "TIPO_FICHA", "CRITERIO_CONFORMIDADE", "JUSTIFICATIVA_CONFORMIDADE", "METODO_ANALISE",
    "DIRETRIZ", "VERSAO_MOTOR", "LOTE_EXECUCAO", "MOTIVO_MOTOR", "DETALHES_MOTOR",
)

# Tamanho das colunas VARCHAR/CHAR (DDL do job e da migração): textos maiores são cortados,
# senão o MySQL em modo estrito recusa o lote inteiro.
TAMANHO_MAXIMO = {
    "CD_CID": 10, "NM_PACIENTE": 255, "TP_SEXO": 1, "CD_PIS_PASEP": 20, "CD_CNS": 20,
    "CONFORMIDADE": 100, "ANTB1": 500, "DS_CID": 255, "NOME_DO_DOCUMENTO": 255,
    "DESCRICAO_DO_CAMPO": 255, "CD_EDITOR_REGISTRO": 100, "TOPOGRAFIA": 255,
    "AVALIACAO_AUDITOR": 500, "TEM_SEPSE": 10, "JUSTIFICATIVA_AUDITOR": 255,
    "LOCAL_INTERNACAO_CODIGO": 10, "LOCAL_INTERNACAO_TIPO": 100, "LOCAL_INTERNACAO_ANDAR": 20,
    "LOCAL_INTERNACAO_LEITO": 50, "TIPO_UNIDADE_CATEGORIA": 50, "TIPO_FICHA": 50,
    "CRITERIO_CONFORMIDADE": 100, "METODO_ANALISE": 50, "DIRETRIZ": 40, "LOTE_EXECUCAO": 64,
    "MOTIVO_MOTOR": 100,
}

COLUNA_TOPOGRAFIA = "Topografia resposta"
COLUNA_SEPSE = "Critérios de sepse SIM resposta"
SIM, NAO = "SIM", "NÃO"
VERDADEIROS = ("TRUE", "SIM", "1", "VERDADEIRO", "YES", "S")  # os mesmos do job legado

# Campos booleanos da ficha do auditor; o primeiro marcado vira JUSTIFICATIVA_AUDITOR (prioridade do job).
JUSTIFICATIVAS_AUDITOR = (
    "Posologia inadequada auditor",
    "Indicação inadequada auditor",
    "Duração de tratamento inadequado auditor",
    "Duração de tratamento inadequado",
    "Via de administração inadequada auditor",
    "Justificativa incompleta auditor",
)

# Frase curta em JUSTIFICATIVA_CONFORMIDADE. O portal classifica o motivo pela 1ª palavra-chave
# que achar, nesta ordem: dose → duração/tempo/dias → diretriz/antimicrobiano/indicação →
# topografia/sítio/foco. As frases foram escritas para cair na categoria certa; o texto completo
# vai para DETALHES_MOTOR.
JUSTIFICATIVA_POR_MOTIVO = {
    avaliacao.MOTIVO_POSOLOGIA_DIVERGENTE: "Dose, frequência ou via divergente da diretriz.",
    avaliacao.MOTIVO_POSOLOGIA_NAO_INFORMADA: "Dose ou frequência não informada na prescrição.",
    avaliacao.MOTIVO_ESQUEMA_INCOMPLETO: "Esquema incompleto: antimicrobiano exigido pela diretriz não prescrito.",
    avaliacao.MOTIVO_NENHUM_DA_DIRETRIZ: "Nenhum antimicrobiano prescrito consta na diretriz.",
    avaliacao.MOTIVO_NAO_RECOMENDADO: "Antimicrobiano prescrito não recomendado pela diretriz.",
    avaliacao.MOTIVO_SEM_INDICACAO: "Diretriz sem indicação de antimicrobiano para o cenário.",
    avaliacao.MOTIVO_FORA_DO_CENARIO: "Critérios clínicos do cenário não atendidos.",
    MOTIVO_LLM: "Veredito do fallback por LLM; ver detalhes.",
}

FORMATOS_DATA = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M",
                 "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y", "%Y/%m/%d")


def publicavel(resultado):
    return resultado.status in PUBLICAVEIS


def montar_linha(chave_diretriz, linha, resultado, lote):
    """Linha de CCIH_AUDITORIA_PROCESSADA (dict com as chaves de COLUNAS)."""
    registro = {coluna: linha.get(coluna) for coluna in COLUNAS_COPIADAS}
    registro.update(
        ANTB1=" + ".join(antibioticos_prescritos(linha)) or None,
        TOPOGRAFIA=linha.get(COLUNA_TOPOGRAFIA),
        AVALIACAO_AUDITOR=linha.get(COLUNA_AUDITOR),
        TEM_SEPSE=sepse(linha),
        JUSTIFICATIVA_AUDITOR=justificativa_auditor(linha),
        TIPO_FICHA=tipo_ficha(linha),
        CRITERIO_CONFORMIDADE=resultado.status,
        JUSTIFICATIVA_CONFORMIDADE=justificativa(resultado),
        METODO_ANALISE=METODO[resultado.origem],
        DIRETRIZ=chave_diretriz.upper(),
        VERSAO_MOTOR=VERSAO_MOTOR,
        LOTE_EXECUCAO=lote,
        MOTIVO_MOTOR=resultado.motivo,
        DETALHES_MOTOR="\n".join(resultado.detalhes) or None,
    )
    registro.update(local_internacao.interpretar(linha.get(local_internacao.CAMPO)))
    return _normalizar(registro)


def antibioticos_prescritos(linha):
    """Texto de cada antibiótico prescrito (ou o nome extraído), como o job grava em ANTB1."""
    nomes = []
    for i, coluna in COLUNA_PRESCRITO.items():
        nome = para_texto(linha.get(coluna)) or para_texto(linha.get(f"ANTIBIOTICO EXTRAIDO {i}"))
        if nome:
            nomes.append(nome)
    return nomes


def verdadeiro(valor):
    return valor is True or (not vazio(valor) and str(valor).strip().upper() in VERDADEIROS)


def sepse(linha):
    return SIM if verdadeiro(linha.get(COLUNA_SEPSE)) else NAO


def justificativa_auditor(linha):
    return next((campo for campo in JUSTIFICATIVAS_AUDITOR if verdadeiro(linha.get(campo))), None)


def tipo_ficha(linha):
    # O pivot não traz NOME_DO_DOCUMENTO; a avaliação geral só existe na ficha do auditor.
    return "AUDITOR" if not vazio(linha.get(COLUNA_AUDITOR)) else "PRESCRITOR"


def justificativa(resultado):
    if resultado.motivo in JUSTIFICATIVA_POR_MOTIVO:
        return JUSTIFICATIVA_POR_MOTIVO[resultado.motivo]
    return avaliacao.MENSAGEM_CLASSIFICACAO.get(resultado.status, resultado.motivo)


def para_data_mysql(valor):
    """'AAAA-MM-DD HH:MM:SS' ou None (mesmos formatos aceitos pelo job)."""
    if isinstance(valor, datetime):
        return valor.strftime(FORMATOS_DATA[0])
    texto = para_texto(valor)
    if texto is None:
        return None
    for formato in FORMATOS_DATA:
        try:
            data = datetime.strptime(texto, formato)
        except ValueError:
            continue
        return data.strftime(FORMATOS_DATA[0])
    return None


def para_inteiro(valor):
    texto = para_texto(valor)
    return None if texto is None else int(float(texto))


def _normalizar(registro):
    normalizado = {}
    for coluna in COLUNAS:
        valor = registro.get(coluna)
        if vazio(valor):
            valor = None
        elif coluna in COLUNAS_INTEIRAS:
            valor = para_inteiro(valor)
        elif coluna in COLUNAS_DATA:
            valor = para_data_mysql(valor)
        elif coluna in TAMANHO_MAXIMO:
            valor = _texto(valor)[:TAMANHO_MAXIMO[coluna]]
        normalizado[coluna] = valor
    return normalizado


def _texto(valor):
    # O pandas lê códigos numéricos (CNS, CID) como float: 7.0e14 viraria "700000000000000.0".
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()
