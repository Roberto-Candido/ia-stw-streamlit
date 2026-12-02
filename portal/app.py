"""
Portal de auditoria de antimicrobianos (Streamlit).

    streamlit run portal/app.py          (da raiz do projeto)

Fontes dos dados e versão legada (v1) visível ou não: portal/fontes.py (variáveis PORTAL_*).
"""
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

import streamlit as st  # noqa: E402
from dotenv import load_dotenv  # noqa: E402
from pymysql import MySQLError  # noqa: E402

from portal import dominio, estilo, fontes, graficos, pagina_avaliacao, tabela  # noqa: E402
from portal.autenticacao import ConfiguracaoLoginAusente, autenticar  # noqa: E402
from portal.dominio import CLASSES, NAO_AVALIADO, percentual  # noqa: E402
from src.motor.diretrizes import POR_CHAVE  # noqa: E402
from src.publicacao.repositorio_mysql import ConfiguracaoBancoAusente  # noqa: E402

load_dotenv(RAIZ / ".env")
st.set_page_config(page_title="CCIH Auditoria · SENTINELA", page_icon=str(estilo.LOGO), layout="wide")
estilo.aplicar()

TODAS = "Todas as diretrizes"
DIRETRIZ_PADRAO = "ITU"
PREFIXO_FILTRO = "filtro_"
ERROS_DE_CARGA = (MySQLError, ConfiguracaoBancoAusente, fontes.FonteInvalida, OSError)


# ─── Login ────────────────────────────────────────────────────────────────────

def login():
    if st.session_state.get("autenticado"):
        return True
    hero, formulario = st.columns([1.15, 1], gap="large", vertical_alignment="center")
    with hero:
        estilo.hero_login()
    with formulario, estilo.cartao("login"):
        estilo.cabecalho_login()
        with st.form("login", border=False):
            usuario = st.text_input("Usuário", placeholder="Seu usuário", icon=":material/person:")
            senha = st.text_input("Senha", type="password", placeholder="Sua senha", icon=":material/key:")
            if st.form_submit_button("Entrar", type="primary", icon=":material/login:", width="stretch"):
                try:
                    ok = autenticar(usuario, senha)
                except ConfiguracaoLoginAusente as erro:
                    st.error(f"Login não configurado: {erro}")
                    return False
                if ok:
                    st.session_state.update(autenticado=True, usuario=usuario)
                    st.rerun()
                st.error("Usuário ou senha incorretos.")
    return False


# ─── Dados ────────────────────────────────────────────────────────────────────

@st.cache_data(ttl=60, show_spinner=False)
def carregar_dados():
    return dominio.preparar(fontes.carregar())


def nome_da_diretriz(chave):
    diretriz = POR_CHAVE.get(str(chave).lower())
    return diretriz.nome if diretriz else str(chave)


# ─── Barra lateral e filtros ──────────────────────────────────────────────────

def barra_do_usuario():
    st.logo(str(estilo.LOGO), size="large")
    estilo.usuario_lateral(st.session_state.get("usuario", ""))
    if st.sidebar.button("Sair", icon=":material/logout:", width="stretch"):
        st.session_state.clear()
        st.rerun()


def barra_lateral(df):
    if st.sidebar.button("Atualizar dados", icon=":material/refresh:", width="stretch"):
        carregar_dados.clear()
        st.rerun()

    diretrizes = sorted(df[dominio.COL_DIRETRIZ].dropna().unique())
    opcoes = [TODAS, *diretrizes]
    padrao = opcoes.index(DIRETRIZ_PADRAO) if DIRETRIZ_PADRAO in opcoes else 0
    st.sidebar.markdown("---")
    escolha = st.sidebar.selectbox(":material/menu_book: Diretriz", opcoes, index=padrao,
                                   format_func=lambda c: c if c == TODAS else nome_da_diretriz(c))

    configuracao = fontes.configuracao()
    legado = f"ITU legado (v1): **{configuracao['itu']}** · " if configuracao["legado"] else ""
    st.sidebar.caption(f"{legado}Diretrizes das Regras Automatizadas: **{configuracao['novas']}**")
    return diretrizes if escolha == TODAS else [escolha]


