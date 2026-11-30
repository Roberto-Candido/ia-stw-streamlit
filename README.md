# Portal CCIH — demonstração com dados fictícios

Gerado por `python -m portal.exportar_streamlit` a partir do projeto ia-stw. **Não edite aqui**: altere no
ia-stw e gere de novo.

- Arquivo principal: `portal/app.py`
- Dados: pacientes fictícios gerados dos casos de exemplo de cada diretriz (`regras/*/casos.json`) e
  avaliados pelo motor real. Não há banco nem dados de pacientes.
- A versão 1 da ITU (motor legado) fica escondida.

## Secrets (Settings → Secrets)

```toml
PORTAL_USUARIO = "..."
PORTAL_SENHA_HASH = "pbkdf2_sha256$..."   # gere com: python -m portal.autenticacao
PORTAL_FONTE_NOVAS = "ficticio"
PORTAL_MOSTRAR_LEGADO = "nao"
```
