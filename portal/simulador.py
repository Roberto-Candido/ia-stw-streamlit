"""
Avaliação de uma prescrição em tempo real (página "Avaliar prescrição" do portal), sem Streamlit.

O formulário sai da árvore da diretriz (regras/<chave>/regras.json), sem nada específico de diretriz aqui:
  - cada `branching_field` vira uma escolha entre os valores da árvore e cada `range_branching_field` um
    número, na ordem em que a árvore os pergunta: só aparecem as perguntas do caminho do paciente;
  - na folha, os campos de `critérios_obrigatórios` e `escolha_uma_das_alternativas` viram perguntas extras;
  - a lista de antibióticos sugeridos é a dos medicamentos citados na árvore.

Toda escolha deixa o médico descrever o paciente real, mesmo fora da diretriz: num campo Sim/Não a árvore às
vezes só tem um lado (IPCS só cobre "cateter venoso central = SIM"), então o outro lado também é oferecido; nos
demais campos há "Outro (não previsto na diretriz)". Esses valores levam a SEM REGRA, como no motor.
Variantes de grafia do mesmo valor ("NEUROSSIFILIS" / "NEUROSSÍFILIS") que levam ao mesmo ramo aparecem uma vez.

O veredito é sempre o do motor real (src.motor.avaliacao.avaliar); nada do que o médico digita é gravado.
"""
import json
import re
from dataclasses import dataclass

# Privadas do motor reaproveitadas para não duplicar a regra: a faixa numérica dos ramos e os dois
# formatos de `any_one_of_required_medicines`.
from src.motor.avaliacao import CHAVE_AVALIACAO_MEDICA
from src.motor.motor_de_regras import _evaluate_range_condition, _grupos_alternativos
from src.motor.normalizacao import normalizar_nome_medicamento, sem_acento

ESCOLHA, NUMERO, SIM_NAO = "escolha", "numero", "sim_nao"
CAMPOS_POSOLOGIA = ("dose_em_g", "frequência", "duração", "via")
ROTULO_POSOLOGIA = {"dose_ataque": "ataque", "dose_em_g": None, "frequência": None, "duração": None, "via": None}
ROTULO_BOOLEANO = {"true": "Sim", "false": "Não"}
COMPLEMENTO_BOOLEANO = {"SIM": "NÃO", "NÃO": "SIM", "true": "false", "false": "true"}
OUTRO = "__fora_da_diretriz__"
ROTULO_OUTRO = "Outro (não previsto na diretriz)"
COMPARACAO = re.compile(r"^\s*(<=|>=|≤|≥|<|>)\s*\d")
INTERVALO_EM_HORAS = re.compile(r"^\d+(?:[.,]\d+)?\s*horas?$", re.IGNORECASE)
SUFIXOS_DE_CAMPO = (" resposta", " SIM")


@dataclass(frozen=True)
class Pergunta:
    campo: str
    tipo: str            # ESCOLHA, NUMERO ou SIM_NAO
    opcoes: tuple        # o que o formulário oferece (ESCOLHA) ou faixas da diretriz (NUMERO)
    cobertos: tuple = ()  # valores ou faixas que a árvore de fato cobre


def rotulo(valor):
    """Valor de ramo para exibição: as chaves "true"/"false" da árvore viram Sim/Não."""
    if valor == OUTRO:
        return ROTULO_OUTRO
    return ROTULO_BOOLEANO.get(str(valor).lower(), str(valor))


def rotulo_campo(campo):
    """Nome do campo para o médico: sem o sufixo do dataset ("Diagnóstico resposta" → "Diagnóstico") e sem
    sublinhado ("tipo_valva" → "Tipo valva")."""
    for sufixo in SUFIXOS_DE_CAMPO:
        campo = campo.removesuffix(sufixo)
    campo = campo.replace("_", " ").strip()
    return campo[:1].upper() + campo[1:]


def opcoes_do_ramo(ramos):
    """Opções do formulário para um branching_field: os valores da árvore sem variantes de grafia, mais o lado
    que falta de um Sim/Não ou "Outro"."""
    chaves = _sem_variantes(ramos)
    if all(chave in COMPLEMENTO_BOOLEANO for chave in chaves):
        faltando = [COMPLEMENTO_BOOLEANO[c] for c in chaves if COMPLEMENTO_BOOLEANO[c] not in ramos]
        return (*chaves, *dict.fromkeys(faltando))
    return (*chaves, OUTRO)


