"""
Publicação dos vereditos das diretrizes em CCIH_AUDITORIA_PROCESSADA, a tabela lida pelo portal.

  linha_auditoria.py   linha do dataset + Avaliacao → linha da tabela (puro)
  local_internacao.py  interpretação de LC_INTERNACAO no formato do job legado (puro)
  repositorio_mysql.py gravação idempotente por (diretriz, versão do motor, atendimento) e desfazer por lote

Depende de src.motor; o núcleo não depende daqui. Entrada: publicar_auditorias.py.
"""
