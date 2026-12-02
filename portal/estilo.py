"""
Identidade visual do portal (só aparência): paleta Clarity, CSS global, template Plotly e blocos de layout
reutilizáveis (cabeçalho, título de seção, cartões, indicadores e tela de login). Nenhuma regra de negócio aqui.

Direção "clínico claro": superfícies brancas, acentos no azul Clarity (#1C55AA), status híbrido
(conforme e parcial em azuis, só o não conforme em cor quente). Tipografia Inter, raios 8/12/14 px.
"""
import base64
import re
from functools import lru_cache
from html import escape
from pathlib import Path

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

LOGO = Path(__file__).resolve().parent / "assets" / "clarity-logo.png"

# ─── Paleta ───────────────────────────────────────────────────────────────────
NAVY = "#293F91"
NAVY_PROFUNDO = "#1B2E6B"
AZUL = "#1C55AA"
AZUL_CLARO = "#6E9DE2"
AZUL_PALIDO = "#A9C6EF"
AZUL_SUAVE = "#EDF3FC"
TEAL = "#7DBDC2"
TEAL_ESCURO = "#2E8C93"
FUNDO = "#F4F6FA"
SUPERFICIE = "#FFFFFF"
BORDA = "#E3E8F0"
TRILHO = "#EDF1F7"  # fundo de barras de progresso (medidores)
TEXTO = "#142045"
TEXTO_SUAVE = "#47536B"
TEXTO_FRACO = "#69758C"
DOURADO = "#C9A24A"

# Status híbrido (validado: contraste, daltonismo e separação entre os três tons).
CONFORME = AZUL
PARCIAL = AZUL_CLARO
NAO_CONFORME = "#E0605E"
NAO_AVALIADO = "#CBD3DE"
# Variantes para texto (números grandes), com contraste suficiente sobre branco.
CONFORME_TEXTO = AZUL
PARCIAL_TEXTO = "#3F6FB5"
NAO_CONFORME_TEXTO = "#C2423F"

# Nomes antigos mantidos para quem importa (gráficos, tabela).
VERDE, AMBAR, VERMELHO, CINZA = CONFORME, PARCIAL, NAO_CONFORME, NAO_AVALIADO

# Séries sem significado de status (ex.: categorias livres).
SERIES = (AZUL, TEAL, AZUL_CLARO, NAVY, AZUL_PALIDO, TEAL_ESCURO, CINZA)
FONTE = "Inter, 'Segoe UI', system-ui, -apple-system, sans-serif"
FONTE_TITULO = FONTE


# ─── Plotly ───────────────────────────────────────────────────────────────────

def _registrar_template_plotly():
    eixo = dict(gridcolor="#EEF1F6", griddash="dot", zerolinecolor=BORDA, linecolor=BORDA, showline=False,
                ticks="", title=dict(font=dict(size=13, color=TEXTO_SUAVE), standoff=10),
                tickfont=dict(size=13, color=TEXTO_SUAVE), automargin=True)
    pio.templates["clarity"] = go.layout.Template(layout=dict(
        font=dict(family=FONTE, color=TEXTO, size=14),
        title=dict(font=dict(family=FONTE, size=15, color=TEXTO), x=0, xanchor="left"),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", separators=",.",
        colorway=list(SERIES), xaxis=dict(eixo, showgrid=False), yaxis=eixo,
        hoverlabel=dict(bgcolor=SUPERFICIE, bordercolor=BORDA, font=dict(family=FONTE, color=TEXTO, size=14)),
        legend=dict(font=dict(size=14, color=TEXTO_SUAVE), bgcolor="rgba(0,0,0,0)", itemsizing="constant",
                    traceorder="normal"),
        barcornerradius=4,
        modebar=dict(bgcolor="rgba(0,0,0,0)", color=TEXTO_FRACO, activecolor=AZUL),
    ))
    pio.templates.default = "plotly_white+clarity"


