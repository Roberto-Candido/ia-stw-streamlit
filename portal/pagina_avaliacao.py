"""
Página "Avaliar prescrição": o médico escolhe a diretriz, informa a prescrição e o quadro clínico e recebe
o veredito. Nada é gravado.

Fluxo em etapas, cada uma liberada só quando a anterior está completa:
  1. Prescrição      antibióticos e a posologia que a diretriz confere
  2. Quadro clínico  perguntas, uma de cada vez, só as que o caminho do paciente exige
  3. Resultado       botão "Verificar conformidade"; o veredito só aparece depois dele e some se os dados mudarem

  v2 · Motor ia-stw  todas as diretrizes; as perguntas saem da árvore da diretriz (portal/simulador.py)
  v1 · Motor legado  só ITU; perguntas fixas do legado (portal/simulador_legado.py)

O seletor de versão só aparece quando a diretriz escolhida tem mais de uma (a v1 só com PORTAL_MOSTRAR_LEGADO=sim).
"""
import json
import zlib

import streamlit as st

from portal import estilo, fontes, simulador, simulador_legado
from portal.dominio import CORES_CLASSE, nome_versao, padronizar_veredito
from src.motor import avaliacao
from src.motor.diretrizes import DIRETRIZES
from src.publicacao.linha_auditoria import VERSAO_LEGADO, VERSAO_MOTOR

# Valores no formato do dataset (SoulMV) e das árvores; o motor normaliza as variações.
FREQUENCIAS = ("4 horas", "6 horas", "8 horas", "12 horas", "24 horas", "48 horas", "dose única")
VIAS = ("EV - ENDOVENOSA", "VO - ORAL", "IM - INTRAMUSCULAR", "SNE - SONDA NASOENTERICA")
ROTULO_POSOLOGIA = {"dose_em_g": "Dose", "frequência": "Frequência", "duração": "Duração", "via": "Via"}
SIM, NAO = "Sim", "Não"
MENSAGEM_SEM_REGRA = "Esta versão das Regras Automatizadas não cobre este quadro clínico."
ICONE_STATUS = {avaliacao.CONFORME: "verified", avaliacao.PARCIALMENTE_CONFORME: "error",
                avaliacao.NAO_CONFORME: "dangerous", avaliacao.AVALIACAO_MEDICA: "stethoscope"}
DESCRICAO_VERSAO = {
    VERSAO_MOTOR: "Avalia a escolha do antibiótico e, quando a diretriz define, dose, frequência, duração e via.",
    VERSAO_LEGADO: "Regras Automatizadas legado de ITU. Avalia só a escolha do antibiótico, sem posologia.",
}


def versoes_disponiveis(diretriz, ambiente=None):
    """Versões do motor que avaliam a diretriz: o ia-stw sempre; o legado só nas que ele cobre e se
    PORTAL_MOSTRAR_LEGADO estiver ligado."""
    if fontes.mostrar_legado(ambiente) and simulador_legado.cobre(diretriz):
        return VERSAO_MOTOR, VERSAO_LEGADO
    return (VERSAO_MOTOR,)


def mostrar():
    estilo.cabecalho("Avaliar prescrição", "Informe a prescrição e o quadro clínico e veja o veredito das Regras Automatizadas.",
                     "stethoscope", chips=(("lock", "Nada é gravado"),))
    st.caption(":material/shield: Os dados digitados **não são gravados**. Não informe nome nem documentos do paciente.")
    diretriz = st.selectbox(":material/menu_book: Diretriz", DIRETRIZES, format_func=lambda d: d.nome, key="aval_diretriz")
    versao = _seletor_de_versao(diretriz)
    if versao == VERSAO_LEGADO:
        _avaliar_no_legado()
    else:
        _avaliar_no_ia_stw(diretriz)


def _seletor_de_versao(diretriz):
    """Versão escolhida; o seletor só aparece quando a diretriz tem mais de uma."""
    versoes = versoes_disponiveis(diretriz)
    if len(versoes) == 1:
        return versoes[0]
    versao = st.segmented_control(":material/tune: Versão das Regras Automatizadas", versoes, default=VERSAO_MOTOR, format_func=nome_versao,
                                  key=f"aval_versao_{diretriz.chave}") or VERSAO_MOTOR
    st.caption(DESCRICAO_VERSAO[versao])
    return versao


# ─── v2 · Motor ia-stw ────────────────────────────────────────────────────────

