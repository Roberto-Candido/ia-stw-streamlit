"""
Gravação dos vereditos do ia-stw em CCIH_AUDITORIA_PROCESSADA (MySQL do portal).

Garantias:
  - só toca linhas do ia-stw: todo DELETE filtra VERSAO_MOTOR <> 1 (as linhas do job legado ficam intactas);
  - reprocessar é idempotente: numa única transação, apaga as linhas da mesma diretriz e versão do
    motor para os atendimentos avaliados e insere as novas;
  - uma publicação pode ser desfeita por LOTE_EXECUCAO;
  - recusa gravar se a migração infra/mysql/001_diretriz_versao_motor.sql não foi aplicada.

Configuração (as mesmas variáveis dos jobs de produção):
  MYSQL_HOST, MYSQL_PORT (3306), MYSQL_DATABASE, MYSQL_USERNAME, MYSQL_PASSWORD
  MYSQL_PROCESSED_TABLE   tabela de destino (padrão CCIH_AUDITORIA_PROCESSADA)
  MYSQL_SSL_CA            certificado da CA do servidor (RDS: global-bundle.pem); TLS obrigatório
  MYSQL_TLS=desligado     só aceito para localhost (banco de desenvolvimento)
"""
import os
import re

from src.publicacao.linha_auditoria import COLUNAS, VERSAO_LEGADO

TABELA_PADRAO = "CCIH_AUDITORIA_PROCESSADA"
COLUNAS_MIGRACAO = ("DIRETRIZ", "VERSAO_MOTOR", "LOTE_EXECUCAO", "MOTIVO_MOTOR", "DETALHES_MOTOR")
TAMANHO_BLOCO = 500
HOSTS_LOCAIS = ("localhost", "127.0.0.1", "::1")
IDENTIFICADOR = re.compile(r"^[A-Za-z0-9_]+$")


class ConfiguracaoBancoAusente(RuntimeError):
    pass


class MigracaoPendente(RuntimeError):
    pass


def configuracao(ambiente=None):
    """Parâmetros de pymysql.connect a partir das variáveis de ambiente."""
    ambiente = os.environ if ambiente is None else ambiente
    obrigatorias = ("MYSQL_HOST", "MYSQL_DATABASE", "MYSQL_USERNAME", "MYSQL_PASSWORD")
    faltando = [nome for nome in obrigatorias if not ambiente.get(nome)]
    if faltando:
        raise ConfiguracaoBancoAusente(f"Defina {', '.join(faltando)} (ver .env.example).")

    host = ambiente["MYSQL_HOST"]
    parametros = {
        "host": host,
        "port": int(ambiente.get("MYSQL_PORT") or 3306),
        "database": ambiente["MYSQL_DATABASE"],
        "user": ambiente["MYSQL_USERNAME"],
        "password": ambiente["MYSQL_PASSWORD"],
        "charset": "utf8mb4",
        "autocommit": False,
        "connect_timeout": 30,
    }
    if ambiente.get("MYSQL_TLS", "").lower() == "desligado":
        if host not in HOSTS_LOCAIS:
            raise ConfiguracaoBancoAusente(f"MYSQL_TLS=desligado só é aceito para localhost, não para {host!r}.")
        return parametros
    if not ambiente.get("MYSQL_SSL_CA"):
        raise ConfiguracaoBancoAusente("Defina MYSQL_SSL_CA (certificado da CA do servidor) para conectar com TLS.")
    parametros.update(ssl_ca=ambiente["MYSQL_SSL_CA"], ssl_verify_cert=True, ssl_verify_identity=True)
    return parametros


def tabela(ambiente=None):
    ambiente = os.environ if ambiente is None else ambiente
    nome = ambiente.get("MYSQL_PROCESSED_TABLE") or TABELA_PADRAO
    if not IDENTIFICADOR.match(nome):
        raise ConfiguracaoBancoAusente(f"Nome de tabela inválido: {nome!r}")
    return nome


def conectar(ambiente=None):
    import pymysql

    return pymysql.connect(**configuracao(ambiente))


def conferir_migracao(conexao, nome_tabela):
    with conexao.cursor() as cursor:
        cursor.execute(f"SHOW COLUMNS FROM `{nome_tabela}`")
        existentes = {linha[0] for linha in cursor.fetchall()}
    faltando = [c for c in COLUNAS_MIGRACAO if c not in existentes]
    if faltando:
        raise MigracaoPendente(
            f"{nome_tabela} sem as colunas {faltando}: aplique infra/mysql/001_diretriz_versao_motor.sql.")


def publicar(conexao, nome_tabela, diretriz, versao, atendimentos, registros):
    """Substitui, numa transação, as linhas (diretriz, versão) dos atendimentos avaliados pelos registros.
    Devolve (linhas apagadas, linhas inseridas)."""
    if versao == VERSAO_LEGADO:
        raise ValueError("A versão 1 é a do job legado; o ia-stw não grava nem apaga linhas dela.")
    apagadas = 0
    try:
        with conexao.cursor() as cursor:
            for bloco in _blocos(sorted(atendimentos)):
                marcadores = ", ".join(["%s"] * len(bloco))
                apagadas += cursor.execute(
                    f"DELETE FROM `{nome_tabela}` WHERE `DIRETRIZ` = %s AND `VERSAO_MOTOR` = %s "
                    f"AND `VERSAO_MOTOR` <> %s AND `CD_ATENDIMENTO` IN ({marcadores})",
                    (diretriz, versao, VERSAO_LEGADO, *bloco))
            sql = _sql_insert(nome_tabela)
            for bloco in _blocos(registros):
                cursor.executemany(sql, [tuple(r[c] for c in COLUNAS) for r in bloco])
        conexao.commit()
    except Exception:
        conexao.rollback()
        raise
    return apagadas, len(registros)


def desfazer_lote(conexao, nome_tabela, lote):
    """Apaga as linhas gravadas pelo lote; devolve quantas."""
    try:
        with conexao.cursor() as cursor:
            apagadas = cursor.execute(
                f"DELETE FROM `{nome_tabela}` WHERE `LOTE_EXECUCAO` = %s AND `VERSAO_MOTOR` <> %s",
                (lote, VERSAO_LEGADO))
        conexao.commit()
    except Exception:
        conexao.rollback()
        raise
    return apagadas


def _sql_insert(nome_tabela):
    colunas = ", ".join(f"`{c}`" for c in COLUNAS)
    marcadores = ", ".join(["%s"] * len(COLUNAS))
    return f"INSERT INTO `{nome_tabela}` ({colunas}) VALUES ({marcadores})"


def _blocos(itens):
    itens = list(itens)
    for i in range(0, len(itens), TAMANHO_BLOCO):
        yield itens[i:i + TAMANHO_BLOCO]
