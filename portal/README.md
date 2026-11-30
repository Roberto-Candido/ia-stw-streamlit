# Portal de auditoria (Streamlit)

Painel da CCIH sobre `CCIH_AUDITORIA_PROCESSADA`, agora com todas as diretrizes do ia-stw.
Substitui o `production-portal` do repositório antigo.

## Rodar

```powershell
python -m pip install -r portal/requirements.txt
python -m portal.autenticacao          # gera o PORTAL_SENHA_HASH para o .env
streamlit run portal/app.py            # da raiz do projeto
```

`.env` (ver `.env.example`):

| Variável | Uso |
|---|---|
| `PORTAL_USUARIO`, `PORTAL_SENHA_HASH` | login (não há mais usuário e senha fixos no código) |
| `PORTAL_MOSTRAR_LEGADO` | versão 1 (motor legado, só ITU) no painel e na avaliação · `nao` (padrão): escondida · `sim`: aparece |
| `PORTAL_FONTE_ITU` | motor legado (v1), só com `PORTAL_MOSTRAR_LEGADO=sim` · `mysql` (padrão): lida do banco · `ficticio`: ITU fictícia marcada como v1 |
| `PORTAL_FONTE_NOVAS` | motor ia-stw (v2, todas as diretrizes, **inclusive a ITU**) · `ficticio` (padrão): dados fictícios · `mysql`: o que o `publicar_auditorias.py` gravou |
| `MYSQL_*` | mesmas variáveis e TLS do `publicar_auditorias.py`; o portal só faz `SELECT` |

Com o padrão, o portal mostra só dados fictícios do ia-stw (v2) e não usa banco. Com
`PORTAL_MOSTRAR_LEGADO=sim`, a ITU aparece nas duas versões: v1 do banco (ou fictícia) e v2.

## Páginas

| Página | O que faz |
|---|---|
| 📊 Painel de auditoria | vereditos do motor × auditor gravados em `CCIH_AUDITORIA_PROCESSADA` |
| 🩺 Avaliar prescrição | o médico informa o quadro clínico e a prescrição e o motor devolve o veredito na hora |

### Versões do motor no painel

`VERSAO_MOTOR` (migração `infra/mysql/001`): `v1 · Motor legado (job veredict-engine)` e `v2 · Motor ia-stw`.
Quando os registros da diretriz escolhida têm mais de uma versão, o topo do painel mostra o seletor
**⚙️ Versão do motor**, que mostra ou esconde os registros de cada versão (todas marcadas por padrão); métricas,
gráficos e tabela seguem a escolha. Diretriz com uma versão só não mostra o seletor.
Quando os registros exibidos têm **mais de uma versão**, o painel mostra um aviso com as versões, a seção
"Versões do motor de regras" (casos, % de cada veredito e convergência com o auditor por versão, mais o gráfico)
e a coluna "Versão do motor" na tabela de registros. Com uma versão só, nada disso aparece.

### Avaliar prescrição (tempo real)

Primeiro escolhe-se a diretriz. Se ela tem mais de uma versão de motor (hoje só a ITU), aparece
**⚙️ Versão do motor** para escolher quem avalia o caso; nas demais, o caso vai direto para o ia-stw.

O formulário é em etapas, cada uma liberada só quando a anterior está completa:

1. **Prescrição** — antibióticos e, na v2, a posologia. São obrigatórios (marcados com \*) os campos que a
   árvore da diretriz confere (`simulador.posologia_avaliada`); na ITU, dose, frequência e via.
2. **Quadro clínico** — uma pergunta de cada vez, só as que o caminho do paciente exige.
3. **Resultado** — o botão **✅ Verificar conformidade** só habilita com tudo respondido. O veredito aparece
   depois do clique e some se algum dado mudar, até verificar de novo.

| Versão | Cobertura | Formulário |
|---|---|---|
| v2 · Motor ia-stw (padrão) | todas as diretrizes de `regras/`, com posologia | montado pela árvore da diretriz |
| v1 · Motor legado | ITU (`DIRETRIZES_COBERTAS`), só a escolha do antibiótico | campos fixos que `src/legado/motor_regras_legado.py` lê (`portal/simulador_legado.py`) |

