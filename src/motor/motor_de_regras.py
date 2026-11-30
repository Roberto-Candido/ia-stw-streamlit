import re

from src.motor.normalizacao import (
    comparar_campo_posologia,
    componentes_medicamento,
    expandir_classe,
    normalizar_nome_medicamento,
)


def _evaluate_range_condition(value, condition_str):
    """Avalia condições numéricas como '<50', '>=50', '>18'."""
    match = re.match(r'([<>]=?)(\d+(?:\.\d+)?)', condition_str)
    if not match:
        return False
    op, threshold = match.group(1), float(match.group(2))
    try:
        value = float(value)
    except (TypeError, ValueError):
        return False
    if op == '<':  return value < threshold
    if op == '>':  return value > threshold
    if op == '<=': return value <= threshold
    if op == '>=': return value >= threshold
    return False


_VERDADEIROS = ("true", "sim")
_FALSOS = ("false", "não", "nao")


def _normalizar_booleano(valor):
    """'true'/'false' e 'SIM'/'NÃO' (em qualquer capitalização) equivalem ao booleano correspondente.

    O mesmo campo do paciente às vezes serve tanto de `branching_field` (onde a
    convenção usa a string "true"/"false" como chave de `values`) quanto de
    critério repetido na folha (onde a convenção usa o booleano JSON true/false).
    O dataset, por sua vez, traz campos como PASSAGEM_EM_UTI em "SIM"/"NÃO".
    Sem essa normalização, os formatos do mesmo valor não bateriam entre si.
    """
    if isinstance(valor, str):
        v = valor.strip().lower()
        if v in _VERDADEIROS:
            return True
        if v in _FALSOS:
            return False
    return valor


# Critério numérico da diretriz: ">2", "<= 48", ">= 38 semanas"...
_PADRAO_COMPARACAO = re.compile(r"^\s*(<=|>=|≤|≥|<|>)\s*(\d+(?:[.,]\d+)?)")


def _como_numero(valor):
    if isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    if isinstance(valor, str):
        try:
            return float(valor.strip().replace(",", "."))
        except ValueError:
            return None
    return None


def _valores_equivalentes(esperado, recebido) -> bool:
    # Critério com operador (">2") contra um valor numérico do paciente (5):
    # avalia a comparação em vez de exigir igualdade de texto.
    if isinstance(esperado, str):
        m = _PADRAO_COMPARACAO.match(esperado)
        numero = _como_numero(recebido)
        if m and numero is not None:
            op, limite = m.group(1), float(m.group(2).replace(",", "."))
            return {
                "<": numero < limite, ">": numero > limite,
                "<=": numero <= limite, "≤": numero <= limite,
                ">=": numero >= limite, "≥": numero >= limite,
            }[op]
    return _normalizar_booleano(esperado) == _normalizar_booleano(recebido)


def conferir_condicoes(dados_paciente_extraidos, condicoes):
    """
    Verifica critérios obrigatórios e opcionais (escolha_uma_das_alternativas).

    Retorna:
    - True se todas as condições batem
    - (list_campos_faltantes, dict_campos_incorretos) se algum critério obrigatório falha
    - "none of the alternatives match rules" se nenhuma alternativa opcional bate
    """
    campos_faltantes = []
    campos_incorretos = {}

    required_conditions = condicoes.get("critérios_obrigatórios", {})
    for field_name, expected_value in required_conditions.items():
        if field_name not in dados_paciente_extraidos:
            campos_faltantes.append(field_name)
        else:
            extracted_value = dados_paciente_extraidos[field_name]
            if not _valores_equivalentes(expected_value, extracted_value):
                campos_incorretos[field_name] = (expected_value, extracted_value)

    if campos_faltantes or campos_incorretos:
        return campos_faltantes, campos_incorretos

    if "escolha_uma_das_alternativas" not in condicoes:
        return True

    alternativas = condicoes["escolha_uma_das_alternativas"]
    if not alternativas:
        # Lista vazia significa que não há alternativa a escolher (tratamento
        # fixo ou nenhum medicamento exigido nesta folha) — não é uma condição a falhar.
        return True

    for alt in alternativas:
        for field_name, expected_value in alt.items():
            if not _valores_equivalentes(expected_value, dados_paciente_extraidos.get(field_name)):
                break
        else:
            return True

    return "none of the alternatives match rules"