def limpar_filtros():
    for chave in [k for k in st.session_state if k.startswith(PREFIXO_FILTRO)]:
        del st.session_state[chave]


def opcoes(df, coluna):
    return sorted(df[coluna].dropna().unique().tolist()) if coluna in df else []


def formulario_filtros(df):
    """Filtros aplicados só ao enviar o formulário; devolve o dicionário para dominio.aplicar_filtros."""
    with st.expander("Filtros", icon=":material/filter_alt:", expanded=False):
        with st.form("filtros", border=False):
            c1, c2, c3 = st.columns(3)
            c1.text_input(":material/person: Nome do paciente", key="filtro_nome")
            c2.text_input(":material/tag: Atendimento ou código do paciente", key="filtro_codigo")
            c3.selectbox(":material/coronavirus: Sepse", ["Todos", "Com sepse", "Sem sepse"], key="filtro_sepse")
            c1.multiselect(":material/local_hospital: Tipo de unidade", opcoes(df, dominio.COL_UNIDADE), key="filtro_unidades", placeholder="Selecione")
            andares = [int(a) for a in opcoes(df, dominio.COL_ANDAR)]
            c2.multiselect(":material/apartment: Andar", andares, format_func=lambda a: f"{a}º andar", key="filtro_andares", placeholder="Selecione")
            c3.multiselect(":material/biotech: Topografia", opcoes(df, dominio.COL_TOPOGRAFIA), key="filtro_topografias", placeholder="Selecione")
            c1.multiselect(":material/smart_toy: Avaliação das Regras Automatizadas", [*CLASSES, NAO_AVALIADO], key="filtro_vereditos_ia", placeholder="Selecione")
            c2.multiselect(":material/clinical_notes: Avaliação do auditor", [*CLASSES, NAO_AVALIADO], key="filtro_vereditos_auditor", placeholder="Selecione")
            c1.date_input(":material/calendar_month: Atendimento de", value=None, format="DD/MM/YYYY", key="filtro_data_inicio")
            c2.date_input(":material/event: Atendimento até", value=None, format="DD/MM/YYYY", key="filtro_data_fim")
            aplicar, limpar = st.columns(2)
            aplicar.form_submit_button("Aplicar filtros", type="primary", icon=":material/check:", width="stretch")
            limpar.form_submit_button("Limpar filtros", icon=":material/close:", on_click=limpar_filtros, width="stretch")
    return {k.removeprefix(PREFIXO_FILTRO): v for k, v in st.session_state.items() if k.startswith(PREFIXO_FILTRO)}


# ─── Painel ───────────────────────────────────────────────────────────────────

def mostrar(figura, mensagem_vazia, chave, rotulo=None, icone="bar_chart"):
    """Gráfico dentro de um cartão. O título do gráfico (ou `rotulo`) vai para o cabeçalho do cartão, para que
    todos os cartões tenham o mesmo padrão de título."""
    if figura is not None and figura.layout.title.text:
        rotulo = rotulo or figura.layout.title.text
        figura.update_layout(title=None)
    with estilo.cartao(chave):
        if rotulo:
            estilo.rotulo_cartao(rotulo, icone)
        if figura is None:
            st.info(mensagem_vazia, icon=":material/info:")
        else:
            st.plotly_chart(figura, width="stretch", theme=None, config={"displaylogo": False})


