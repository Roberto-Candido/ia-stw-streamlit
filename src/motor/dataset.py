"""
Funções genéricas para ler uma linha do dataset pivotado (csvs/df_pivot_last_v1.csv):
conversão de valores e extração dos antibióticos prescritos com a posologia.

Usadas pelo adaptador genérico (src/motor/adaptador.py), que monta o paciente de cada
diretriz a partir do regras/<diretriz>/diretriz.json.

Correções em relação às colunas "ANTIBIOTICO EXTRAIDO N" / "Dose_N_em_g" do extrator legado:
- "AMPICILINA 2 G + SULBACTAM 1 G" é extraída como "AMPICILINA": renomeada para
  "AMPICILINA + SULBACTAM" a partir do texto original da prescrição.
- Antimicrobianos que o extrator não reconhece (ex.: moxifloxacino) são recuperados do texto original.
- Dose_N_em_g = 0 quando a dose foi registrada em frascos (ex.: Dose 1, Apresentação "FA C/3G"):
  a dose é recalculada a partir da apresentação quando a prescrição é de 1 unidade
  (massa do frasco, ou concentração do produto × volume, ex.: metronidazol 5 mg/mL × 100 mL).
"""
import math
import re

# Nomes das colunas mudam a partir do 5º antibiótico.
COLUNA_PRESCRITO = {i: f"Antibiótico prescrito {i}" for i in range(1, 5)}
COLUNA_PRESCRITO.update({5: "Antibiótico prescrito 5 resposta", 6: "Antibiótico prescrito 6 resposta"})
COLUNA_INTERVALO = {i: f"Intervalo {i} resposta" for i in range(1, 5)}
COLUNA_INTERVALO.update({5: "Intervalo resposta 5", 6: "Intervalo resposta 6"})
COLUNA_VIA = {i: f"Via administração atb resposta {i}" for i in range(1, 7)}
COLUNA_DOSE_RESPOSTA = {i: f"Dose {i} resposta" for i in range(1, 6)}
COLUNA_APRESENTACAO = {i: f"Apresentação {i} resposta" for i in range(1, 6)}
COLUNA_APRESENTACAO[6] = "Apresentação resposta 6"

# Antimicrobianos presentes nas diretrizes que o extrator legado não reconhece.
NOMES_NAO_EXTRAIDOS = ["MOXIFLOXACINO", "DOXICICLINA", "CEFALEXINA"]

# Dataset pivotado com o veredito do auditor; nome na fonte de dados (src/motor/fonte_dados.py).
DATASET_PADRAO = "df_pivot_last_v1.csv"

# Veredito do auditor humano, nos mesmos rótulos de src/motor/avaliacao.py.
COLUNA_AUDITOR = "Avaliação Geral da Prescrição"
AUDITOR_PARA_STATUS = {
    "1||CONFORMIDADE TOTAL": "CONFORME",
    "2||CONFORMIDADE PARCIAL": "PARCIALMENTE CONFORME",
    "4||CONFORMIDADE PARCIAL POR INDISPONIBILIDADE DE MEDICAMENTO": "PARCIALMENTE CONFORME",
    "3||NÃO CONFORMIDADE": "NÃO CONFORME",
}

REGEX_APRESENTACAO = re.compile(r"(\d+(?:[.,]\d+)?)\s*(MG|G)\b")
REGEX_CONCENTRACAO = re.compile(r"(\d+(?:[.,]\d+)?)\s*MG/ML")
REGEX_VOLUME = re.compile(r"(\d+(?:[.,]\d+)?)\s*ML\b")


def _numero_regex(match):
    return float(match.group(1).replace(",", "."))


def vazio(valor):
    return valor is None or (isinstance(valor, float) and math.isnan(valor)) or str(valor).strip() == ""


def para_bool(valor):
    if vazio(valor):
        return None
    if isinstance(valor, str):
        return valor.strip().upper() in ("TRUE", "SIM", "S", "1")
    return bool(valor)


def para_texto(valor):
    return None if vazio(valor) else str(valor).strip()


def para_numero(valor):
    return None if vazio(valor) else float(valor)


def formatar_dose(valor):
    if vazio(valor):
        return None
    dose = float(valor)
    return f"{dose:g}g" if dose > 0 else None


def formatar_intervalo(valor):
    """Intervalo em horas (8 → "8 horas"; zero ou negativo → None). O texto do SoulMV
    ("8 EM 8 HORAS - 8/8H (16,24,08)", "1 X AO DIA") segue como está: normalizacao.normalizar_frequencia
    o converte ao comparar com a diretriz."""
    if vazio(valor):
        return None
    try:
        horas = int(float(valor))
    except (TypeError, ValueError):
        return str(valor).strip()
    return f"{horas} horas" if horas > 0 else None


def _nome_antibiotico(linha, i):
    extraido = para_texto(linha.get(f"ANTIBIOTICO EXTRAIDO {i}"))
    prescrito = (para_texto(linha.get(COLUNA_PRESCRITO[i])) or "").upper()
    if extraido == "AMPICILINA" and "SULBACTAM" in prescrito:
        return "AMPICILINA + SULBACTAM"
    if extraido:
        return extraido
    for nome in NOMES_NAO_EXTRAIDOS:
        if nome in prescrito:
            return nome
    return None


def _dose_em_g(linha, i):
    dose = formatar_dose(linha.get(f"Dose_{i}_em_g"))
    if dose or i not in COLUNA_DOSE_RESPOSTA:
        return dose
    unidades = para_numero(linha.get(COLUNA_DOSE_RESPOSTA[i]))
    if unidades != 1:
        return None
    apresentacao = (para_texto(linha.get(COLUNA_APRESENTACAO[i])) or "").upper()
    massa = REGEX_APRESENTACAO.search(apresentacao)
    if massa:
        quantidade = _numero_regex(massa)
        return formatar_dose(quantidade / 1000 if massa.group(2) == "MG" else quantidade)
    # Solução: concentração do produto (ex.: "5 MG/ML") × volume da apresentação (ex.: "FR 100ML").
    concentracao = REGEX_CONCENTRACAO.search((para_texto(linha.get(COLUNA_PRESCRITO[i])) or "").upper())
    volume = REGEX_VOLUME.search(apresentacao)
    if concentracao and volume:
        return formatar_dose(_numero_regex(concentracao) * _numero_regex(volume) / 1000)
    return None


def status_auditor(linha):
    """Veredito do auditor (CONFORME / PARCIALMENTE CONFORME / NÃO CONFORME) ou None."""
    return AUDITOR_PARA_STATUS.get(linha.get(COLUNA_AUDITOR))


def extrair_antibioticos(linha):
    antibioticos = {}
    for i in range(1, 7):
        nome = _nome_antibiotico(linha, i)
        if not nome:
            continue
        detalhes = {
            "dose_em_g": _dose_em_g(linha, i),
            "frequência": formatar_intervalo(linha.get(COLUNA_INTERVALO[i])),
            "duração": None,
            "via": para_texto(linha.get(COLUNA_VIA[i])),
        }
        # Mesmo antibiótico repetido na prescrição: mantém a primeira ocorrência com dose informada.
        if nome not in antibioticos or antibioticos[nome]["dose_em_g"] is None:
            antibioticos[nome] = detalhes
    return antibioticos