def check_medicines(doctors_medicines, expected_medicines):
    """
    Valida os medicamentos prescritos contra o tratamento esperado.

    Retorna: (missing_medicines, extra_meds, meds_with_bad_dosages, correct_meds)
    - missing_medicines: dict {med: detalhes_esperados} — medicamentos obrigatórios ausentes
    - extra_meds: list — problemas gerais (ex.: nenhuma alternativa satisfeita, via incorreta)
    - meds_with_bad_dosages: list — medicamentos presentes mas com dose/freq/duração errada
    - correct_meds: dict {med: [dados_paciente, dados_regra]} — medicamentos corretos

    Campos com valor null na regra são ignorados na validação (não obrigatórios).

    Se a regra tiver "sem_indicacao_antimicrobiano": true (a diretriz não recomenda
    antibiótico), qualquer medicamento prescrito gera "sem_indicacao_de_antimicrobiano"
    em extra_meds.
    """
    required_meds = expected_medicines.get("all_required_medicines", {})
    any_one_of = expected_medicines.get("any_one_of_required_medicines", [])
    via_obrigatoria = expected_medicines.get("via_obrigatoria")

    missing_medicines = {}
    extra_meds = []
    meds_with_bad_dosages = []
    correct_meds = {}

    if expected_medicines.get("sem_indicacao_antimicrobiano"):
        if doctors_medicines:
            extra_meds.append("sem_indicacao_de_antimicrobiano")
        return missing_medicines, extra_meds, meds_with_bad_dosages, correct_meds

    for medicine, rules_details in required_meds.items():
        patient_details = doctors_medicines.get(medicine)
        if patient_details is None:
            missing_medicines[medicine] = rules_details
            continue

        bad_fields = [
            field for field, expected_val in rules_details.items()
            if expected_val is not None and patient_details.get(field) != expected_val
        ]
        if bad_fields:
            meds_with_bad_dosages.append(medicine)
        else:
            correct_meds[medicine] = [patient_details, rules_details]

    if any_one_of:
        found_match = False
        for combo_required in _grupos_alternativos(any_one_of):
            combo_ok = True
            for medicine, rules_details in combo_required.items():
                patient_details = doctors_medicines.get(medicine)
                if patient_details is None:
                    combo_ok = False
                    break
                for field, expected_val in rules_details.items():
                    if expected_val is not None and patient_details.get(field) != expected_val:
                        combo_ok = False
                        break
                if not combo_ok:
                    break
            if combo_ok:
                found_match = True
                for medicine, rules_details in combo_required.items():
                    correct_meds[medicine] = [doctors_medicines[medicine], rules_details]
                break
        if not found_match:
            extra_meds.append("none_of_alternatives_matched")

    if via_obrigatoria:
        for med_name, patient_details in doctors_medicines.items():
            if isinstance(patient_details, dict):
                actual_via = patient_details.get("via")
                if actual_via is not None and actual_via != via_obrigatoria:
                    extra_meds.append(f"via_inadequada:{med_name}")

    return missing_medicines, extra_meds, meds_with_bad_dosages, correct_meds


# ─── Auditoria detalhada de medicamentos ──────────────────────────────────────

# Rótulo legível de cada campo da especificação de medicamento. Cobre as
# dimensões auditadas: posologia (dose/frequência), tempo (duração) e via.
_ROTULOS_CRITERIO_MED = {
    "dose_em_g": "Dose",
    "frequência": "Frequência",
    "duração": "Duração (tempo)",
    "via": "Via de administração",
}


# Situação do resultado quando a folha da diretriz não define nenhum
# medicamento exigido (ex.: "não tratar", "guiado por cultura" ou falha da
# extração). Não é conformidade: não há contra o que auditar a prescrição.
SEM_RECOMENDACAO = "SEM RECOMENDAÇÃO MEDICAMENTOSA"


