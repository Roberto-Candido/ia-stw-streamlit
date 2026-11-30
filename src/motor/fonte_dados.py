"""
Camada de extração dos datasets com dados de pacientes.

Os CSVs não ficam no repositório nem na imagem Docker. Esta camada lê e grava os
dados sem passar por arquivo em texto plano no contêiner:

  Fetch   → get_object do S3 via HTTPS (TLS com certificado verificado), corpo em memória
  Process → pandas lê direto do buffer em memória (io.BytesIO)
  Dump    → put_object do buffer em memória, com criptografia no servidor (SSE AES-256)

Configuração (variáveis de ambiente):
  DADOS_S3_BUCKET     bucket com os datasets (modo S3, o de produção/contêiner)
  DADOS_S3_PREFIXO    prefixo opcional das chaves (ex.: "v1/")
  DADOS_S3_ENDPOINT   endpoint alternativo; precisa ser https://
  DADOS_DIR           pasta local FORA do projeto (modo local, só para desenvolvimento)
  Credenciais e região seguem a cadeia padrão da AWS (AWS_PROFILE, AWS_ACCESS_KEY_ID,
  AWS_REGION, role da instância etc.).

Nomes aceitos por ler_csv/gravar_csv:
  "df_pivot_last_v1.csv"            resolvido na fonte configurada (bucket ou DADOS_DIR)
  "s3://bucket/chave.csv"           URI explícita, sempre S3

O maior dataset (~17 MB) cabe inteiro em memória, então não há leitura em blocos.
"""

import io
import os
from pathlib import Path

import pandas as pd

RAIZ_PROJETO = Path(__file__).resolve().parents[2]
CRIPTOGRAFIA = "AES256"  # SSE-S3: AES-256 gerenciado pela AWS


class ConfiguracaoDadosAusente(RuntimeError):
    pass


def _separar_uri(uri: str) -> tuple[str, str]:
    bucket, _, chave = uri.removeprefix("s3://").partition("/")
    if not bucket or not chave:
        raise ValueError(f"URI S3 inválida: {uri!r} (esperado s3://bucket/chave)")
    return bucket, chave


def _cliente_s3():
    import boto3
    from botocore.config import Config

    endpoint = os.getenv("DADOS_S3_ENDPOINT")
    if endpoint and not endpoint.lower().startswith("https://"):
        raise ValueError(f"DADOS_S3_ENDPOINT precisa usar TLS (https://): {endpoint!r}")
    return boto3.client(
        "s3",
        endpoint_url=endpoint or None,
        use_ssl=True,
        verify=True,  # valida o certificado do servidor (AWS_CA_BUNDLE, se definido)
        config=Config(signature_version="s3v4", retries={"max_attempts": 5, "mode": "standard"}),
    )


def _destino(nome: str) -> tuple[str, str | Path]:
    """("s3", "bucket/chave") ou ("local", Path) para o nome pedido."""
    if nome.startswith("s3://"):
        return "s3", nome
    bucket = os.getenv("DADOS_S3_BUCKET")
    if bucket:
        prefixo = os.getenv("DADOS_S3_PREFIXO", "")
        return "s3", f"s3://{bucket}/{prefixo}{nome}"
    pasta = os.getenv("DADOS_DIR")
    if pasta:
        caminho = (Path(pasta).expanduser() / nome).resolve()
        if caminho.is_relative_to(RAIZ_PROJETO):
            raise ValueError(f"Dados de pacientes não podem ficar dentro do projeto: {caminho}")
        return "local", caminho
    raise ConfiguracaoDadosAusente(
        f"Sem fonte de dados para {nome!r}: defina DADOS_S3_BUCKET (S3) ou DADOS_DIR (pasta local fora do projeto)."
    )


def ler_bytes(nome: str) -> bytes:
    tipo, alvo = _destino(nome)
    if tipo == "local":
        return Path(alvo).read_bytes()
    bucket, chave = _separar_uri(alvo)
    resp = _cliente_s3().get_object(Bucket=bucket, Key=chave)
    with resp["Body"] as corpo:
        return corpo.read()


def gravar_bytes(dados: bytes, nome: str, content_type: str = "application/octet-stream") -> str:
    tipo, alvo = _destino(nome)
    if tipo == "local":
        Path(alvo).parent.mkdir(parents=True, exist_ok=True)
        Path(alvo).write_bytes(dados)
        return str(alvo)
    bucket, chave = _separar_uri(alvo)
    _cliente_s3().put_object(Bucket=bucket, Key=chave, Body=dados,
                             ContentType=content_type, ServerSideEncryption=CRIPTOGRAFIA)
    return alvo


def ler_csv(nome: str, **kwargs) -> pd.DataFrame:
    """Lê um CSV da fonte configurada inteiro em memória (kwargs vão para pd.read_csv)."""
    return pd.read_csv(io.BytesIO(ler_bytes(nome)), **kwargs)


def gravar_csv(df: pd.DataFrame, nome: str, **kwargs) -> str:
    """Grava o DataFrame como CSV na fonte configurada; retorna onde foi gravado."""
    kwargs.setdefault("index", False)
    kwargs.setdefault("lineterminator", "\n")
    texto = df.to_csv(**kwargs)
    return gravar_bytes(texto.encode("utf-8"), nome, content_type="text/csv; charset=utf-8")
