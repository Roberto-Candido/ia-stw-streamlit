"""
Avaliação em tempo real pelo motor legado (VERSAO_MOTOR = 1), para a página "Avaliar prescrição".

O legado (src/legado/motor_regras_legado.py) tem as regras no código, não numa árvore JSON: as perguntas são
os campos que `classificar_linha` lê, fixos aqui. Ele avalia só a escolha do antibiótico (sem posologia).
O resultado sai no mesmo formato do motor ia-stw (src.motor.avaliacao.Avaliacao) para a página exibir os dois
do mesmo jeito.

A página escolhe primeiro a diretriz e só oferece a versão 1 nas diretrizes que o legado cobre (ITU). O legado
também tem regras de respiratório inferior (as únicas que usam DIAS_INTERNADO), que não ficam expostas aqui
por não haver diretriz correspondente na versão 2.

Como na versão 2, só aparecem as perguntas que importam para o paciente, uma de cada vez (`proxima_pergunta`).
Sem árvore para percorrer, e para não reescrever a lógica do legado (que poderia divergir dele), uma pergunta
só é feita se algum valor dela ainda muda a regra que o próprio `classificar_linha` escolhe.
"""
from itertools import product

from portal.simulador import ESCOLHA, SIM_NAO, Pergunta
from src.legado import motor_regras_legado as legado
from src.motor import avaliacao
from src.motor.normalizacao import normalizar_nome_medicamento

DIRETRIZES_COBERTAS = ("itu",)  # chaves de regras/<chave> que o legado também avalia
INFECTOLOGISTA = "AVALIAÇÃO PELO INFECTOLOGISTA"
SEM_ANTIBIOTICO = "SEM ANTIBIÓTICO PRESCRITO"
MENSAGENS = {
    INFECTOLOGISTA: "Neste cenário a diretriz encaminha o caso para avaliação pelo infectologista.",
    SEM_ANTIBIOTICO: "As Regras Automatizadas legado só avaliam prescrições com ao menos um antibiótico.",
}

# Na ordem em que são perguntadas (a mesma da v2: topografia, origem, sepse, fatores de risco).
PERGUNTAS = (
    Pergunta("Topografia resposta", ESCOLHA, legado.TOPOS_ITU),
    Pergunta("Tipo de infecção resposta", ESCOLHA, ("COMUNITÁRIA", "HOSPITALAR")),
    Pergunta("Critérios de sepse SIM resposta", SIM_NAO, ()),
    Pergunta("Paciente com sonda vesical de demora", SIM_NAO, ()),
    Pergunta("Antibióticos prévios SIM", SIM_NAO, ()),
    Pergunta("Internação últimos 90 dias SIM", SIM_NAO, ()),
    Pergunta("PASSAGEM_EM_UTI", SIM_NAO, ()),
)
ROTULOS = {
    "Internação últimos 90 dias SIM": "Internação nos últimos 90 dias",
    "Antibióticos prévios SIM": "Antibiótico prévio",
    "Paciente com sonda vesical de demora": "Sonda vesical de demora",
    "PASSAGEM_EM_UTI": "Passagem por UTI",
    "Critérios de sepse SIM resposta": "Critérios de sepse",
}


def cobre(diretriz):
    return diretriz.chave in DIRETRIZES_COBERTAS


def antibioticos_sugeridos():
    """Antibióticos citados nas regras de ITU do legado."""
    return sorted(normalizar_nome_medicamento(m) for m in legado.lista_emp_itu)


def regra_aplicada(respostas):
    """{regra, diretriz, esquema, ...} da regra do legado para o quadro, ou None se nenhuma se aplica."""
    return legado.classificar_linha(respostas)


def proxima_pergunta(respostas):
    """A primeira pergunta ainda sem resposta que pode mudar a regra do legado; None quando a regra já está
    definida pelas respostas dadas."""
    faltam = [p for p in PERGUNTAS if p.campo not in respostas]
    for pergunta in faltam:
        outras = [p for p in faltam if p is not pergunta]
        for completas in _combinacoes(outras):
            regras = {_nome_da_regra({**respostas, **completas, pergunta.campo: valor}) for valor in _valores(pergunta)}
            if len(regras) > 1:
                return pergunta
    return None


def _valores(pergunta):
    return (True, False) if pergunta.tipo == SIM_NAO else pergunta.opcoes


def _combinacoes(perguntas):
    for valores in product(*map(_valores, perguntas)):
        yield {p.campo: v for p, v in zip(perguntas, valores)}


def _nome_da_regra(respostas):
    regra = regra_aplicada(respostas)
    return None if regra is None else regra["regra"]


def avaliar(respostas, antibioticos):
    """Veredito do legado para o quadro clínico e a lista de antibióticos prescritos."""
    regra = regra_aplicada(respostas)
    if regra is None:
        return avaliacao.Avaliacao(avaliacao.SEM_REGRA)
    if regra["esquema"] is None:
        return avaliacao.Avaliacao(INFECTOLOGISTA)
    nomes = list(dict.fromkeys(n for n in map(normalizar_nome_medicamento, antibioticos) if n))
    if not nomes:
        return avaliacao.Avaliacao(SEM_ANTIBIOTICO)
    auditoria = legado.avaliar_prescricao(nomes, regra["esquema"])
    return avaliacao.Avaliacao(auditoria["classificacao"], detalhes=avaliacao.formatar_auditoria(auditoria))
