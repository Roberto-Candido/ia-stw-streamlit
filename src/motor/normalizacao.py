"""
Normalização de nomes de medicamentos e de posologia (dose, frequência,
duração, via), compartilhada pelo motor legado e pelo motor gerado.

Sem essa camada, "2g" ≠ "2 g", "8/8 horas" ≠ "8 horas", "CEFTRIAXONA" ≠
"Ceftriaxona" e "CEFEPIMA" ≠ "Cefepime" — e a auditoria diverge por formato,
não por conteúdo clínico.
"""

import math
import re
import unicodedata

# ─── Nomes de medicamentos ────────────────────────────────────────────────────

# Grafias alternativas → nome canônico (já normalizado: sem acento, maiúsculo).
_SINONIMOS = {
    "CEFEPIME": "CEFEPIMA",
    "TAZOCIN": "PIPERACILINA + TAZOBACTAM",
    "PIPERACILINA TAZOBACTAM": "PIPERACILINA + TAZOBACTAM",
    "PIPERACILINA E TAZOBACTAM": "PIPERACILINA + TAZOBACTAM",
    "PIP-TAZO": "PIPERACILINA + TAZOBACTAM",
    "PIPTAZO": "PIPERACILINA + TAZOBACTAM",
    "AMPICILINA SULBACTAM": "AMPICILINA + SULBACTAM",
    "AMPICILINA E SULBACTAM": "AMPICILINA + SULBACTAM",
    "AMOXICILINA CLAVULANATO": "AMOXICILINA + CLAVULANATO",
    "SMX-TMP": "SULFAMETOXAZOL + TRIMETOPRIMA",
    "SMX + TMP": "SULFAMETOXAZOL + TRIMETOPRIMA",
    "BACTRIM": "SULFAMETOXAZOL + TRIMETOPRIMA",
    "BENZILPENICILIN": "BENZILPENICILINA",
    "BENZILPENICILIN BENZATINA": "BENZILPENICILINA BENZATINA",
    "POLIMIXINA B": "POLIMIXINA",
}


def sem_acento(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c)
    )


def _vazio(valor) -> bool:
    if valor is None:
        return True
    if isinstance(valor, float) and math.isnan(valor):
        return True
    return isinstance(valor, str) and not valor.strip()


def normalizar_nome_medicamento(nome) -> str | None:
    """'Piperacilina/Tazobactam ' → 'PIPERACILINA + TAZOBACTAM'. Vazio → None."""
    if _vazio(nome):
        return None
    texto = sem_acento(str(nome)).upper().strip()
    texto = re.sub(r"\s*[+/]\s*", " + ", texto)  # "A+B", "A/B" → "A + B"
    texto = re.sub(r"\s+", " ", texto)
    return _SINONIMOS.get(texto, texto)


# Classes citadas pelas diretrizes ("não iniciar fluoroquinolonas") → medicamentos.
_CLASSES = {
    "FLUOROQUINOLONA": ["CIPROFLOXACINO", "LEVOFLOXACINO", "NORFLOXACINO", "MOXIFLOXACINO", "OFLOXACINO"],
    "FLUORQUINOLONA": ["CIPROFLOXACINO", "LEVOFLOXACINO", "NORFLOXACINO", "MOXIFLOXACINO", "OFLOXACINO"],
    "QUINOLONA": ["CIPROFLOXACINO", "LEVOFLOXACINO", "NORFLOXACINO", "MOXIFLOXACINO", "OFLOXACINO"],
    "CARBAPENEM": ["MEROPENEM", "IMIPENEM", "ERTAPENEM"],
    "AMINOGLICOSIDEO": ["AMICACINA", "GENTAMICINA"],
    "GLICOPEPTIDEO": ["VANCOMICINA", "TEICOPLANINA"],
}


def expandir_classe(nome) -> list[str]:
    """'Fluoroquinolonas' → ['CIPROFLOXACINO', ...]; um medicamento → [ele mesmo]."""
    norm = normalizar_nome_medicamento(nome)
    if not norm:
        return []
    singular = re.sub(r"S$", "", norm)
    return list(_CLASSES.get(singular, [norm]))


def componentes_medicamento(nome: str) -> list[str]:
    """Componentes de um esquema combinado escrito como um só nome.
    'MEROPENEM + AMICACINA' → ['MEROPENEM', 'AMICACINA']."""
    norm = normalizar_nome_medicamento(nome) or ""
    return [p.strip() for p in norm.split(" + ") if p.strip()]


# ─── Posologia ────────────────────────────────────────────────────────────────

_NUM = r"\d+(?:[.,]\d+)?"


def _num(txt: str) -> float:
    return float(txt.replace(",", "."))


def _texto(valor) -> str:
    return re.sub(r"\s+", " ", sem_acento(str(valor)).lower()).strip()


def _intervalo(texto: str) -> tuple[float, float] | None:
    """'5 a 7' / '5-7' / '5–7' / '7' → (mín, máx)."""
    m = re.search(rf"({_NUM})\s*(?:a|-|–|ate|/)\s*({_NUM})", texto)
    if m:
        a, b = _num(m.group(1)), _num(m.group(2))
        return (min(a, b), max(a, b))
    m = re.search(_NUM, texto)
    if m:
        v = _num(m.group(0))
        return (v, v)
    return None