def _sem_variantes(ramos):
    """Uma chave por valor: grafias que só diferem em acento/pontuação e levam ao mesmo ramo viram uma, a
    acentuada e sem "?"."""
    por_valor = {}
    for chave, ramo in ramos.items():
        assinatura = (re.sub(r"[^A-Z0-9]", "", sem_acento(chave).upper()), json.dumps(ramo, sort_keys=True))
        atual = por_valor.get(assinatura)
        if atual is None or _preferencia(chave) > _preferencia(atual):
            por_valor[assinatura] = chave
    return tuple(por_valor.values())


def _preferencia(chave):
    return "?" not in chave, chave != sem_acento(chave)


def caminho(regras, respostas):
    """(perguntas do caminho até onde as respostas chegam, folha).

    A folha é None enquanto falta resposta ou quando nenhum ramo cobre o valor informado
    (o motor classificaria como SEM REGRA)."""
    perguntas = []
    no = regras
    while True:
        if "branching_field" in no:
            campo = no["branching_field"]
            perguntas.append(Pergunta(campo, ESCOLHA, opcoes_do_ramo(no["values"]), tuple(no["values"])))
            valor = _chave_do_ramo(respostas.get(campo), no["values"])
            if valor not in no["values"]:
                return perguntas, None
            no = no["values"][valor]
        elif "range_branching_field" in no:
            campo = no["range_branching_field"]
            faixas = tuple(r["condition"] for r in no["ranges"])
            perguntas.append(Pergunta(campo, NUMERO, faixas, faixas))
            valor = respostas.get(campo)
            ramo = next((r["branch"] for r in no["ranges"]
                         if valor is not None and _evaluate_range_condition(valor, r["condition"])), None)
            if ramo is None:
                return perguntas, None
            no = ramo
        else:
            return perguntas, no


def _chave_do_ramo(valor, ramos):
    """Booleano casa com "SIM"/"NÃO" ou "true"/"false", como em motor_de_regras.encontrar_folha."""
    if not isinstance(valor, bool):
        return valor
    chaves = ("SIM", "true") if valor else ("NÃO", "false")
    return next((c for c in chaves if c in ramos), chaves[0])


def perguntas_da_folha(folha):
    """Critérios conferidos na folha (obrigatórios e alternativas), um por campo."""
    esperados = {}
    for campo, valor in (folha.get("critérios_obrigatórios") or {}).items():
        esperados.setdefault(campo, []).append(valor)
    for alternativa in folha.get("escolha_uma_das_alternativas") or []:
        for campo, valor in alternativa.items():
            esperados.setdefault(campo, []).append(valor)
    return [Pergunta(campo, _tipo(valores), tuple(dict.fromkeys(map(str, valores))))
            for campo, valores in esperados.items()]


def _tipo(valores):
    if all(isinstance(v, bool) or str(v).lower() in ROTULO_BOOLEANO or str(v).upper() in ("SIM", "NÃO", "NAO")
           for v in valores):
        return SIM_NAO
    if all(isinstance(v, str) and COMPARACAO.match(v) for v in valores):
        return NUMERO
    return ESCOLHA


def antibioticos_da_diretriz(regras):
    """Nomes normalizados de todos os medicamentos citados na árvore (para sugerir na prescrição)."""
    nomes = set()

    def visitar(no):
        if isinstance(no, list):
            for item in no:
                visitar(item)
        if not isinstance(no, dict):
            return
        for chave, valor in no.items():
            if _e_posologia(valor):
                nomes.add(normalizar_nome_medicamento(chave))
            else:
                visitar(valor)

    visitar(regras)
    return sorted(nomes - {None})


def posologia_avaliada(regras):
    """Campos de posologia (CAMPOS_POSOLOGIA) que alguma folha da árvore define: são os que o formulário exige."""
    campos = set()

    def visitar(no):
        if isinstance(no, list):
            for item in no:
                visitar(item)
        if not isinstance(no, dict):
            return
        for valor in no.values():
            if _e_posologia(valor):
                campos.update(c for c in CAMPOS_POSOLOGIA if valor.get(c) not in (None, ""))
            else:
                visitar(valor)

    visitar(regras)
    return tuple(c for c in CAMPOS_POSOLOGIA if c in campos)


