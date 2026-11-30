"""
Avalia o dataset com uma diretriz e monta as linhas a publicar (sem I/O).

Uma linha por atendimento e diretriz, como o job legado (que agrupa por paciente e atendimento).
Quando o pivot traz mais de uma linha do mesmo atendimento, vale a do documento mais recente
(DH_DOCUMENTO); empate fica com a última do dataset.
"""
from collections import Counter
from dataclasses import dataclass, field

from src.motor.avaliacao import avaliar_dataset
from src.publicacao.linha_auditoria import VERSAO_MOTOR, montar_linha, para_data_mysql, para_inteiro, publicavel

SEM_ATENDIMENTO = "sem CD_ATENDIMENTO"
NAO_PUBLICADO = "não publicado"


@dataclass
class Publicacao:
    diretriz: str  # valor de DIRETRIZ (chave em maiúsculas)
    versao: int = VERSAO_MOTOR
    atendimentos: set = field(default_factory=set)  # todos os avaliados, publicados ou não
    registros: list = field(default_factory=list)
    contagem: Counter = field(default_factory=Counter)  # status → linhas do dataset


def montar_publicacao(diretriz, linhas, lote, fallback=None):
    publicacao = Publicacao(diretriz.chave.upper())
    escolhidos = {}
    for linha, _paciente, resultado in avaliar_dataset(diretriz, linhas, fallback):
        publicacao.contagem[resultado.status] += 1
        atendimento = para_inteiro(linha.get("CD_ATENDIMENTO"))
        if atendimento is None:
            publicacao.contagem[SEM_ATENDIMENTO] += 1
            continue
        publicacao.atendimentos.add(atendimento)
        chave = (para_inteiro(linha.get("CD_PACIENTE")), atendimento)
        documento = para_data_mysql(linha.get("DH_DOCUMENTO")) or ""
        if chave not in escolhidos or documento >= escolhidos[chave][0]:
            escolhidos[chave] = (documento, linha, resultado)

    for _documento, linha, resultado in escolhidos.values():
        if publicavel(resultado):
            publicacao.registros.append(montar_linha(diretriz.chave, linha, resultado, lote))
        else:
            publicacao.contagem[NAO_PUBLICADO] += 1
    return publicacao