def normalizar_dose(valor):
    """Dose em gramas como intervalo (mín, máx), ou ('mg/kg', mín, máx) para dose
    por peso. Números sem unidade são lidos como gramas (convenção de `dose_em_g`)."""
    if _vazio(valor):
        return None
    if isinstance(valor, (int, float)):
        return (float(valor), float(valor))
    t = _texto(valor).replace("–", "-")
    if "mg/kg" in t:
        iv = _intervalo(t)
        return ("mg/kg",) + iv if iv else t
    iv = _intervalo(t)
    if iv is None:
        return t
    if re.search(r"\d\s*mg\b", t) and not re.search(r"\d\s*g\b", t):
        iv = (iv[0] / 1000, iv[1] / 1000)
    return (round(iv[0], 6), round(iv[1], 6))


def normalizar_frequencia(valor):
    """Intervalo entre doses em horas (6/6h → 6, 4x/dia → 6, 1x ao dia → 24),
    'UNICA' para dose única, ou o texto normalizado se não reconhecido."""
    if _vazio(valor):
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    t = _texto(valor)
    if "unica" in t:
        return "UNICA"
    m = re.search(rf"({_NUM})\s*/\s*({_NUM})\s*h", t)  # 8/8h, 8/8 horas
    if m:
        return _num(m.group(2))
    m = re.search(rf"({_NUM})\s*x\s*(?:/|ao|por)?\s*dia", t)  # 4x/dia, 1x ao dia
    if m:
        return 24 / _num(m.group(1))
    m = re.search(rf"(?:cada|q)\s*({_NUM})\s*(?:h|hora)", t)  # a cada 8h, q8h
    if m:
        return _num(m.group(1))
    m = re.search(rf"({_NUM})\s*(?:h\b|hora)", t)  # 8 horas, 8h
    if m:
        return _num(m.group(1))
    m = re.search(rf"({_NUM})\s*dias?\b", t)  # "1 dias" (regras.json) = 1x/dia
    if m:
        return 24 * _num(m.group(1))
    if re.search(r"/\s*dia|ao dia|por dia|diari", t):
        return 24.0
    return t


def normalizar_duracao(valor):
    """Duração em dias como intervalo (mín, máx). 'dose única' → (1, 1)."""
    if _vazio(valor):
        return None
    if isinstance(valor, (int, float)):
        return (float(valor), float(valor))
    t = _texto(valor)
    if "unica" in t:
        return (1.0, 1.0)
    iv = _intervalo(t)
    if iv is None:
        return t
    if "seman" in t:
        iv = (iv[0] * 7, iv[1] * 7)
    return iv


_VIAS = {
    "EV": "EV", "IV": "EV", "ENDOVENOSA": "EV", "INTRAVENOSA": "EV", "VENOSA": "EV",
    "VO": "VO", "ORAL": "VO", "VIA ORAL": "VO",
    "IM": "IM", "INTRAMUSCULAR": "IM",
}


def normalizar_via(valor):
    """'VO - ORAL' (formato do SoulMV) → 'VO', 'EV - ENDOVENOSA' → 'EV', 'IV' → 'EV'. Via não reconhecida
    ('SNE - SONDA NASOENTERICA') fica como texto normalizado."""
    if _vazio(valor):
        return None
    t = sem_acento(str(valor)).upper().strip()
    for parte in (t, *(p.strip() for p in t.split(" - "))):
        if parte in _VIAS:
            return _VIAS[parte]
    return t


_NORMALIZADORES = {
    "dose_em_g": normalizar_dose,
    "frequência": normalizar_frequencia,
    "duração": normalizar_duracao,
    "via": normalizar_via,
}


def _dentro(recebido, esperado) -> bool:
    """Intervalo recebido contido no esperado (com tolerância numérica)."""
    eps = 1e-6
    return esperado[0] - eps <= recebido[0] and recebido[1] <= esperado[1] + eps


def comparar_campo_posologia(campo: str, esperado, recebido) -> bool:
    """True se o valor prescrito atende à diretriz neste campo.

    Diretriz sem valor (None) não restringe o campo. Faixas da diretriz
    ("5 a 7 dias", "15-20 mg/kg") aceitam qualquer prescrição dentro da faixa.
    """
    if _vazio(esperado):
        return True
    norm = _NORMALIZADORES.get(campo)
    if norm is None:
        return _texto(esperado) == _texto(recebido) if not _vazio(recebido) else False
    e, r = norm(esperado), norm(recebido)
    if r is None:
        return False
    if isinstance(e, tuple) and isinstance(r, tuple):
        if e[0] == "mg/kg" or r[0] == "mg/kg":
            return e[0] == r[0] == "mg/kg" and _dentro(r[1:], e[1:])
        return _dentro(r, e)
    if isinstance(e, float) and isinstance(r, float):
        return abs(e - r) < 1e-6
    return e == r
