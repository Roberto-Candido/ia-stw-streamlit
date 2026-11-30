"""
Dados fictícios das diretrizes que ainda não têm dados reais publicados (até existir o pivot do Oracle).

Cada linha parte de um caso de exemplo da diretriz (regras/<chave>/casos.json), passa pelo motor real
(src.motor.avaliacao.avaliar) e vira uma linha de CCIH_AUDITORIA_PROCESSADA com
src.publicacao.linha_auditoria.montar_linha. Assim os vereditos, motivos e detalhes são os que o motor
daria; só a identificação, o local, a sepse e o parecer do auditor são sorteados.

Nada aqui vem de paciente real: nomes "PACIENTE FICTÍCIO", códigos a partir de 900000000 (800000000 nas
linhas marcadas como motor legado) e LOTE_EXECUCAO = "FICTICIO". O sorteio tem semente fixa, então a mesma
chamada gera os mesmos dados.

`versao` só muda a marcação VERSAO_MOTOR (e o sorteio): o veredito é sempre o do motor ia-stw. Serve para ver
no portal a ITU do legado (v1) ao lado da do ia-stw (v2) sem banco; as duas trazem o mesmo veredito.
"""
import random
from datetime import date, timedelta

from src.motor.avaliacao import avaliar
from src.motor.dataset import AUDITOR_PARA_STATUS, COLUNA_AUDITOR
from src.publicacao.linha_auditoria import (COLUNA_SEPSE, COLUNA_TOPOGRAFIA, JUSTIFICATIVAS_AUDITOR, VERSAO_LEGADO,
                                           VERSAO_MOTOR, montar_linha, publicavel)

LOTE = "FICTICIO"
CODIGO_INICIAL = 900_000_000
CODIGO_INICIAL_POR_VERSAO = {VERSAO_MOTOR: CODIGO_INICIAL, VERSAO_LEGADO: 800_000_000}
REPETICOES_POR_CASO = 6
CONCORDANCIA_AUDITOR = 0.75
CHANCE_SEPSE = 0.2
DIAS_PARA_TRAS = 120
LOCAIS = (
    "101 UTI ADULTO 1º ANDAR, LEITO 03",
    "102 UTI ADULTO 2º ANDAR, LEITO 11",
    "205 ENFERMARIA CLINICA 3º ANDAR, LEITO 21",
    "206 ENFERMARIA CIRURGICA 4º ANDAR, LEITO 08",
    "310 PRONTO SOCORRO ADULTO, LEITO 02",
    "401 UCI NEONATAL 5º ANDAR, LEITO 04",
)
CODIGO_AUDITOR = {}
for _codigo, _status in AUDITOR_PARA_STATUS.items():
    CODIGO_AUDITOR.setdefault(_status, _codigo)


def gerar(diretrizes, hoje=None, semente=42, versao=VERSAO_MOTOR):
    """Linhas fictícias (dicts no formato de CCIH_AUDITORIA_PROCESSADA) das diretrizes pedidas,
    marcadas com a versão do motor `versao`."""
    sorteio = random.Random(semente + versao)
    hoje = hoje or date.today()
    inicial = CODIGO_INICIAL_POR_VERSAO.get(versao, CODIGO_INICIAL)
    linhas = []
    for diretriz in diretrizes:
        for caso in diretriz.casos:
            resultado = avaliar(caso["dados"], diretriz.regras, diretriz.avaliar_posologia)
            if not publicavel(resultado):
                continue
            for _ in range(REPETICOES_POR_CASO):
                numero = inicial + len(linhas)
                linha = _linha_do_dataset(diretriz, caso["dados"], resultado.status, numero, inicial, hoje, sorteio)
                linhas.append({**montar_linha(diretriz.chave, linha, resultado, LOTE), "VERSAO_MOTOR": versao})
    return linhas


def _linha_do_dataset(diretriz, dados, status, numero, inicial, hoje, sorteio):
    atendimento = hoje - timedelta(days=sorteio.randrange(DIAS_PARA_TRAS))
    auditor = _parecer_do_auditor(status, sorteio)
    linha = {
        "CD_PACIENTE": numero,
        "CD_ATENDIMENTO": numero,
        "NM_PACIENTE": f"PACIENTE FICTÍCIO {numero - inicial + 1:04d}",
        "TP_SEXO": sorteio.choice("FM"),
        "DT_ATENDIMENTO": atendimento.isoformat(),
        "DT_NASCIMENTO": (atendimento - timedelta(days=365 * sorteio.randint(18, 90))).isoformat(),
        "DH_DOCUMENTO": atendimento.isoformat(),
        COLUNA_TOPOGRAFIA: dados.get("Topografia resposta") or diretriz.nome.upper(),
        COLUNA_AUDITOR: CODIGO_AUDITOR[auditor],
        COLUNA_SEPSE: sorteio.random() < CHANCE_SEPSE,
        "LC_INTERNACAO": sorteio.choice(LOCAIS),
    }
    for i, nome in enumerate(list(dados.get("antibióticos") or {})[:6], start=1):
        linha[f"ANTIBIOTICO EXTRAIDO {i}"] = nome
    if auditor != "CONFORME":
        linha[sorteio.choice(JUSTIFICATIVAS_AUDITOR)] = True
    return linha


def _parecer_do_auditor(status, sorteio):
    if sorteio.random() < CONCORDANCIA_AUDITOR:
        return status
    return sorteio.choice([s for s in CODIGO_AUDITOR if s != status])