_registrar_template_plotly()


# ─── Recursos ─────────────────────────────────────────────────────────────────

@lru_cache(maxsize=1)
def logo_base64():
    return base64.b64encode(LOGO.read_bytes()).decode()


def icone(nome, classe=""):
    """Ícone Material Symbols (a fonte já vem com o Streamlit) para usar dentro de HTML."""
    return f"<span class='ic {classe}'>{escape(nome)}</span>"


def decimal_br(texto):
    """'74.4%' → '74,4%' (só exibição)."""
    return re.sub(r"(\d)\.(\d)", r"\1,\2", str(texto))


# ─── CSS global ───────────────────────────────────────────────────────────────

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

:root {{
  --navy: {NAVY}; --navy-profundo: {NAVY_PROFUNDO}; --azul: {AZUL}; --azul-claro: {AZUL_CLARO};
  --azul-suave: {AZUL_SUAVE}; --teal: {TEAL}; --fundo: {FUNDO}; --superficie: {SUPERFICIE};
  --borda: {BORDA}; --trilho: {TRILHO}; --texto: {TEXTO}; --texto-suave: {TEXTO_SUAVE}; --texto-fraco: {TEXTO_FRACO};
  --sombra: 0 1px 2px rgba(16,24,40,.04), 0 2px 6px rgba(16,24,40,.04);
  --sombra-media: 0 1px 2px rgba(16,24,40,.04), 0 8px 24px rgba(20,32,69,.06);
  --raio-sm: 8px; --raio: 12px; --raio-lg: 14px;
}}

/* Escala tipográfica: um degrau acima do padrão do Streamlit em telas grandes. */
html {{ font-size: 16px; }}
@media (min-width: 1100px) {{ html {{ font-size: 17px; }} }}

