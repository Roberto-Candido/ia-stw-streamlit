"""
Fluxo comum de avaliação das diretrizes que não estão no motor legado.

Cada diretriz tem a sua árvore de regras (regras_*.json); a avaliação é sempre a mesma:

1. `motor_de_regras.encontrar_folha` acha o cenário clínico do paciente na árvore;
2. `motor_de_regras.conferir_condicoes` confere os critérios da folha;
3. `motor_de_regras.auditar_medicamentos` compara a prescrição com o tratamento proposto.

Classificação, no mesmo critério do auditor e do motor legado:
  CONFORME               — esquema da diretriz completo, com a posologia da diretriz
  PARCIALMENTE CONFORME  — antibiótico da diretriz com posologia divergente ou esquema incompleto
  NÃO CONFORME           — nenhum antibiótico da diretriz, paciente fora do cenário da folha
                           ou antimicrobiano prescrito quando a diretriz não o indica
  SEM REGRA              — a árvore não cobre o caso
  SEM RECOMENDAÇÃO MEDICAMENTOSA — a folha não define tratamento contra o qual auditar
  AVALIAÇÃO MÉDICA       — caso extremo que a diretriz (ou a sua leitura) deixa para o médico/NUCIH:
                           folha com "avaliacao_medica": "<motivo>". O motor não decide e o caso não vai
                           para o fallback por LLM nem para o portal como veredito.

Antibiótico prescrito além do esquema não é penalizado (o auditor e o legado também o ignoram);
aparece só nos detalhes, assim como a via fora da exigida pela diretriz.
"""
from dataclasses import dataclass, field

from src.motor.motor_de_regras import SEM_RECOMENDACAO, auditar_medicamentos, conferir_condicoes, encontrar_folha

CONFORME = "CONFORME"
PARCIALMENTE_CONFORME = "PARCIALMENTE CONFORME"
NAO_CONFORME = "NÃO CONFORME"
SEM_REGRA = "SEM REGRA"
AVALIACAO_MEDICA = "AVALIAÇÃO MÉDICA"

STATUS = (CONFORME, PARCIALMENTE_CONFORME, NAO_CONFORME, SEM_REGRA, SEM_RECOMENDACAO, AVALIACAO_MEDICA)
DECIDE = (CONFORME, PARCIALMENTE_CONFORME, NAO_CONFORME)
CHAVE_AVALIACAO_MEDICA = "avaliacao_medica"

MOTIVO_FORA_DO_CENARIO = "fora do cenário da diretriz"
MOTIVO_SEM_INDICACAO = "sem indicação de antimicrobiano"
MOTIVO_NENHUM_DA_DIRETRIZ = "nenhum antibiótico da diretriz"
MOTIVO_ESQUEMA_INCOMPLETO = "esquema incompleto"
MOTIVO_POSOLOGIA_NAO_INFORMADA = "posologia não informada"
MOTIVO_POSOLOGIA_DIVERGENTE = "posologia divergente"
MOTIVO_NAO_RECOMENDADO = "antibiótico não recomendado"
MOTIVO_AVALIACAO_MEDICA = "caso para avaliação médica"

MENSAGEM_CLASSIFICACAO = {
    CONFORME: "Tratamento de acordo com a diretriz.",
    PARCIALMENTE_CONFORME: "Tratamento parcialmente de acordo com a diretriz.",
    NAO_CONFORME: "Tratamento não está de acordo com a diretriz.",
    SEM_RECOMENDACAO: "Condições atendidas, mas a diretriz não define tratamento medicamentoso para este cenário.",
    AVALIACAO_MEDICA: "Caso extremo: a conformidade deve ser avaliada pelo médico/NUCIH, não pelas Regras Automatizadas.",
}


@dataclass(frozen=True)
class Avaliacao:
    status: str
    motivo: str | None = None
    detalhes: list[str] = field(default_factory=list)
    origem: str = "regras"  # "llm" quando o fallback por LLM decidiu (src/motor/fallback_llm.py)


def avaliar(paciente, regras, avaliar_posologia=True):
    """Avalia a prescrição do paciente contra a árvore de regras de uma diretriz."""
    folha = encontrar_folha(paciente, regras)
    if folha is None:
        return Avaliacao(SEM_REGRA)
    if folha.get(CHAVE_AVALIACAO_MEDICA):
        return Avaliacao(AVALIACAO_MEDICA, MOTIVO_AVALIACAO_MEDICA, [f"• {folha[CHAVE_AVALIACAO_MEDICA]}"])

    condicoes = conferir_condicoes(paciente, folha)
    if condicoes is not True:
        return Avaliacao(NAO_CONFORME, MOTIVO_FORA_DO_CENARIO, _detalhes_condicoes(condicoes))

    tratamento = folha.get("tratamento_proposto") or {}
    antibioticos = paciente.get("antibióticos") or {}

    if tratamento.get("sem_indicacao_antimicrobiano"):
        if antibioticos:
            return Avaliacao(NAO_CONFORME, MOTIVO_SEM_INDICACAO,
                             [f"• Diretriz não indica antimicrobiano; prescritos: {list(antibioticos)}"])
        return Avaliacao(CONFORME, detalhes=["• Diretriz não indica antimicrobiano e nenhum foi prescrito"])

    auditoria = auditar_medicamentos(antibioticos, tratamento, avaliar_posologia=avaliar_posologia,
                                     penalizar_extras=False)
    detalhes = formatar_auditoria(auditoria) + _detalhes_via(antibioticos, tratamento.get("via_obrigatoria"))
    status = auditoria["classificacao"]
    return Avaliacao(status, _motivo(status, auditoria), detalhes)