def _grupos_alternativos(alternativas) -> list[dict]:
    """Normaliza `any_one_of_required_medicines` para uma lista de opções, cada
    opção sendo um dict {medicamento: spec} cujos itens são TODOS exigidos.

    Aceita os dois formatos em uso:
      - dict {med: spec}: cada medicamento é uma opção isolada (formato da árvore de ITU);
      - lista de {"all_required_medicines": {...}} ou de {med: spec}: cada
        elemento é uma opção (formato do regras.json manual).
    """
    if not alternativas:
        return []
    if isinstance(alternativas, dict):
        return [{med: spec} for med, spec in alternativas.items()]
    opcoes = []
    for opcao in alternativas:
        if not isinstance(opcao, dict):
            continue
        opcao = opcao.get("all_required_medicines", opcao)
        if opcao:
            opcoes.append(opcao)
    return opcoes


def _nomes_nao_recomendados(valor) -> list[str]:
    """Nomes normalizados, com classes expandidas ('Fluoroquinolonas' → CIPROFLOXACINO, ...)."""
    if not valor:
        return []
    nomes = list(valor) if isinstance(valor, dict) else [v for v in valor if isinstance(v, str)]
    return list(dict.fromkeys(m for n in nomes for m in expandir_classe(n)))


def tem_recomendacao_medicamentosa(tratamento) -> bool:
    """True se o `tratamento_proposto` exige ao menos um medicamento."""
    if not isinstance(tratamento, dict):
        return False
    return bool(tratamento.get("all_required_medicines")) or bool(
        _grupos_alternativos(tratamento.get("any_one_of_required_medicines"))
    )


def _indexar_prescritos(prescritos: dict) -> dict:
    """{nome normalizado: (nome como prescrito, detalhes)}. Um item prescrito
    como combinação ("Meropenem + Amicacina") também é indexado por componente."""
    indice = {}
    for nome, detalhes in (prescritos or {}).items():
        norm = normalizar_nome_medicamento(nome)
        if not norm:
            continue
        indice.setdefault(norm, (nome, detalhes))
        for comp in componentes_medicamento(nome):
            indice.setdefault(comp, (nome, detalhes))
    return indice


def _localizar(nome_regra: str, indice: dict) -> list[str] | None:
    """Chaves do índice de prescritos que satisfazem o medicamento da regra.
    'Meropenem + Amicacina' na regra é satisfeito por MEROPENEM e AMICACINA
    prescritos separadamente."""
    norm = normalizar_nome_medicamento(nome_regra)
    if norm in indice:
        return [norm]
    comps = componentes_medicamento(nome_regra)
    if len(comps) > 1 and all(c in indice for c in comps):
        return comps
    return None


def _detalhes_e_spec(chaves: list[str], spec: dict, indice: dict) -> tuple[dict, dict]:
    """Detalhes prescritos e especificação a auditar para um medicamento localizado.
    Combinação escrita como um só nome na regra e prescrita em partes: a
    especificação é do esquema, não de cada componente — audita só a presença."""
    if len(chaves) > 1:
        return {}, {}
    detalhes = indice[chaves[0]][1]
    return (detalhes if isinstance(detalhes, dict) else {}), spec


def _auditar_um_medicamento(
    nome: str, spec: dict, detalhes, avaliar_posologia: bool = True
) -> tuple[dict, bool]:
    """Compara um medicamento prescrito contra sua especificação na diretriz.
    Retorna (item para `itens`, se está totalmente conforme).

    `detalhes` None = não prescrito. Campos da diretriz com valor None não
    restringem a prescrição (aparecem como "não especificado")."""
    if detalhes is None:
        return {"medicamento": nome, "situacao": "AUSENTE", "criterios": []}, False

    criterios = []
    item_ok = True
    if avaliar_posologia:
        for campo, esperado in (spec or {}).items():
            recebido = detalhes.get(campo) if isinstance(detalhes, dict) else None
            ok = comparar_campo_posologia(campo, esperado, recebido)
            criterios.append({
                "criterio": _ROTULOS_CRITERIO_MED.get(campo, campo),
                "status": "CONFORME" if ok else "DIVERGENTE",
                "esperado": esperado,
                "recebido": recebido,
            })
            if not ok:
                item_ok = False

    return {
        "medicamento": nome,
        "situacao": "DENTRO DA DIRETRIZ" if item_ok else "DIVERGENTE",
        "criterios": criterios,
    }, item_ok


