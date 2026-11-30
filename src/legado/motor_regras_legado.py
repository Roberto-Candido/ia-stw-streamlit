"""
Motor de regras legado (feito à mão) para ITU e respiratório inferior.

Avalia a ESCOLHA do antibiótico na prescrição inteira (todas as colunas
ANTIBIOTICO EXTRAIDO 1..6), com o mesmo critério de classificação do motor
gerado (`motor_de_regras.auditar_medicamentos`, sem posologia):
  - MEDICAÇÃO CONFORME     : esquema recomendado presente, sem antibiótico fora da regra;
  - PARCIALMENTE CONFORME  : esquema presente + antibiótico extra/não recomendado,
                             ou combinação incompleta;
  - NÃO CONFORME           : nenhum antibiótico do esquema recomendado.

Regras de ITU conforme o MANUAL ITU r3 2023 (seção 5.3, "Tratamento").

Uso:
  python -m src.legado.motor_regras_legado <entrada.csv> <saida.csv> [--sep ';'] [--llm [--llm-max 20]]
  (nomes resolvidos por src/motor/fonte_dados.py: chave no bucket, s3://bucket/chave ou arquivo em DADOS_DIR)
"""

import argparse
import math
from pathlib import Path

import pandas as pd

from src.motor import fonte_dados
from src.motor.motor_de_regras import auditar_medicamentos
from src.motor.normalizacao import normalizar_nome_medicamento

TOPOS_ITU = ("GENITO URINÁRIO BAIXO", "GENITO URINÁRIO ALTO")
TOPO_RI = "RESPIRATÓRIO INFERIOR"

# Diretriz completa enviada à LLM quando o legado não decide (ver aplicar_fallback_llm).
_DIRETRIZES = Path(__file__).resolve().parents[2] / "docs" / "diretrizes_completas"
DOCUMENTO_POR_TOPOGRAFIA = {
    **{topo: _DIRETRIZES / "MANUAL ITU r3 2023.docx" for topo in TOPOS_ITU},
    TOPO_RI: _DIRETRIZES / "MANUAL DE PAV - 09.10.23.docx",
}

# Antibióticos citados nas regras de ITU (lista usada por `resposta_ia`).
lista_emp_itu = [
    'NITROFURANTOÍNA', 'FOSFOMICINA', 'CEFTRIAXONA', 'CEFTAZIDIMA', 'GENTAMICINA',
    'MEROPENEM', 'CEFALEXINA', 'AMICACINA',
]
_LISTA_EMP_ITU_NORM = {normalizar_nome_medicamento(m) for m in lista_emp_itu}

# Pequena diferença de nomes entre o dataset disponível anteriormente e a saída do código pivot_extrator, "ANTIBIOTICO EXTRAIDO" e "ANTIBIOTICO PRESCRITO"
antibioticos_colunas = [
    'ANTIBIOTICO EXTRAIDO 1',
    'ANTIBIOTICO EXTRAIDO 2',
    'ANTIBIOTICO EXTRAIDO 3',
    'ANTIBIOTICO EXTRAIDO 4',
    'ANTIBIOTICO EXTRAIDO 5',
    'ANTIBIOTICO EXTRAIDO 6'
]

FLUOROQUINOLONAS = ['CIPROFLOXACINO', 'LEVOFLOXACINO', 'NORFLOXACINO', 'MOXIFLOXACINO', 'OFLOXACINO']

# Comunitária com fator de risco (internação nos últimos 90 dias, antibiótico
# prévio ou sonda vesical) é tratada como ITU complicada / relacionada à
# assistência, conforme os "fatores de risco para ITU complicada" do manual.
# Antes ela não caía em regra nenhuma (938 prescrições de ITU sem veredito).
# DECISÃO CLÍNICA A VALIDAR com o médico — False restaura o comportamento antigo.
COMUNITARIA_COM_RISCO_COMO_COMPLICADA = True

RESPOSTA_CONFORME = 'MEDICAÇÃO CONFORME'
RESPOSTA_INFECTOLOGISTA = 'avaliação pelo infectologista'


# ─── Normalização da entrada ──────────────────────────────────────────────────