def avaliar_dataset(diretriz, linhas, fallback=None):
    """Avalia as linhas do dataset que pertencem à diretriz; gera (linha, paciente, Avaliacao).
    Com `fallback` (src/motor/fallback_llm.FallbackLLM), os casos sem decisão vão para a LLM."""
    for linha in linhas:
        paciente = diretriz.adaptador(linha)
        if not diretriz.adaptador.pertence(paciente):
            continue
        resultado = avaliar(paciente, diretriz.regras, diretriz.avaliar_posologia)
        if fallback is not None:
            resultado = fallback.complementar_linha(resultado, diretriz.documento, linha)
        yield linha, paciente, resultado


def _motivo(status, auditoria):
    if status == NAO_CONFORME:
        return MOTIVO_NENHUM_DA_DIRETRIZ
    if status != PARCIALMENTE_CONFORME:
        return None
    situacoes = {item["situacao"] for item in auditoria["itens"]}
    if "AUSENTE" in situacoes:
        return MOTIVO_ESQUEMA_INCOMPLETO
    divergentes = [c for item in auditoria["itens"] for c in item["criterios"] if c["status"] != "CONFORME"]
    if divergentes and all(c["recebido"] in (None, "") for c in divergentes):
        return MOTIVO_POSOLOGIA_NAO_INFORMADA
    if divergentes:
        return MOTIVO_POSOLOGIA_DIVERGENTE
    return MOTIVO_NAO_RECOMENDADO


def _detalhes_condicoes(condicoes):
    if condicoes == "none of the alternatives match rules":
        return ["• Nenhuma alternativa clínica da diretriz bate com os dados do paciente"]
    faltantes, incorretos = condicoes
    linhas = [f"• Campo ausente: {campo}" for campo in faltantes]
    linhas += [f"• {campo}: diretriz '{fmt_valor(esperado)}', paciente '{fmt_valor(recebido)}'"
               for campo, (esperado, recebido) in incorretos.items()]
    return linhas


def _detalhes_via(antibioticos, via_obrigatoria):
    if not via_obrigatoria:
        return []
    fora = [nome for nome, d in antibioticos.items()
            if isinstance(d, dict) and d.get("via") not in (None, via_obrigatoria)]
    return [f"• Via diferente de {via_obrigatoria} (informativo): {fora}"] if fora else []


def fmt_valor(valor) -> str:
    """Formata um valor de critério para exibição, deixando `None` explícito
    em vez de aparecer como o literal Python 'None' no relatório."""
    if valor is None:
        return "não especificado"
    return str(valor)


def formatar_auditoria(auditoria: dict) -> list[str]:
    """Transforma o resultado de auditar_medicamentos em linhas legíveis, com o
    detalhamento por critério (dentro/fora da diretriz, dose, frequência, duração, via)."""
    linhas: list[str] = []
    itens = auditoria.get("itens", [])
    extras = auditoria.get("extras", [])

    if auditoria.get("classificacao") == SEM_RECOMENDACAO:
        linhas.append("Diretriz não define tratamento medicamentoso.")
        if extras:
            linhas.append(f"• Antibióticos prescritos (não auditáveis neste cenário): {extras}")
        return linhas

    for item in itens:
        med = item["medicamento"]
        situacao = item["situacao"]
        if situacao == "AUSENTE":
            linhas.append(f"• {med}: exigido pela diretriz, NÃO PRESCRITO")
            continue
        if situacao == "NÃO RECOMENDADO":
            linhas.append(f"• {med}: prescrito, mas a diretriz recomenda NÃO usar")
            continue
        if situacao == "DENTRO DA DIRETRIZ":
            linhas.append(f"• {med}: antibiótico DENTRO da diretriz")
        elif situacao == "OPCIONAL NA DIRETRIZ":
            linhas.append(f"• {med}: antibiótico OPCIONAL na diretriz")
        elif situacao == "OPCIONAL, DIVERGENTE":
            linhas.append(f"• {med}: antibiótico OPCIONAL na diretriz, com divergências:")
        else:  # DIVERGENTE
            linhas.append(f"• {med}: antibiótico DENTRO da diretriz, com divergências:")
        for c in item["criterios"]:
            if c["status"] == "CONFORME":
                if c["esperado"] in (None, ""):
                    linhas.append(f"    - {c['criterio']}: NÃO ESPECIFICADO NA DIRETRIZ")
                else:
                    linhas.append(f"    - {c['criterio']}: CONFORME ({fmt_valor(c['recebido'])})")
            else:
                linhas.append(
                    f"    - {c['criterio']}: DIVERGENTE "
                    f"(diretriz: '{fmt_valor(c['esperado'])}', prescrito: '{fmt_valor(c['recebido'])}')"
                )

    if extras:
        linhas.append(f"• Antibióticos FORA da diretriz (não previstos): {extras}")

    return linhas