def metricas(df):
    resumo = dominio.resumo_convergencia(df)
    total, base = resumo["total"], resumo["comparaveis"]
    colunas = st.columns(5)
    with colunas[0]:
        estilo.kpi("Casos", total, "assignment", "total de casos")
    with colunas[1]:
        estilo.kpi("Avaliados pelos dois", percentual(base, total), "balance", "do total",
                   ajuda="Casos com veredito das Regras Automatizadas e do auditor; só eles entram na convergência.")
    with colunas[2]:
        estilo.kpi("Convergentes", percentual(resumo["convergentes"], base), "check_circle", "dos avaliados")
    with colunas[3]:
        estilo.kpi("Divergentes", percentual(resumo["divergentes"], base), "cancel", "dos avaliados")
    with colunas[4]:
        estilo.kpi("Com sepse", percentual(resumo["sepse"], total), "coronavirus", "do total")

    estilo.secao("Convergência entre Regras Automatizadas e auditor", "fact_check", "Casos convergentes por classificação")
    colunas = st.columns(3)
    for coluna, classe, (icone, cor, cor_texto) in zip(colunas, CLASSES, (
            ("verified", estilo.CONFORME, estilo.CONFORME_TEXTO),
            ("error", estilo.PARCIAL, estilo.PARCIAL_TEXTO),
            ("dangerous", estilo.NAO_CONFORME, estilo.NAO_CONFORME_TEXTO))):
        with coluna:
            estilo.kpi(classe, percentual(resumo["por_classe"][classe], base), icone, "dos avaliados",
                       cor=cor, cor_texto=cor_texto, medidor=True)
    return resumo


def versoes_do_motor(df):
    """Comparação entre as versões do motor, só quando os dados exibidos têm mais de uma."""
    estilo.secao("Versões das Regras Automatizadas", "settings")
    with estilo.cartao("versoes"):
        st.dataframe(dominio.resumo_por_versao(df), hide_index=True, width="stretch")
    mostrar(graficos.conformidade_por_versao(df), "Sem vereditos das Regras Automatizadas para comparar versões.", "grafico-versoes", icone="stacked_bar_chart")


def painel(df, varias_diretrizes):
    resumo = metricas(df)

    if len(dominio.versoes(df)) > 1:
        versoes_do_motor(df)

    if varias_diretrizes:
        estilo.secao("Comparativo entre diretrizes", "stacked_bar_chart")
        mostrar(graficos.conformidade_por_diretriz(df), "Sem vereditos das Regras Automatizadas para comparar diretrizes.",
                "diretrizes", icone="stacked_bar_chart")

    estilo.secao("Parecer das Regras Automatizadas e do auditor", "compare", "Como cada um classificou os casos")
    mostrar(graficos.parecer_motor_auditor(df), "Sem vereditos das Regras Automatizadas nem pareceres do auditor.", "parecer",
            icone="stacked_bar_chart")

    estilo.secao("Convergência e divergência", "compare_arrows")
    esquerda, direita = st.columns(2)
    with esquerda:
        mostrar(graficos.convergencia_por_classe(resumo), "Nenhum caso convergente.", "convergencia", icone="donut_small")
    with direita:
        mostrar(graficos.motivos_divergencia(df), "Nenhuma divergência.", "divergencia", icone="sort")

    estilo.secao("Motivos de não conformidade", "report")
    esquerda, direita = st.columns(2)
    with esquerda:
        mostrar(graficos.motivos_motor(df), "Sem não conformidades das Regras Automatizadas.", "motivos-motor",
                "Regras Automatizadas", "smart_toy")
    with direita:
        mostrar(graficos.motivos_auditor(df), "Sem não conformidades do auditor.", "motivos-auditor",
                "Auditor", "clinical_notes")

    estilo.secao("Local de internação", "local_hospital")
    esquerda, direita = st.columns(2)
    with esquerda:
        mostrar(graficos.casos_por_unidade(df), "Sem dados de tipo de unidade.", "casos-unidade", icone="local_hospital")
        mostrar(graficos.conformidade_por_unidade(df), "Sem dados de conformidade por unidade.",
                "conformidade-unidade", icone="fact_check")
    with direita:
        mostrar(graficos.casos_por_andar(df), "Sem dados de andar.", "casos-andar", icone="apartment")
        mostrar(graficos.sepse_por_unidade(df), "Sem dados de sepse por unidade.", "sepse-unidade", icone="coronavirus")