def _bool(valor):
    """True/False a partir de bool, 'True'/'False', 'SIM'/'NÃO', 1/0. Vazio → None.
    PASSAGEM_EM_UTI vem do CSV como 'SIM'/'NÃO'; comparar com False nunca batia."""
    if valor is None or (isinstance(valor, float) and math.isnan(valor)):
        return None
    if isinstance(valor, bool):
        return valor
    if isinstance(valor, (int, float)):
        return bool(valor)
    v = str(valor).strip().upper()
    if v in ('TRUE', 'SIM', 'S', '1'):
        return True
    if v in ('FALSE', 'NÃO', 'NAO', 'N', '0'):
        return False
    return None


def _numero(valor):
    try:
        v = float(valor)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def antibioticos_da_linha(row) -> list[str]:
    """Antibióticos prescritos (normalizados, sem repetição). Células vazias vêm
    do CSV como ' ' (não None) e eram tratadas como antibiótico 'não conforme'."""
    nomes = []
    for col in antibioticos_colunas:
        nome = normalizar_nome_medicamento(row.get(col))
        if nome and nome not in nomes:
            nomes.append(nome)
    return nomes


# ─── Esquemas recomendados ────────────────────────────────────────────────────

def _esquema(alternativas=(), combinacao=(), opcionais=(), nao_recomendados=()):
    """Monta um `tratamento_proposto` no formato do motor gerado."""
    trat = {}
    if combinacao:
        trat['all_required_medicines'] = {m: {} for m in combinacao}
    if alternativas:
        trat['any_one_of_required_medicines'] = {m: {} for m in alternativas}
    if opcionais:
        trat['optional_medicines'] = {m: {} for m in opcionais}
    if nao_recomendados:
        trat['not_recommended_medicines'] = list(nao_recomendados)
    return trat


ESQUEMA_CISTITE_NAO_COMPLICADA = _esquema(alternativas=['NITROFURANTOINA', 'FOSFOMICINA'])
ESQUEMA_CISTITE_COMPLICADA = _esquema(
    alternativas=['CEFTRIAXONA', 'CEFTAZIDIMA', 'GENTAMICINA'],
    nao_recomendados=FLUOROQUINOLONAS,
)
ESQUEMA_PIELO_COMUNITARIA = _esquema(alternativas=['CEFTRIAXONA'])
ESQUEMA_PIELO_ASSISTENCIA = _esquema(alternativas=['MEROPENEM'])
# "o médico PODERÁ iniciar esquema combinado de Meropenem 2g + Amicacina" (internado /
# unidade crítica / múltiplos antibióticos, sem sepse): amicacina é facultativa.
ESQUEMA_PIELO_CRITICO = _esquema(alternativas=['MEROPENEM'], opcionais=['AMICACINA'])
ESQUEMA_PIELO_SEPSE = _esquema(combinacao=['MEROPENEM', 'AMICACINA'])

ESQUEMA_RI_COMUNITARIA = _esquema(
    alternativas=['AMPICILINA + SULBACTAM', 'CEFTRIAXONA'], opcionais=['AZITROMICINA'],
)
ESQUEMA_RI_HOSPITALAR = _esquema(alternativas=['CEFEPIMA', 'PIPERACILINA + TAZOBACTAM'])


def _texto_condicoes(**vas) -> str:
    return ' | '.join(f'{k}: {v}' for k, v in vas.items())


