"""
Login do portal. O portal antigo tinha usuário e senha fixos no código; aqui vêm do ambiente:

  PORTAL_USUARIO      nome de usuário
  PORTAL_SENHA_HASH   pbkdf2_sha256$<iterações>$<sal hex>$<hash hex>

Gerar o hash (pede a senha sem ecoar):  python -m portal.autenticacao
"""
import getpass
import hashlib
import hmac
import os
import secrets

ALGORITMO = "pbkdf2_sha256"
ITERACOES = 600_000


class ConfiguracaoLoginAusente(RuntimeError):
    pass


def gerar_hash(senha, iteracoes=ITERACOES, sal=None):
    sal = sal or secrets.token_bytes(16)
    resumo = hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), sal, iteracoes)
    return f"{ALGORITMO}${iteracoes}${sal.hex()}${resumo.hex()}"


def senha_confere(senha, hash_guardado):
    try:
        algoritmo, iteracoes, sal, esperado = hash_guardado.split("$")
    except ValueError:
        raise ConfiguracaoLoginAusente("PORTAL_SENHA_HASH em formato inválido: gere com python -m portal.autenticacao")
    if algoritmo != ALGORITMO:
        raise ConfiguracaoLoginAusente(f"Algoritmo não suportado em PORTAL_SENHA_HASH: {algoritmo}")
    calculado = hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), bytes.fromhex(sal), int(iteracoes)).hex()
    return hmac.compare_digest(calculado, esperado)


def autenticar(usuario, senha, ambiente=None):
    ambiente = os.environ if ambiente is None else ambiente
    usuario_esperado, hash_guardado = ambiente.get("PORTAL_USUARIO"), ambiente.get("PORTAL_SENHA_HASH")
    if not usuario_esperado or not hash_guardado:
        raise ConfiguracaoLoginAusente("Defina PORTAL_USUARIO e PORTAL_SENHA_HASH (ver .env.example).")
    # Confere a senha mesmo com usuário errado, para o tempo de resposta não revelar o usuário.
    senha_ok = senha_confere(senha, hash_guardado)
    return hmac.compare_digest(usuario.encode("utf-8"), usuario_esperado.encode("utf-8")) and senha_ok


if __name__ == "__main__":
    primeira = getpass.getpass("Senha do portal: ")
    if primeira != getpass.getpass("Repita a senha: "):
        raise SystemExit("As senhas não conferem.")
    print(f"PORTAL_SENHA_HASH={gerar_hash(primeira)}")