Na v2, as perguntas saem da árvore da diretriz (`portal/simulador.py`), sem código por diretriz: cada
`branching_field` vira uma escolha entre os valores da árvore, cada `range_branching_field` um número, e os
critérios da folha (`critérios_obrigatórios`, `escolha_uma_das_alternativas`) viram perguntas Sim/Não. Só
aparecem as perguntas do caminho do paciente; diretriz nova ou alterada em `regras/` já aparece no formulário.

Toda escolha também permite descrever um paciente fora da diretriz: num campo Sim/Não em que a árvore só tem um
lado (ex.: IPCS só cobre cateter venoso central = SIM), o outro lado é oferecido; nos demais há
"Outro (não previsto na diretriz)". Esses valores dão SEM REGRA, com aviso do que a diretriz cobre. Variantes
de grafia do mesmo valor que levam ao mesmo ramo (NEUROSSIFILIS / NEUROSSÍFILIS) aparecem uma vez.

O formulário pergunta exatamente o que a árvore usa. Campos que o adaptador lê do dataset mas a árvore não usa
(na ITU v2: dias de internação e internação nos últimos 90 dias) não aparecem porque não mudam o veredito.

Quando o quadro clínico está completo, a página mostra o que a diretriz recomenda para o cenário e o veredito
do motor real (`src.motor.avaliacao.avaliar`) para os antibióticos e a posologia informados. **Nada é gravado**
e a página não pede nome nem documento do paciente. O fallback por LLM não é usado aqui.

## Dados fictícios

Enquanto não há o pivot do Oracle, as diretrizes novas usam `portal/ficticios.py`: cada caso de
`regras/<chave>/casos.json` passa pelo motor real e vira linhas da tabela, com identificação, local, sepse
e parecer do auditor sorteados (semente fixa). Os pacientes se chamam "PACIENTE FICTÍCIO", os códigos começam
em 900000000 e o portal mostra um aviso sempre que há dado fictício na tela.

Quando os dados reais forem publicados, troque `PORTAL_FONTE_NOVAS=mysql`.

## Correções em relação ao portal antigo

| Antes | Agora |
|---|---|
| Sepse por `contains('SIM\|S\|TRUE\|1')`: "FALSE" contava como sepse | valor exato (`SIM`, `S`, `TRUE`, `1`…) |
| Convergência contava "Não Avaliado" × "Não Avaliado" como acerto | só casos com veredito do motor e do auditor |
| Veredito por trecho: "NO" em "NORMAL" virava Não Conforme; código 4 ignorado | por palavra inteira; código 4 = parcial |
| `tipo_fonte_antibiotico` inventado como "Auditor" | só aparece se existir no banco |
| Evolução duplicada sem ordem (`keep='last'` aleatório) | a mais recente por `created_at`/`id` |
| Usuário e senha no código; XSRF desligado; credenciais no `deploy.sh` | hash no ambiente; XSRF ligado; sem segredo no repositório |
| Pool global + `cache_resource` sem fechar conexões | uma conexão por carga, fechada no `finally` |
| `except:` sem tipo e `st.error` dentro da camada de dados | erros específicos, mostrados só na tela |
| Filtros nas 3 primeiras colunas com < 50 valores (aleatório) | filtros explícitos: diretriz, versão, unidade, andar, topografia, vereditos, datas |
| Motivo por palavra-chave da justificativa | `MOTIVO_MOTOR` do ia-stw; palavra-chave só nas linhas antigas |

## Implantação no Streamlit (demonstração, dados fictícios)

```sh
python -m portal.exportar_streamlit ../ia-stw-streamlit
```

Gera, fora do projeto, um repositório só com o portal, o motor e as regras (sem `.env`, CSVs, relatórios,
documentos ou extração do Oracle), com `requirements.txt` e `.streamlit/config.toml` próprios. Arquivo
principal: `portal/app.py`. Nos Secrets do Streamlit: `PORTAL_USUARIO` e `PORTAL_SENHA_HASH` (as variáveis de
fonte já têm o padrão de dados fictícios sem a v1). Rodar de novo atualiza a pasta, preservando o `.git`.

## Implantação (Cloud Run)

```sh
docker build -f portal/Dockerfile -t portal-ccih .
```

A imagem já traz a CA do RDS (`MYSQL_SSL_CA`). Configure `MYSQL_*` (as variáveis `db_host`/`db_user`… do portal
antigo não são mais lidas), `PORTAL_USUARIO`, `PORTAL_SENHA_HASH` e `PORTAL_FONTE_*` no Cloud Run, de preferência
pelo Secret Manager.