def classificar_linha(row) -> dict | None:
    """Escolhe a regra aplicável à linha. Retorna None se nenhuma regra se aplica,
    ou {coluna_diretriz, diretriz, regra, esquema | None (infectologista)}."""
    topo = row.get('Topografia resposta')
    tipo = row.get('Tipo de infecção resposta')
    dias = _numero(row.get('DIAS_INTERNADO'))
    int90 = _bool(row.get('Internação últimos 90 dias SIM'))
    atb_prev = _bool(row.get('Antibióticos prévios SIM'))
    uti = _bool(row.get('PASSAGEM_EM_UTI'))
    sonda = _bool(row.get('Paciente com sonda vesical de demora'))
    sepse = _bool(row.get('Critérios de sepse SIM resposta'))

    vas = _texto_condicoes(topo=topo, tipo_infec=tipo, dias_internado=dias,
                           internacao_90_sim=int90, antb_previo_sim=atb_prev,
                           sonda_vesical=sonda, passagem_uti=uti, sepse_sim=sepse)
    comunitaria = tipo == 'COMUNITÁRIA'
    hospitalar = tipo == 'HOSPITALAR'
    risco_comunitaria = bool(int90 or atb_prev or sonda)

    if topo == 'GENITO URINÁRIO BAIXO':
        col = 'R1 GENITO URINÁRIO BAIXO - Diretriz'
        if comunitaria and not risco_comunitaria:
            return dict(coluna=col, vas=vas, esquema=ESQUEMA_CISTITE_NAO_COMPLICADA,
                        diretriz='Nitrofurantoína 100 mg 6/6h 3 a 5 dias VO OU Fosfomicina 3 g VO dose única',
                        regra='CISTITE NÃO COMPLICADA | COMUNITÁRIA | SEM INTERNAÇÃO NOS ÚLTIMOS 90 DIAS | SEM ANTIMICROBIANO PRÉVIO | SEM SONDA VESICAL')
        if hospitalar and sepse:
            return dict(coluna=col, vas=vas, esquema=None,
                        diretriz='SEPSE SIM - avaliação pelo infectologista',
                        regra='HOSPITALAR | SEPSE SIM')
        if hospitalar or (comunitaria and COMUNITARIA_COM_RISCO_COMO_COMPLICADA):
            return dict(coluna=col, vas=vas, esquema=ESQUEMA_CISTITE_COMPLICADA,
                        diretriz='Ceftriaxona 2 g/dia 7 dias OU Ceftazidima 2 g 8/8h 7 dias OU '
                                 'Gentamicina 5,1 a 7,1 mg/kg/dia 5 a 7 dias (não iniciar fluoroquinolona empiricamente)',
                        regra='CISTITE COMPLICADA | HOSPITALAR, OU COMUNITÁRIA COM INTERNAÇÃO NOS ÚLTIMOS 90 DIAS / ANTIMICROBIANO PRÉVIO / SONDA VESICAL')
        return None

    if topo == 'GENITO URINÁRIO ALTO':
        col = 'R2 GENITO URINÁRIO ALTO - Diretriz'
        if not (comunitaria or hospitalar):
            return None
        if sepse:
            return dict(coluna=col, vas=vas, esquema=ESQUEMA_PIELO_SEPSE,
                        diretriz='Meropenem 2 g 8/8h infusão prolongada + Amicacina 15-20 mg/kg/dia 7 a 10 dias',
                        regra='PIELONEFRITE | SEPSE / CHOQUE SÉPTICO')
        if comunitaria and not risco_comunitaria:
            return dict(coluna=col, vas=vas, esquema=ESQUEMA_PIELO_COMUNITARIA,
                        diretriz='Ceftriaxona 2 g/dia 7 a 10 dias',
                        regra='PIELONEFRITE SEM DISFUNÇÃO | COMUNITÁRIA | SEM INTERNAÇÃO NOS ÚLTIMOS 90 DIAS | SEM ANTIMICROBIANO PRÉVIO | SEM SONDA VESICAL')
        if comunitaria and not COMUNITARIA_COM_RISCO_COMO_COMPLICADA:
            return None
        if uti or atb_prev:
            return dict(coluna=col, vas=vas, esquema=ESQUEMA_PIELO_CRITICO,
                        diretriz='Meropenem 1 g 8/8h (o médico poderá associar: Meropenem 2 g 8/8h + Amicacina 15-20 mg/kg/dia)',
                        regra='PIELONEFRITE SEM SEPSE | RELACIONADA À ASSISTÊNCIA | PASSAGEM POR UTI OU ANTIMICROBIANO PRÉVIO')
        return dict(coluna=col, vas=vas, esquema=ESQUEMA_PIELO_ASSISTENCIA,
                    diretriz='Meropenem 1 g 8/8h',
                    regra='PIELONEFRITE SEM SEPSE | RELACIONADA À ASSISTÊNCIA')

    if topo == TOPO_RI:
        col = 'R3 RESPIRATÓRIO INFERIOR - Diretriz'
        if comunitaria and (dias is not None and dias <= 2) and not int90 and not atb_prev:
            return dict(coluna=col, vas=vas, esquema=ESQUEMA_RI_COMUNITARIA,
                        diretriz='AMPICILINA + SULBACTAM 3g a cada 6h por 7 dias OU Ceftriaxona 1g a cada 12h por 5 dias + (-) Azitromicina 500 mg 1 x ao dia por 5 dias',
                        regra='COMUNITÁRIA | DIAS_INTERNADO <= 2 | SEM INTERNAÇÃO NOS ULTIMOS 90 DIAS | SEM USO DE ANTIMICROBIANO RECENTE')
        # Mantém o comportamento original (precedência do código antigo, agora
        # explícita): hospitalar internado > 2 dias, OU qualquer origem com
        # internação nos últimos 90 dias / antimicrobiano prévio; sem passagem por UTI.
        risco_hosp = (hospitalar and dias is not None and dias > 2) or bool(int90) or bool(atb_prev)
        if risco_hosp and uti is False:
            if sepse:
                return dict(coluna=col, vas=vas, esquema=None,
                            diretriz='avaliação pelo infectologista',
                            regra='HOSPITALAR OU RISCO | SEPSE SIM | SEM PASSAGEM POR UTI')
            return dict(coluna=col, vas=vas, esquema=ESQUEMA_RI_HOSPITALAR,
                        diretriz='Cefepime 2g a cada 8h por 7 dias OU PIPERACILINA + TAZOBACTAM 4,5g a cada 6h por 7 dias',
                        regra='(HOSPITALAR E DIAS_INTERNADO > 2) OU INTERNAÇÃO NOS ULTIMOS 90 DIAS OU ANTIMICROBIANO PRÉVIO | SEPSE NÃO | SEM PASSAGEM POR UTI')
    return None