def posologia_pendente(prescricao, campos):
    """{antibiótico: [campos de `campos` sem valor]} das linhas da prescrição ainda incompletas."""
    pendentes = {}
    for item in prescricao:
        faltam = [campo for campo in campos if _texto(item.get(campo)) is None]
        if faltam:
            pendentes[item.get("antibiótico")] = faltam
    return pendentes


def _e_posologia(valor):
    return isinstance(valor, dict) and any(campo in valor for campo in CAMPOS_POSOLOGIA)


def montar_paciente(respostas, prescricao):
    """Paciente no formato do motor: as respostas + {"antibióticos": {nome: posologia}}.

    `prescricao` é uma lista de {"antibiótico", "dose_em_g", "frequência", "duração", "via"} em texto;
    vazio vira None ("não informado"). Antibiótico repetido fica com a primeira linha."""
    paciente = {campo: valor for campo, valor in respostas.items() if valor is not None}
    antibioticos = {}
    for item in prescricao:
        nome = normalizar_nome_medicamento(item.get("antibiótico"))
        if nome is None or nome in antibioticos:
            continue
        antibioticos[nome] = {campo: _texto(item.get(campo)) for campo in CAMPOS_POSOLOGIA}
    paciente["antibióticos"] = antibioticos
    return paciente


def _texto(valor):
    if valor is None:
        return None
    texto = str(valor).strip()
    return texto or None


def descrever_tratamento(folha):
    """O que a diretriz recomenda na folha, em linhas de texto para o médico."""
    tratamento = folha.get("tratamento_proposto") or {}
    linhas = []
    if folha.get("_secao_diretriz"):
        linhas.append(f"Seção da diretriz: {folha['_secao_diretriz']}")
    if folha.get(CHAVE_AVALIACAO_MEDICA):
        linhas.append(f"**Encaminhar para avaliação médica/NUCIH:** {folha[CHAVE_AVALIACAO_MEDICA]}")
    if tratamento.get("sem_indicacao_antimicrobiano"):
        linhas.append("A diretriz **não indica antimicrobiano** neste cenário.")
    if tratamento.get("all_required_medicines"):
        linhas.append(f"Obrigatório: {_esquema(tratamento['all_required_medicines'])}")
    opcoes = _grupos_alternativos(tratamento.get("any_one_of_required_medicines"))
    if len(opcoes) == 1:
        linhas.append(f"Também obrigatório: {_esquema(opcoes[0])}")
    elif opcoes:
        linhas.append("Um dos esquemas: " + " **ou** ".join(_esquema(opcao) for opcao in opcoes))
    if tratamento.get("optional_medicines"):
        linhas.append(f"Pode associar: {_esquema(tratamento['optional_medicines'])}")
    nao_recomendados = tratamento.get("not_recommended_medicines")
    if nao_recomendados:
        linhas.append(f"Não usar: {', '.join(map(str, nao_recomendados))}")
    if tratamento.get("via_obrigatoria"):
        linhas.append(f"Via: {tratamento['via_obrigatoria']}")
    duracao = _duracao(tratamento) or folha.get("_duracao")
    if duracao:
        linhas.append(f"Duração: {duracao}")
    if folha.get("_observacao"):
        linhas.append(f"Observação: {folha['_observacao']}")
    return linhas


def _esquema(medicamentos):
    return " + ".join(_medicamento(nome, spec) for nome, spec in medicamentos.items())


def _medicamento(nome, spec):
    partes = [_posologia(campo, prefixo, str(spec[campo])) for campo, prefixo in ROTULO_POSOLOGIA.items()
              if isinstance(spec, dict) and spec.get(campo) not in (None, "")]
    return f"{nome} ({', '.join(partes)})" if partes else str(nome)


def _posologia(campo, prefixo, valor):
    if campo == "frequência" and INTERVALO_EM_HORAS.match(valor):
        return f"a cada {valor}"  # "8 horas" → "a cada 8 horas"; "8/8 horas", "1x ao dia" ficam como estão
    return f"{prefixo} {valor}" if prefixo else valor


def _duracao(tratamento):
    minimo, maximo = tratamento.get("duracao_minima_dias"), tratamento.get("duracao_maxima_dias")
    if minimo and maximo:
        return f"{minimo} a {maximo} dias"
    if minimo or maximo:
        return f"{minimo or maximo} dias"
    return None