def registros(df):
    cabecalho, todas, csv, excel = st.columns([2.4, 1.4, 1, 1], vertical_alignment="bottom")
    with cabecalho:
        estilo.secao(f"Registros ({len(df)})", "table_view")
    todas_as_colunas = todas.toggle("Todas as colunas")
    exibida = tabela.montar(df, todas_as_colunas)
    sufixo = datetime.now().strftime("%d%m%Y_%H%M")
    csv.download_button("CSV", tabela.para_csv(exibida), f"auditoria_{sufixo}.csv", "text/csv",
                        icon=":material/download:", width="stretch")
    excel.download_button("Excel", tabela.para_excel(exibida), f"auditoria_{sufixo}.xlsx",
                          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                          icon=":material/table_chart:", width="stretch")
    with estilo.cartao("registros"):
        st.dataframe(tabela.estilizar(exibida), width="stretch", height=600)


def seletor_de_versao(versoes, diretrizes):
    """Versões do motor exibidas (todas por padrão). Só aparece quando há mais de uma versão; a chave muda com a
    diretriz para a seleção recomeçar com as versões que ela tem."""
    if len(versoes) < 2:
        return versoes
    return st.segmented_control(
        ":material/tune: Versão das Regras Automatizadas", versoes, selection_mode="multi", default=versoes, format_func=dominio.nome_versao,
        key=f"versoes_{'_'.join(map(str, diretrizes))}_{'_'.join(map(str, versoes))}",
        help="Clique para mostrar ou esconder os registros de cada versão das Regras Automatizadas.")


def painel_de_auditoria():
    try:
        with st.spinner("Carregando dados..."):
            df = carregar_dados()
    except ERROS_DE_CARGA as erro:
        st.error(f"Não foi possível carregar os dados: {erro}")
        if st.button("Tentar novamente"):
            carregar_dados.clear()
            st.rerun()
        return
    if df.empty:
        st.warning("Não há dados para exibir.")
        return

    diretrizes = barra_lateral(df)
    selecionado = df[df[dominio.COL_DIRETRIZ].isin(diretrizes)]
    estilo.cabecalho("Auditoria de antimicrobianos",
                     TODAS if len(diretrizes) > 1 else nome_da_diretriz(diretrizes[0]), "monitoring",
                     chips=(("calendar_today", datetime.now().strftime("%d/%m/%Y")),))
    versoes = dominio.versoes(selecionado)
    versoes_escolhidas = seletor_de_versao(versoes, diretrizes)
    if len(versoes) > 1:
        if not versoes_escolhidas:
            st.warning("Selecione ao menos uma versão das Regras Automatizadas.")
            return
        selecionado = dominio.aplicar_filtros(selecionado, {"versoes": versoes_escolhidas})

    filtrado = dominio.aplicar_filtros(selecionado, formulario_filtros(selecionado))
    if filtrado.empty:
        st.warning("Nenhum registro com esses filtros.")
        return
    versoes = dominio.versoes(filtrado)
    if len(versoes) > 1:
        st.info("Estes registros foram avaliados por mais de uma versão das Regras Automatizadas: "
                + " · ".join(f"**{dominio.nome_versao(v)}**" for v in versoes)
                + ". A comparação está logo abaixo das métricas e a versão aparece em cada registro.", icon=":material/tune:")
    painel(filtrado, len(diretrizes) > 1)
    registros(filtrado)


def main():
    if not login():
        return
    barra_do_usuario()
    pagina = st.navigation([
        st.Page(painel_de_auditoria, title="Painel de auditoria", icon=":material/dashboard:", default=True),
        st.Page(pagina_avaliacao.mostrar, title="Avaliar prescrição", icon=":material/stethoscope:", url_path="avaliar"),
    ])
    pagina.run()


main()