_RESPOSTAS = {
    'CONFORME': RESPOSTA_CONFORME,
    'PARCIALMENTE CONFORME': 'PARCIALMENTE CONFORME',
    'NÃO CONFORME': 'NÃO CONFORME',
}


def avaliar_prescricao(antibioticos: list[str], esquema: dict) -> dict:
    """Classifica a prescrição inteira contra o esquema (escolha do antibiótico)."""
    return auditar_medicamentos({a: {} for a in antibioticos}, esquema, avaliar_posologia=False)


# ─── API pública ──────────────────────────────────────────────────────────────

def resposta_ia(source_csv, output_csv, sep=','):
    """Marca, para cada antibiótico de ITU, se ele consta na lista da diretriz."""
    df = fonte_dados.ler_csv(source_csv, sep=sep, low_memory=False)
    for i, row in df.iterrows():
        if row.get('Topografia resposta') not in TOPOS_ITU:
            continue
        for col in antibioticos_colunas:
            atb = normalizar_nome_medicamento(row.get(col))
            if not atb:
                continue
            df.at[i, f'RESPOSTA IA para {col}'] = (
                "CONSTA na diretriz" if atb in _LISTA_EMP_ITU_NORM else "NÃO CONSTA na diretriz"
            )
    fonte_dados.gravar_csv(df, output_csv)
    return df