html, body, .stApp, .stMarkdown, button, input, textarea, select, [data-testid="stMarkdownContainer"] {{
  font-family: {FONTE};
  -webkit-font-smoothing: antialiased; text-rendering: optimizeLegibility;
}}
h1, h2, h3, h4, h5, h6 {{ font-family: {FONTE} !important; letter-spacing: -0.02em; color: var(--texto); }}
[data-testid="stMain"] p, [data-testid="stMain"] li {{ color: var(--texto); }}
[data-testid="stBaseButton-primary"] *, [data-testid="stBaseButton-primaryFormSubmit"] * {{ color: #FFFFFF !important; }}

.stApp {{ background: var(--fundo); }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stMainBlockContainer"] {{ padding: 2rem 2.5rem 4rem; max-width: 1380px; }}
#MainMenu, footer, [data-testid="stStatusWidget"] {{ visibility: hidden; }}

.ic {{
  font-family: 'Material Symbols Rounded'; font-weight: normal; font-style: normal; line-height: 1;
  letter-spacing: normal; text-transform: none; display: inline-block; white-space: nowrap;
  -webkit-font-feature-settings: 'liga'; font-feature-settings: 'liga'; -webkit-font-smoothing: antialiased;
  vertical-align: middle;
}}

/* ── Barra lateral (clara) ── */
[data-testid="stSidebar"] {{ background: var(--superficie); border-right: 1px solid var(--borda); }}
[data-testid="stSidebarUserContent"] {{ padding: 0 1.25rem 1.5rem; }}
[data-testid="stSidebarHeader"] {{ padding: 1.5rem 1.25rem .75rem 1.4rem; }}
[data-testid="stSidebarLogo"] {{ height: 2.4rem !important; max-width: none; }}
[data-testid="stSidebarNav"] {{ padding: 0 .75rem; }}
[data-testid="stSidebarNavLink"] {{
  border-radius: var(--raio-sm); padding: .6rem .8rem; margin: 2px 0; transition: background .15s;
}}
[data-testid="stSidebarNavLink"]:hover {{ background: #F4F7FB; }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{ background: var(--azul-suave); box-shadow: inset 3px 0 0 var(--azul); }}
[data-testid="stSidebarNavLink"] p {{ font-size: 1rem; font-weight: 500; color: var(--texto-suave) !important; }}
[data-testid="stSidebarNavLink"][aria-current="page"] p {{ color: var(--azul) !important; font-weight: 600; }}
[data-testid="stSidebarNavLink"] [data-testid="stIconMaterial"] {{ color: var(--texto-fraco) !important; }}
[data-testid="stSidebarNavLink"][aria-current="page"] [data-testid="stIconMaterial"] {{ color: var(--azul) !important; }}
[data-testid="stSidebar"] label[data-testid="stWidgetLabel"] p {{ font-size: .75rem !important; font-weight: 600;
  letter-spacing: .08em; text-transform: uppercase; color: var(--texto-fraco) !important; }}
[data-testid="stSidebar"] label[data-testid="stWidgetLabel"] span[role="img"] {{ display: none !important; }}
[data-testid="stSidebar"] [data-testid="stSelectbox"] div:has(> input) {{
  background: var(--superficie) !important; border: 1px solid var(--borda) !important; border-radius: var(--raio-sm) !important;
}}
[data-testid="stSidebar"] [data-testid="stSelectbox"] div:has(> input):hover {{ border-color: var(--azul) !important; }}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {{ font-size: .82rem; color: var(--texto-fraco) !important; }}
[data-testid="stSidebar"] hr {{ border-color: var(--borda); margin: 1rem 0; }}
[data-testid="stSidebar"] .stButton button {{
  background: var(--superficie); border: 1px solid var(--borda); border-radius: var(--raio-sm); color: var(--texto-suave);
  min-height: 42px; font-size: .95rem; font-weight: 500; box-shadow: none;
}}
[data-testid="stSidebar"] .stButton button:hover {{ border-color: var(--azul); color: var(--azul); background: var(--azul-suave); }}

.usuario {{
  display: flex; align-items: center; gap: .75rem; padding: .75rem .8rem; margin: .25rem 0;
  border-radius: var(--raio); background: #F7F9FC; border: 1px solid var(--borda);
}}
.usuario .avatar {{
  width: 38px; height: 38px; border-radius: 50%; display: grid; place-items: center; flex: none;
  background: var(--azul); color: #fff; font-weight: 600; font-size: .95rem;
}}
.usuario .nome {{ font-weight: 600; font-size: 1rem; line-height: 1.25; color: var(--texto); }}
.usuario .papel {{ font-size: .82rem; color: var(--texto-fraco); }}

/* ── Cabeçalho das páginas (branco, acento azul) ── */
.cabecalho {{
  position: relative; overflow: hidden; border-radius: var(--raio-lg); padding: 1.6rem 1.9rem;
  background: var(--superficie); border: 1px solid var(--borda); box-shadow: var(--sombra);
}}
.cabecalho::before {{ content: ""; position: absolute; left: 0; top: 0; right: 0; height: 4px;
  background: linear-gradient(90deg, var(--azul), var(--teal)); }}
.cabecalho .linha {{ display: flex; align-items: center; gap: 1.1rem; }}
.cabecalho .selo {{
  width: 52px; height: 52px; border-radius: 12px; display: grid; place-items: center; flex: none;
  background: var(--azul-suave); color: var(--azul);
}}
.cabecalho .selo .ic {{ font-size: 28px; }}
.cabecalho .textos {{ min-width: 0; }}
.cabecalho .sobre {{ font-size: .78rem; letter-spacing: .14em; text-transform: uppercase; color: var(--azul); font-weight: 700; }}
.cabecalho h1 {{ color: var(--texto) !important; font-size: 2rem; font-weight: 800; margin: .15rem 0 .2rem; padding: 0;
  line-height: 1.15; letter-spacing: -0.025em; }}
.cabecalho .sub {{ color: var(--texto-suave); font-size: 1.05rem; }}
.cabecalho .chips {{ margin-left: auto; display: flex; gap: .5rem; flex-wrap: wrap; justify-content: flex-end; }}
.chip {{
  display: inline-flex; align-items: center; gap: .4rem; padding: .4rem .8rem; border-radius: 999px;
  font-size: .9rem; font-weight: 500; background: #F4F7FB; border: 1px solid var(--borda); color: var(--texto-suave);
  white-space: nowrap; font-variant-numeric: tabular-nums;
}}
.chip .ic {{ font-size: 17px; color: var(--azul); }}

/* ── Títulos de seção ── */
.secao {{ display: flex; align-items: center; gap: .7rem; margin: 1.75rem 0 0; }}
.secao .ic {{
  font-size: 21px; color: var(--azul); background: var(--azul-suave); width: 38px; height: 38px;
  border-radius: 10px; display: grid; place-items: center; flex: none;
}}
.secao .t {{ font-size: 1.3rem; font-weight: 700; color: var(--texto); letter-spacing: -0.015em; line-height: 1.25; }}
.secao .d {{ font-size: .95rem; color: var(--texto-suave); line-height: 1.35; }}

/* ── Cartões ── */
div[class*="st-key-cartao-"] {{
  background: var(--superficie); border: 1px solid var(--borda) !important; border-radius: var(--raio) !important;
  box-shadow: var(--sombra); padding: 1.15rem 1.35rem .6rem; gap: .25rem !important;
}}
.rotulo-card {{
  display: flex; align-items: center; gap: .55rem; font-weight: 600; font-size: 1.08rem; color: var(--texto);
  padding-bottom: .8rem; border-bottom: 1px solid #EEF1F6;
}}
.rotulo-card .ic {{ font-size: 21px; color: var(--azul); }}

/* ── Indicadores (KPI) ── */
.kpi {{
  height: 100%; background: var(--superficie); border: 1px solid var(--borda); border-radius: var(--raio);
  box-shadow: var(--sombra); padding: 1.15rem 1.25rem 1.2rem; display: flex; flex-direction: column; gap: .35rem;
  position: relative; overflow: hidden;
}}
.kpi .topo {{ display: flex; align-items: center; gap: .5rem; color: var(--texto-suave); font-size: .95rem; font-weight: 500; }}
.kpi .topo .ic {{ font-size: 20px; color: var(--azul); }}
.kpi .topo .ajuda {{ margin-left: auto; font-size: 18px; color: var(--texto-fraco); cursor: help; }}
.kpi .numero {{ font-size: 2.35rem; font-weight: 800; color: var(--texto); letter-spacing: -0.03em; line-height: 1.05;
  font-variant-numeric: tabular-nums; margin-top: .2rem; }}
.kpi .rodape {{ display: flex; flex-direction: column; align-items: flex-start; gap: .05rem; font-size: .9rem;
  color: var(--texto-fraco); line-height: 1.35; }}
.kpi.status .rodape {{ flex-direction: row; align-items: baseline; gap: .4rem; flex-wrap: wrap; }}
/* Rótulos com espaço para duas linhas: os números ficam na mesma altura em todos os cards. */
.kpi:not(.status) .topo {{ min-height: 2.7em; align-items: flex-start; }}
.kpi .topo .ic {{ margin-top: .1em; }}
/* Cards de uma mesma linha com a mesma altura. */
[data-testid="stHorizontalBlock"]:has(.kpi) {{ align-items: stretch !important; }}
[data-testid="stColumn"]:has(.kpi) [data-testid="stVerticalBlock"],
[data-testid="stColumn"]:has(.kpi) [data-testid="stElementContainer"],
[data-testid="stColumn"]:has(.kpi) .stHtml {{ height: 100%; }}
.kpi .pct {{ font-weight: 700; font-size: 1rem; color: var(--azul); font-variant-numeric: tabular-nums; }}
.kpi .medidor {{ height: 6px; border-radius: 999px; background: var(--trilho); overflow: hidden; margin-top: .55rem; }}
.kpi .medidor span {{ display: block; height: 100%; border-radius: 999px; }}
.kpi.status {{ padding-left: 1.45rem; }}
.kpi.status::before {{ content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px; background: var(--cor); }}
.kpi.status .topo {{ color: var(--texto); font-weight: 600; font-size: 1rem; }}
.kpi.status .topo .ic, .kpi.status .numero, .kpi.status .pct {{ color: var(--cor-texto); }}
.kpi.status .numero {{ font-size: 2.6rem; }}

/* ── Formulários, expansores e botões ── */
[data-testid="stExpander"] details {{
  background: var(--superficie); border: 1px solid var(--borda); border-radius: var(--raio); box-shadow: var(--sombra);
}}
[data-testid="stExpander"] summary p {{ font-weight: 600; font-size: 1.02rem; }}
[data-testid="stExpander"] summary [data-testid="stIconMaterial"] {{ color: var(--azul); }}
[data-testid="stForm"] {{ border: none; padding: 0; }}
[data-testid="stMain"] label[data-testid="stWidgetLabel"] p {{ font-size: .95rem; font-weight: 500; color: var(--texto-suave); }}
[data-testid="stMain"] label[data-testid="stWidgetLabel"] span[role="img"] {{ color: var(--azul); }}
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button {{
  border-radius: var(--raio-sm); font-weight: 500; font-size: 1rem; min-height: 44px; transition: background .15s, border-color .15s;
}}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"],
[data-testid="stMain"] [data-testid="stBaseButton-secondaryFormSubmit"] {{
  background: var(--superficie); border: 1px solid var(--borda); color: var(--texto); box-shadow: var(--sombra);
}}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:hover,
[data-testid="stMain"] [data-testid="stBaseButton-secondaryFormSubmit"]:hover {{ border-color: var(--azul); color: var(--azul); }}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{
  background: var(--azul); border: 1px solid var(--azul); box-shadow: 0 1px 2px rgba(28,85,170,.2);
}}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {{
  background: var(--navy); border-color: var(--navy);
}}
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {{ border-radius: var(--raio-sm) !important; }}
[data-testid="stDataFrame"] {{ border-radius: var(--raio-sm); overflow: hidden; }}
[data-testid="stAlert"] {{ border-radius: var(--raio-sm); }}
[data-testid="stCaptionContainer"] p {{ font-size: .95rem; color: var(--texto-suave); }}
[data-testid="stPlotlyChart"] .modebar {{ opacity: 0; transition: opacity .15s; }}
[data-testid="stPlotlyChart"]:hover .modebar {{ opacity: .8; }}
[data-testid="stMain"] hr {{ border-color: var(--borda); }}
/* Dica "Press Enter to submit form" do Streamlit: sobrepõe o texto dos campos (principalmente no celular). */
[data-testid="InputInstructions"] {{ display: none !important; }}
/* Botões Fork/GitHub que o Streamlit Cloud injeta no topo: sobrepõem o conteúdo. */
[data-testid="stToolbarActions"], [data-testid="stAppDeployButton"] {{ display: none !important; }}

/* ── Login ── */
.login-hero {{
  position: relative; overflow: hidden; min-height: 76vh; border-radius: var(--raio-lg); padding: 2.75rem;
  background: linear-gradient(150deg, var(--navy-profundo) 0%, var(--navy) 50%, var(--azul) 100%);
  color: #fff; display: flex; flex-direction: column; box-shadow: var(--sombra-media);
}}
.login-hero::after {{ content: ""; position: absolute; width: 520px; height: 520px; right: -220px; top: -220px; border-radius: 50%;
  border: 1px solid rgba(255,255,255,.07); box-shadow: 0 0 0 80px rgba(255,255,255,.02), 0 0 0 160px rgba(255,255,255,.015); }}
.login-hero > * {{ position: relative; z-index: 1; }}
.login-hero .marca {{ display: flex; align-items: center; gap: .75rem; }}
.login-hero .marca img {{ width: 42px; }}
.login-hero .marca span {{ font-weight: 700; letter-spacing: .24em; font-size: 1rem; }}
.login-hero .meio {{ margin: auto 0; padding: 2rem 0; }}
.login-hero .sobre {{ color: var(--teal); font-weight: 600; letter-spacing: .14em; text-transform: uppercase; font-size: .8rem; }}
.login-hero h1 {{ color: #fff !important; font-size: 2.4rem; font-weight: 800; line-height: 1.12; margin: .6rem 0 .9rem;
  padding: 0; letter-spacing: -0.03em; max-width: 28rem; }}
.login-hero p {{ color: rgba(255,255,255,.82); font-size: 1.08rem; max-width: 30rem; line-height: 1.6; margin: 0; }}
.login-hero ul {{ list-style: none; padding: 0; margin: 1.75rem 0 0; display: grid; gap: .75rem; }}
.login-hero li {{ display: flex; align-items: center; gap: .75rem; color: rgba(255,255,255,.9); font-size: 1rem; }}
.login-hero li .ic {{
  font-size: 19px; width: 34px; height: 34px; border-radius: var(--raio-sm); display: grid; place-items: center;
  background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.14); color: var(--teal);
}}
.login-hero .rodape {{ font-size: .85rem; color: rgba(255,255,255,.6); }}
.login-cabecalho {{ margin-bottom: 1rem; }}
.login-cabecalho .ic {{
  font-size: 24px; color: var(--azul); background: var(--azul-suave); width: 48px; height: 48px; border-radius: 12px;
  display: grid; place-items: center; margin-bottom: 1rem;
}}
.login-cabecalho h2 {{ font-size: 1.65rem; font-weight: 800; margin: 0; padding: 0; letter-spacing: -0.025em; }}
.login-cabecalho p {{ color: var(--texto-suave); margin: .35rem 0 0; font-size: 1.02rem; }}
.st-key-cartao-login {{ padding: 2.1rem 2.1rem 1.6rem !important; max-width: 460px; margin: 0 auto; }}

/* ── Avaliar prescrição ── */
.resultado {{
  display: flex; align-items: center; gap: 1rem; padding: 1.1rem 1.35rem; border-radius: var(--raio);
  background: var(--superficie); border: 1px solid var(--borda); box-shadow: var(--sombra); margin: .25rem 0 .5rem;
}}
.resultado .badge {{ width: 48px; height: 48px; border-radius: 12px; display: grid; place-items: center; flex: none; color: #fff; }}
.resultado .badge .ic {{ font-size: 26px; }}
.resultado .rotulo {{ font-size: .78rem; letter-spacing: .12em; text-transform: uppercase; color: var(--texto-fraco); font-weight: 600; }}
.resultado .status {{ font-size: 1.45rem; font-weight: 800; line-height: 1.25; letter-spacing: -0.02em; }}
.resultado .motivo {{ color: var(--texto-suave); font-size: 1.02rem; }}
.etapa {{ display: flex; align-items: center; gap: .7rem; margin: 1.75rem 0 0; }}
.etapa .n {{
  width: 32px; height: 32px; border-radius: 50%; display: grid; place-items: center; flex: none;
  background: var(--azul); color: #fff; font-weight: 700; font-size: .95rem;
}}
.etapa .t {{ font-size: 1.3rem; font-weight: 700; letter-spacing: -0.015em; }}

/* ── Celular e tablet ── */
@media (max-width: 900px) {{
  [data-testid="stMainBlockContainer"] {{ padding: 4.25rem 1rem 3rem; }}
  [data-testid="stHeader"] {{ background: rgba(244,246,250,.94); backdrop-filter: blur(10px);
    -webkit-backdrop-filter: blur(10px); border-bottom: 1px solid var(--borda); }}
  .cabecalho {{ padding: 1.25rem 1.2rem; }}
  .cabecalho .linha {{ flex-wrap: wrap; gap: .75rem; }}
  .cabecalho .selo {{ display: none; }}
  .cabecalho .textos {{ flex: 1 1 100%; }}
  .cabecalho h1 {{ font-size: 1.55rem; }}
  .cabecalho .chips {{ margin-left: 0; justify-content: flex-start; width: 100%; }}
  .secao {{ margin-top: 1.35rem; }}
  .secao .t {{ font-size: 1.2rem; }}
  div[class*="st-key-cartao-"] {{ padding: 1rem 1rem .4rem; }}
  .kpi {{ padding: 1rem 1.05rem; }}
  .kpi .numero {{ font-size: 2rem; }}
  .kpi.status .numero {{ font-size: 2.2rem; }}
  /* Cinco indicadores: duas colunas no celular (o último ocupa a linha inteira). */
  [data-testid="stHorizontalBlock"]:has(.kpi):not(:has(.kpi.status)) {{ flex-wrap: wrap !important; gap: .75rem !important; }}
  [data-testid="stHorizontalBlock"]:has(.kpi):not(:has(.kpi.status)) > [data-testid="stColumn"] {{
    flex: 1 1 calc(50% - .375rem) !important; min-width: calc(50% - .375rem) !important; width: auto !important; }}
  /* Login: marca compacta, formulário logo abaixo. */
  [data-testid="stHorizontalBlock"]:has(.login-hero) {{ gap: 1rem !important; }}
  .login-hero {{ min-height: auto; padding: 1.5rem 1.35rem 1.6rem; }}
  .login-hero::after {{ display: none; }}
  .login-hero .meio {{ padding: 1.1rem 0 0; margin: 0; }}
  .login-hero h1 {{ font-size: 1.65rem; margin: .4rem 0 0; }}
  .login-hero p, .login-hero ul, .login-hero .rodape {{ display: none; }}
  .st-key-cartao-login {{ padding: 1.5rem 1.25rem 1.25rem !important; max-width: none; }}
  .login-cabecalho .ic {{ display: none; }}
  .login-cabecalho h2 {{ font-size: 1.4rem; }}
}}
/* Telas de toque: a barra de ferramentas do gráfico não some sem hover e polui a leitura. */
@media (hover: none) {{
  [data-testid="stPlotlyChart"] .modebar-container {{ display: none !important; }}
}}
</style>
"""


def aplicar():
    """Injeta o CSS global. Chamar uma vez por execução, logo após set_page_config."""
    st.html(CSS)


# ─── Blocos de layout ─────────────────────────────────────────────────────────

def cabecalho(titulo, subtitulo="", icone_nome="monitoring", sobre="CCIH · SENTINELA", chips=()):
    """Faixa de abertura da página. `chips`: pares (ícone, texto)."""
    pilulas = "".join(f"<span class='chip'>{icone(i)}{escape(str(t))}</span>" for i, t in chips)
    st.html(f"""
    <div class="cabecalho"><div class="linha">
      <div class="selo">{icone(icone_nome)}</div>
      <div class="textos"><div class="sobre">{escape(sobre)}</div><h1>{escape(titulo)}</h1>
        {f'<div class="sub">{escape(subtitulo)}</div>' if subtitulo else ''}</div>
      <div class="chips">{pilulas}</div>
    </div></div>""")


def secao(titulo, icone_nome, descricao=""):
    st.html(f"""<div class="secao">{icone(icone_nome)}<div><div class="t">{escape(titulo)}</div>
            {f'<div class="d">{escape(descricao)}</div>' if descricao else ''}</div></div>""")


def rotulo_cartao(texto, icone_nome):
    st.html(f"<div class='rotulo-card'>{icone(icone_nome)}{escape(texto)}</div>")


def etapa(numero, titulo):
    st.html(f"<div class='etapa'><div class='n'>{numero}</div><div class='t'>{escape(titulo)}</div></div>")


def cartao(chave):
    """Container com aparência de cartão; a chave vira a classe CSS st-key-cartao-<chave>."""
    return st.container(border=True, key=f"cartao-{chave}")


def kpi(rotulo, valor, icone_nome, contexto="", ajuda="", cor=None, cor_texto=None, medidor=False):
    """Indicador com o número em destaque e o percentual abaixo.

    `valor` é o texto já calculado pelo painel (ex.: "134 (74.4%)" ou 180); aqui ele só é separado em número e
    percentual para exibição. `cor` liga o modo status (barra lateral, número colorido e medidor opcional).
    """
    texto = str(valor)
    casamento = re.fullmatch(r"\s*(.+?)\s*\((.+)\)\s*", texto)
    numero, pct = (casamento.group(1), casamento.group(2)) if casamento else (texto, "")
    pct = decimal_br(pct)
    largura = ""
    if medidor and casamento:
        try:
            largura = f"{max(0.0, min(100.0, float(casamento.group(2).rstrip('%'))))}%"
        except ValueError:
            largura = ""
    estilo_cor = f" style='--cor:{cor};--cor-texto:{cor_texto or cor};'" if cor else ""
    classe = "kpi status" if cor else "kpi"
    st.html(f"""
    <div class="{classe}"{estilo_cor} data-valor="{escape(texto)}">
      <div class="topo">{icone(icone_nome)}<span>{escape(rotulo)}</span>
        {f'<span class="ic ajuda" title="{escape(ajuda)}">help</span>' if ajuda else ''}</div>
      <div class="numero">{escape(numero)}</div>
      <div class="rodape">{f'<span class="pct">{escape(pct)}</span>' if pct else ''}
        {f'<span>{escape(contexto)}</span>' if contexto else ''}</div>
      {f'<div class="medidor"><span style="width:{largura};background:{cor};"></span></div>' if largura else ''}
    </div>""")


def usuario_lateral(nome):
    inicial = escape((nome or "?")[:1].upper())
    st.sidebar.html(f"""<div class="usuario"><div class="avatar">{inicial}</div>
        <div><div class="nome">{escape(nome or '')}</div><div class="papel">Equipe CCIH</div></div></div>""")


def hero_login():
    st.html(f"""
    <div class="login-hero">
      <div class="marca"><img src="data:image/png;base64,{logo_base64()}" alt="SENTINELA"><span>SENTINELA</span></div>
      <div class="meio">
        <div class="sobre">CCIH · Auditoria</div>
        <h1>Auditoria inteligente de antimicrobianos</h1>
        <p>Prescrições avaliadas por Regras Automatizadas baseadas nas diretrizes da CCIH,
           lado a lado com o parecer do auditor.</p>
        <ul>
          <li>{icone('rule')}Regras Automatizadas por diretriz clínica</li>
          <li>{icone('compare_arrows')}Convergência entre Regras Automatizadas e auditor</li>
          <li>{icone('stethoscope')}Avaliação de prescrições em tempo real</li>
        </ul>
      </div>
      <div class="rodape">Ambiente de demonstração · dados fictícios</div>
    </div>""")


def cabecalho_login():
    st.html(f"""<div class="login-cabecalho">{icone('lock')}
        <h2>Acesse o portal</h2><p>Entre com suas credenciais para continuar.</p></div>""")


def resultado(status, motivo, cor, icone_nome):
    st.html(f"""
    <div class="resultado" style="border-left: 4px solid {cor};">
      <div class="badge" style="background: {cor};">{icone(icone_nome)}</div>
      <div><div class="rotulo">Resultado</div><div class="status" style="color: {cor};">{escape(status)}</div>
        {f'<div class="motivo">{escape(motivo)}</div>' if motivo else ''}</div>
    </div>""")