def _auditar_opcao(opcao: dict, indice: dict, avaliar_posologia: bool):
    """Audita um conjunto de medicamentos todos exigidos.
    Retorna (itens, n_ok, n_divergentes, chaves de prescritos usadas)."""
    itens, n_ok, n_div, usados = [], 0, 0, set()
    for med, spec in opcao.items():
        chaves = _localizar(med, indice)
        detalhes = None
        if chaves:
            usados.update(chaves)
            detalhes, spec = _detalhes_e_spec(chaves, spec, indice)
        item, ok = _auditar_um_medicamento(med, spec, detalhes, avaliar_posologia)
        itens.append(item)
        if ok:
            n_ok += 1
        elif item["situacao"] == "DIVERGENTE":
            n_div += 1
    return itens, n_ok, n_div, usados


def auditar_medicamentos(prescritos, tratamento, avaliar_posologia: bool = True,
                         penalizar_extras: bool = True):
    """
    Audita os antibióticos prescritos ao paciente contra o `tratamento_proposto`
    da diretriz, detalhando cada critério por medicamento:
      - se o antibiótico está DENTRO ou FORA da diretriz;
      - para cada campo (dose, frequência, duração, via), se está CONFORME ou DIVERGENTE.

    Nomes são comparados após normalização (acentos, maiúsculas, "+", sinônimos)
    e a posologia por valor (ver `normalizacao.comparar_campo_posologia`).
    `avaliar_posologia=False` audita só a escolha do antibiótico.

    `tratamento_proposto` pode conter:
      - `all_required_medicines`: cada medicamento listado é obrigatório
        individualmente (ex.: terapia combinada). Cada um conta como um grupo.
      - `any_one_of_required_medicines`: alternativas equivalentes, das quais
        QUALQUER UMA satisfaz a exigência. Conta como um único grupo.
      - `optional_medicines`: medicamentos que a diretriz PERMITE acrescentar
        ("o médico poderá associar X"). Não são exigidos nem contam como extra.
      - `not_recommended_medicines`: medicamentos que a diretriz manda NÃO usar
        ("não iniciar fluoroquinolonas empiricamente"). Prescrevê-los impede CONFORME.

    Retorna:
      {
        "itens": [{"medicamento", "situacao", "criterios": [...]}, ...],
        "extras": [str, ...],              # prescritos fora da diretriz
        "nao_recomendados": [str, ...],    # prescritos que a diretriz desaconselha
        "classificacao": "CONFORME" | "PARCIALMENTE CONFORME" | "NÃO CONFORME"
                         | "SEM RECOMENDAÇÃO MEDICAMENTOSA",
      }

    Regras de classificação:
      - SEM RECOMENDAÇÃO MEDICAMENTOSA: a folha não exige nenhum medicamento.
      - CONFORME: todo grupo obrigatório satisfeito, sem antibiótico fora da
        diretriz (se `penalizar_extras`) e sem antibiótico não recomendado.
      - NÃO CONFORME: nenhum grupo obrigatório foi satisfeito nem parcialmente prescrito.
      - PARCIALMENTE CONFORME: caso intermediário (antibiótico certo com
        posologia/via divergente, parte dos grupos ausente, extras ou não recomendados).
    """
    tratamento = tratamento or {}
    indice = _indexar_prescritos(prescritos)
    exigidos = tratamento.get("all_required_medicines", {}) or {}
    opcoes = _grupos_alternativos(tratamento.get("any_one_of_required_medicines"))
    opcionais = tratamento.get("optional_medicines", {}) or {}
    desaconselhados = _nomes_nao_recomendados(tratamento.get("not_recommended_medicines"))

    itens = []
    n_corretos = 0
    n_divergentes = 0
    cobertos: set[str] = set()
    total_grupos = len(exigidos) + (1 if opcoes else 0)

    if exigidos:
        it, ok, div, usados = _auditar_opcao(exigidos, indice, avaliar_posologia)
        itens += it
        n_corretos += ok
        n_divergentes += div
        cobertos |= usados

    if opcoes:
        # Escolhe a melhor opção prescrita: completa e conforme > presente com
        # divergência > ausente. Qualquer medicamento listado em qualquer opção
        # pertence à diretriz (não é "extra").
        melhor = None
        for opcao in opcoes:
            it, ok, div, usados = _auditar_opcao(opcao, indice, avaliar_posologia)
            cobertos |= usados
            chave = (ok == len(opcao), ok + div, ok)
            if melhor is None or chave > melhor[0]:
                melhor = (chave, it, ok == len(opcao), ok + div > 0)
        _, it, completa, presente = melhor
        if presente:
            itens += it
        else:
            nomes = " ou ".join(" + ".join(o) for o in opcoes)
            itens.append({"medicamento": nomes, "situacao": "AUSENTE", "criterios": []})
        if completa:
            n_corretos += 1
        elif presente:
            n_divergentes += 1

    opcional_divergente = False
    for med, spec in opcionais.items():
        chaves = _localizar(med, indice)
        if not chaves:
            continue
        cobertos.update(chaves)
        detalhes, spec = _detalhes_e_spec(chaves, spec, indice)
        item, ok = _auditar_um_medicamento(med, spec, detalhes, avaliar_posologia)
        item["situacao"] = "OPCIONAL NA DIRETRIZ" if ok else "OPCIONAL, DIVERGENTE"
        itens.append(item)
        opcional_divergente |= not ok

    nao_recomendados = []
    for med in desaconselhados:
        chaves = _localizar(med, indice)
        if chaves and not (set(chaves) & cobertos):
            nao_recomendados += [indice[c][0] for c in chaves]
            cobertos.update(chaves)
            itens.append({"medicamento": med, "situacao": "NÃO RECOMENDADO", "criterios": []})

    nomes_cobertos = {indice[c][0] for c in cobertos}
    extras = [m for m in (prescritos or {})
              if m not in nomes_cobertos and normalizar_nome_medicamento(m)]

    if not total_grupos:
        classificacao = SEM_RECOMENDACAO
    elif (n_corretos == total_grupos and not nao_recomendados and not opcional_divergente
          and not (extras and penalizar_extras)):
        classificacao = "CONFORME"
    elif n_corretos == 0 and n_divergentes == 0:
        classificacao = "NÃO CONFORME"  # nenhum grupo obrigatório foi atendido
    else:
        classificacao = "PARCIALMENTE CONFORME"

    return {"itens": itens, "extras": extras, "nao_recomendados": nao_recomendados,
            "classificacao": classificacao}


