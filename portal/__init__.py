"""
Portal de auditoria (Streamlit) sobre CCIH_AUDITORIA_PROCESSADA.

  dominio.py      regras puras: padronização de vereditos, sepse, motivos, convergência, filtros
  fontes.py       carga dos dados: MySQL (ITU do job legado e o que o ia-stw publicou) e dados fictícios
  ficticios.py    dados fictícios das diretrizes novas, avaliados pelo motor real a partir dos casos.json
  graficos.py     figuras Plotly
  tabela.py       tabela de registros e exportação (CSV/Excel)
  autenticacao.py login por usuário e hash de senha em variáveis de ambiente
  app.py          tela (Streamlit)

Rodar: streamlit run portal/app.py   (da raiz do projeto)
"""