def _avaliar_no_ia_stw(diretriz):
    prefixo = f"aval_{diretriz.chave}"

    estilo.etapa(1, "Prescrição")
    sugeridos = simulador.antibioticos_da_diretriz(diretriz.regras)
    nomes = _antibioticos(sugeridos, _antibioticos_de_todas_as_diretrizes(), f"{prefixo}_antibioticos")
    obrigatorios = simulador.posologia_avaliada(diretriz.regras) if diretriz.avaliar_posologia else ()
    if nomes and not diretriz.avaliar_posologia:
        st.caption("Esta diretriz avalia só a escolha do antibiótico: dose, frequência e duração "
                   "aparecem nos detalhes, mas não mudam o veredito.")
    itens = _posologia(nomes, prefixo, obrigatorios)
    if not _prescricao_completa(nomes, simulador.posologia_pendente(itens, obrigatorios)):
        return

    estilo.etapa(2, "Quadro clínico")
    respostas, folha, pendente = _quadro_clinico(diretriz, prefixo)
    paciente = simulador.montar_paciente(respostas, itens)
    if not _verificar(pendente, paciente, prefixo):
        return
    if folha is not None:
        _recomendacao(simulador.descrever_tratamento(folha))
    _resultado(avaliacao.avaliar(paciente, diretriz.regras, diretriz.avaliar_posologia),
               avaliacao.MENSAGEM_CLASSIFICACAO)
    _dados_enviados(paciente)


def _quadro_clinico(diretriz, prefixo):
    """Pergunta, na ordem da árvore, só o que o caminho do paciente exige.
    Devolve (respostas, folha, pendente): pendente = ainda falta alguma resposta."""
    respostas = {}
    while True:
        perguntas, folha = simulador.caminho(diretriz.regras, respostas)
        pergunta = next((p for p in perguntas if p.campo not in respostas), None)
        if pergunta is None:
            break
        valor = _widget(pergunta, prefixo)
        if valor is None:
            return respostas, None, True
        respostas[pergunta.campo] = valor

    if folha is None:
        ultima = perguntas[-1]
        valor = simulador.rotulo(respostas.get(ultima.campo))
        cobertos = ", ".join(map(simulador.rotulo, ultima.cobertos))
        st.warning(f"A diretriz não cobre **{simulador.rotulo_campo(ultima.campo)} = {valor}**. "
                   f"Ela só tem regra para: {cobertos}.")
        return respostas, None, False

    criterios = [p for p in simulador.perguntas_da_folha(folha) if p.campo not in respostas]
    if criterios:
        st.markdown("###### Critérios da diretriz para este cenário")
    for pergunta in criterios:
        valor = _widget(pergunta, prefixo)
        if valor is None:
            return respostas, folha, True
        respostas[pergunta.campo] = valor
    return respostas, folha, False


# ─── v1 · Motor legado ────────────────────────────────────────────────────────

def _avaliar_no_legado():
    prefixo = "aval_legado"

    estilo.etapa(1, "Prescrição")
    nomes = _antibioticos(simulador_legado.antibioticos_sugeridos(), _antibioticos_de_todas_as_diretrizes(),
                          f"{prefixo}_antibioticos")
    st.caption("As Regras Automatizadas legado avaliam só a escolha do antibiótico, sem posologia.")
    if not _prescricao_completa(nomes, {}):
        return

    estilo.etapa(2, "Quadro clínico")
    respostas, pendente = {}, False
    while (pergunta := simulador_legado.proxima_pergunta(respostas)) is not None:
        valor = _widget(pergunta, prefixo, simulador_legado.ROTULOS.get(pergunta.campo))
        if valor is None:
            pendente = True
            break
        respostas[pergunta.campo] = valor

    dados = {**respostas, "antibióticos": nomes}
    if not _verificar(pendente, dados, prefixo):
        return
    regra = simulador_legado.regra_aplicada(respostas)
    if regra is not None:
        _recomendacao([f"Regra: {regra['regra']}", f"Diretriz: {regra['diretriz']}"])
    _resultado(simulador_legado.avaliar(respostas, nomes),
               {**avaliacao.MENSAGEM_CLASSIFICACAO, **simulador_legado.MENSAGENS})
    _dados_enviados(dados)


# ─── Componentes comuns ───────────────────────────────────────────────────────

def _prescricao_completa(nomes, pendentes):
    """True quando a prescrição libera o quadro clínico; senão diz o que falta."""
    if not nomes:
        st.info("Informe os antibióticos prescritos para liberar o quadro clínico.")
        return False
    if pendentes:
        faltas = "; ".join(f"**{nome}**: {', '.join(ROTULO_POSOLOGIA[c].lower() for c in campos)}"
                           for nome, campos in pendentes.items())
        st.info(f"Complete a posologia para liberar o quadro clínico — {faltas}.")
        return False
    return True