def motor_regras_legado(df, verbose=False):
    for i, row in df.iterrows():
        topo = row.get('Topografia resposta')
        if topo not in (*TOPOS_ITU, TOPO_RI):
            continue

        df.at[i, 'EMPÍRICO'] = row.get('Empírico')
        df.at[i, 'PACIENTE COM SEPSE'] = row.get('Critérios de sepse SIM resposta')
        df.at[i, 'CREATININA DO PACIENTE'] = row.get('Creatinina resposta')
        df.at[i, 'TIPO DE INFECÇÃO'] = row.get('Tipo de infecção resposta')

        antibioticos = antibioticos_da_linha(row)
        regra = classificar_linha(row)
        if regra is None:
            for col in antibioticos_colunas:
                if normalizar_nome_medicamento(row.get(col)):
                    df.at[i, f'RESPOSTA IA para {col}'] = "CONSTA MAS NÃO BATE COM NENHUMA REGRA"
            continue

        df.at[i, regra['coluna']] = regra['diretriz']
        df.at[i, 'REGRA APLICADA'] = regra['regra']
        df.at[i, 'REGRA APLICADA VAs'] = regra['vas']
        if verbose:
            print(f"paciente: {row.get('CD_PACIENTE')} SE ENQUADRA EM {regra['vas']}")

        if regra['esquema'] is None:
            df.at[i, 'RESPOSTA IA'] = RESPOSTA_INFECTOLOGISTA
            continue

        if not antibioticos:
            df.at[i, 'RESPOSTA IA'] = 'SEM ANTIBIÓTICO PRESCRITO'
            continue

        auditoria = avaliar_prescricao(antibioticos, regra['esquema'])
        df.at[i, 'RESPOSTA IA'] = _RESPOSTAS[auditoria['classificacao']]
        fora = set(auditoria['extras']) | set(auditoria['nao_recomendados'])
        for col in antibioticos_colunas:
            atb = normalizar_nome_medicamento(row.get(col))
            if atb:
                df.at[i, f'RESPOSTA IA para {col}'] = (
                    'NÃO RECOMENDADO' if atb in auditoria['nao_recomendados']
                    else 'NÃO CONSTA' if atb in fora else 'CONSTA'
                )
    return df


def aplicar_fallback_llm(df, fallback):
    """Linhas de ITU/respiratório sem resposta do legado (ou delegadas ao infectologista) são
    decididas pela LLM com a diretriz (src/motor/fallback_llm.py). A resposta da LLM vai para
    'RESPOSTA IA', marcada em 'ORIGEM RESPOSTA IA' = 'LLM', com a justificativa em 'JUSTIFICATIVA LLM'."""
    from src.motor.fallback_llm import INDETERMINADO, dados_clinicos

    for i, row in df.iterrows():
        documento = DOCUMENTO_POR_TOPOGRAFIA.get(row.get('Topografia resposta'))
        resposta = row.get('RESPOSTA IA')
        indefinido = resposta is None or (isinstance(resposta, float) and math.isnan(resposta))             or resposta == RESPOSTA_INFECTOLOGISTA
        if documento is None or not indefinido or not antibioticos_da_linha(row):
            continue
        decisao = fallback.decidir(documento, dados_clinicos(row))
        if decisao is None:  # limite de vereditos da execução
            continue
        df.at[i, 'JUSTIFICATIVA LLM'] = f'{decisao.veredito}: {decisao.regra} — {decisao.justificativa}'
        if decisao.veredito != INDETERMINADO:
            df.at[i, 'RESPOSTA IA'] = _RESPOSTAS[decisao.veredito]
            df.at[i, 'ORIGEM RESPOSTA IA'] = 'LLM'
    return df


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Motor de regras legado (ITU / respiratório inferior)')
    parser.add_argument('entrada', help='CSV com as colunas do pivot_extrator (nome na fonte de dados ou s3://...)')
    parser.add_argument('saida', help='CSV de saída com as respostas do motor (nome na fonte de dados ou s3://...)')
    parser.add_argument('--sep', default=',', help="separador do CSV de entrada (padrão ',')")
    parser.add_argument('--llm', action='store_true', help='decide pela LLM os casos sem resposta do legado')
    parser.add_argument('--llm-max', type=int, default=20, help='máximo de vereditos da LLM (padrão 20)')
    args = parser.parse_args()

    df = fonte_dados.ler_csv(args.entrada, sep=args.sep, low_memory=False)
    df = motor_regras_legado(df)
    if args.llm:
        from src.motor.fallback_llm import FallbackLLM

        fallback = FallbackLLM(max_vereditos=args.llm_max)
        df = aplicar_fallback_llm(df, fallback)
        print(fallback.resumo())
    print(f'Saída gravada em {fonte_dados.gravar_csv(df, args.saida)}')