def encontrar_folha(data, rules):
    """
    Navega recursivamente pela árvore de regras até a folha que se aplica ao paciente.

    Suporta dois tipos de ramificação:
    - branching_field: igualdade de string (ex.: "Topografia resposta").
      Campos booleanos (ex.: "Paciente com cateter venoso central") casam com
      as chaves "SIM"/"NÃO" ou "true"/"false", já que chaves JSON só podem ser string.
    - range_branching_field: comparação numérica (ex.: "IDADE" < 50 vs >= 50)

    Retorna o nó terminal, ou None se nenhum ramo se aplica aos dados fornecidos.
    """
    if "branching_field" in rules:
        field = rules["branching_field"]
        value = data.get(field)
        if isinstance(value, bool):
            chaves = ("SIM", "true") if value else ("NÃO", "false")
            value = next((c for c in chaves if c in rules["values"]), chaves[0])
        next_branch = rules["values"].get(value)
        if next_branch is None:
            return None
        return encontrar_folha(data, next_branch)

    if "range_branching_field" in rules:
        field = rules["range_branching_field"]
        value = data.get(field)
        if value is None:
            return None
        for range_def in rules["ranges"]:
            if _evaluate_range_condition(value, range_def["condition"]):
                return encontrar_folha(data, range_def["branch"])
        return None

    return rules


def check_rules(data, rules):
    """
    Valida os dados do paciente na folha da árvore que se aplica a ele (ver encontrar_folha).

    Retorna o resultado de check_medicines no nó terminal, ou None se nenhuma
    regra se aplica aos dados fornecidos.
    """
    rules = encontrar_folha(data, rules)
    if rules is None:
        return None

    result = conferir_condicoes(data, rules)
    if result is not True:
        return result

    return check_medicines(data.get("antibióticos", {}), rules["tratamento_proposto"])