def _verificar(pendente, dados, prefixo):
    """Botão "Verificar conformidade", habilitado só com o quadro clínico respondido.
    True enquanto os dados forem os mesmos da última verificação: mudou algo, é preciso verificar de novo."""
    estilo.etapa(3, "Resultado")
    if pendente:
        st.info("Responda o quadro clínico para liberar a verificação.")
    assinatura = json.dumps(dados, ensure_ascii=False, sort_keys=True, default=str)
    chave = f"{prefixo}_verificado"
    if st.button("Verificar conformidade", type="primary", icon=":material/task_alt:", disabled=pendente, key=f"{prefixo}_verificar"):
        st.session_state[chave] = assinatura
    verificado = not pendente and st.session_state.get(chave) == assinatura
    if not pendente and not verificado and chave in st.session_state:
        st.caption("Os dados mudaram desde a última verificação. Clique em verificar de novo.")
    return verificado


def _antibioticos_de_todas_as_diretrizes():
    return {n for d in DIRETRIZES for n in simulador.antibioticos_da_diretriz(d.regras)}


def _widget(pergunta, prefixo, rotulo=None):
    """Campo do formulário; a chave inclui as opções porque o mesmo campo pode ter opções diferentes
    em ramos diferentes da árvore."""
    chave = f"{prefixo}_{pergunta.campo}_{zlib.crc32(repr(pergunta.opcoes).encode())}"
    rotulo = rotulo or simulador.rotulo_campo(pergunta.campo)
    if pergunta.tipo == simulador.NUMERO:
        return st.number_input(rotulo, min_value=0, step=1, value=None, key=chave, placeholder="Informe o valor",
                               help=f"Faixas da diretriz: {', '.join(pergunta.cobertos)}" if pergunta.cobertos else None)
    if pergunta.tipo == simulador.SIM_NAO:
        escolha = st.radio(rotulo, (SIM, NAO), index=None, horizontal=True, key=chave)
        return None if escolha is None else escolha == SIM
    return st.selectbox(rotulo, pergunta.opcoes, index=None, key=chave, placeholder="Selecione",
                        format_func=simulador.rotulo)


def _antibioticos(sugeridos, outros, chave):
    """Antibióticos prescritos: primeiro os citados pelas regras da versão escolhida."""
    return st.multiselect(":material/medication: Antibióticos prescritos", [*sugeridos, *sorted(set(outros) - set(sugeridos))],
                          key=chave, placeholder="Digite ou escolha", accept_new_options=True,
                          help="Os primeiros da lista são os citados nas regras.")


def _posologia(nomes, prefixo, obrigatorios):
    """Posologia de cada antibiótico; os campos que a diretriz confere (`obrigatorios`) levam asterisco."""
    def rotulo(campo):
        return f"{ROTULO_POSOLOGIA[campo]}{' *' if campo in obrigatorios else ''}"

    itens = []
    for nome in nomes:
        with st.container(border=True):
            st.markdown(f"**{nome}**")
            dose, frequencia, duracao, via = st.columns(4)
            chave = f"{prefixo}_{nome}"
            itens.append({
                "antibiótico": nome,
                "dose_em_g": dose.text_input(rotulo("dose_em_g"), key=f"{chave}_dose",
                                             placeholder="ex.: 2g, 500mg, 15mg/kg"),
                "frequência": frequencia.selectbox(rotulo("frequência"), FREQUENCIAS, index=None,
                                                   key=f"{chave}_freq", placeholder="Selecione",
                                                   accept_new_options=True),
                "duração": duracao.text_input(rotulo("duração"), key=f"{chave}_dur", placeholder="ex.: 7 dias"),
                "via": via.selectbox(rotulo("via"), VIAS, index=None, key=f"{chave}_via", placeholder="Selecione"),
            })
    if nomes and obrigatorios:
        st.caption("\\* Conferido pela diretriz: obrigatório para liberar o quadro clínico.")
    return itens


def _recomendacao(linhas):
    with st.expander("O que a diretriz recomenda neste cenário", icon=":material/menu_book:", expanded=True):
        st.markdown("\n".join(f"- {linha}" for linha in linhas))


def _resultado(resultado, mensagens):
    status = resultado.status
    cor = CORES_CLASSE.get(padronizar_veredito(status), estilo.AZUL)
    estilo.resultado(status, resultado.motivo, cor, ICONE_STATUS.get(status, "help"))
    st.write(mensagens.get(status, MENSAGEM_SEM_REGRA))
    if resultado.detalhes:
        st.markdown("\n".join(f"- {linha.lstrip('• ').strip()}" for linha in resultado.detalhes if linha.strip()))


def _dados_enviados(dados):
    with st.expander("Dados enviados às Regras Automatizadas", icon=":material/data_object:"):
        st.code(json.dumps(dados, ensure_ascii=False, indent=2), language="json")
