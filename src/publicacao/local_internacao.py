"""
Interpretação do campo LC_INTERNACAO (ex.: "312 UTI ADULTO 3º ANDAR, LEITO 05").

Reproduz _parse_location_string do job legado (veredict-engine/job_main.py) para que as linhas
do ia-stw e as do job tenham os mesmos valores nas colunas LOCAL_INTERNACAO_* e
TIPO_UNIDADE_CATEGORIA, que o portal usa nos filtros de local e andar.
"""
import re

from src.motor.dataset import para_texto

CAMPO = "LC_INTERNACAO"
OUTRO = "OUTRO"

CODIGO = re.compile(r"^(\d+)\s+")
LEITO = re.compile(r"LEITO\s+(.+)", re.IGNORECASE)
ANDAR = re.compile(r"(\d+)[ºo°]\s*ANDAR", re.IGNORECASE)

# Primeira que casar vence; a ordem é a do job legado.
CATEGORIAS = (
    ("UTI", ("UTI", "UCI")),
    ("ENFERMARIA", ("ENFERMARIA",)),
    ("PS", ("PS", "PRONTO SOCORRO", "PRONTO-SOCORRO")),
)


def vazio():
    return {
        "LOCAL_INTERNACAO_COMPLETO": None,
        "LOCAL_INTERNACAO_CODIGO": None,
        "LOCAL_INTERNACAO_TIPO": None,
        "LOCAL_INTERNACAO_ANDAR": None,
        "LOCAL_INTERNACAO_ANDAR_NUMERO": None,
        "LOCAL_INTERNACAO_LEITO": None,
        "TIPO_UNIDADE_CATEGORIA": OUTRO,
    }


def interpretar(texto):
    """Colunas LOCAL_INTERNACAO_* e TIPO_UNIDADE_CATEGORIA a partir do texto do local."""
    texto = para_texto(texto)
    if texto is None or texto.lower() in ("nan", "none"):
        return vazio()

    principal, _, resto = texto.partition(",")
    principal = principal.strip()
    codigo = CODIGO.match(texto)
    andar = ANDAR.search(principal)
    tipo = _tipo(principal, andar) if codigo else None

    return {
        "LOCAL_INTERNACAO_COMPLETO": texto,
        "LOCAL_INTERNACAO_CODIGO": codigo.group(1) if codigo else None,
        "LOCAL_INTERNACAO_TIPO": tipo,
        "LOCAL_INTERNACAO_ANDAR": andar.group(0).upper() if andar else None,
        "LOCAL_INTERNACAO_ANDAR_NUMERO": int(andar.group(1)) if andar else None,
        "LOCAL_INTERNACAO_LEITO": _leito(resto),
        "TIPO_UNIDADE_CATEGORIA": categorizar(tipo),
    }


def categorizar(tipo):
    # Busca por trecho, como no job: "PS" também casa dentro de outras palavras.
    tipo = (tipo or "").upper()
    for categoria, trechos in CATEGORIAS:
        if any(t in tipo for t in trechos):
            return categoria
    return OUTRO


def _tipo(principal, andar):
    tipo = CODIGO.sub("", principal)
    if andar:
        tipo = ANDAR.sub("", tipo)
    return re.sub(r"\s+", " ", tipo).strip().rstrip(",").strip() or None


def _leito(resto):
    # O job considera só o trecho entre a 1ª e a 2ª vírgula.
    trecho = resto.split(",")[0].strip()
    if not trecho:
        return None
    leito = LEITO.search(trecho)
    return leito.group(1).strip() if leito else trecho
