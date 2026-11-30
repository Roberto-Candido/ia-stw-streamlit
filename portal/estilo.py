"""
Identidade visual do portal (só aparência): paleta Clarity, CSS global, template Plotly e blocos de layout
reutilizáveis (cabeçalho, título de seção, cartões e tela de login). Nenhuma regra de negócio aqui.

Paleta alinhada ao Clarity Prevention: azul Clarity #1C55AA, navy #293F91 e teal #7DBDC2.
Sistema: tipografia Inter, raios 8/12/14 px, espaçamentos em múltiplos de 4 px, sombras leves.
"""
import base64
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
AZUL_CLARO = "#4F8EDC"
AZUL_SUAVE = "#EEF3FA"
TEAL = "#7DBDC2"
TEAL_ESCURO = "#2E8C93"
FUNDO = "#F5F7FB"
SUPERFICIE = "#FFFFFF"
BORDA = "#E4E9F1"
TEXTO = "#18223A"
TEXTO_SUAVE = "#5F6B82"
TEXTO_FRACO = "#8A94A8"
DOURADO = "#C9A24A"

VERDE = "#2E9E7A"
AMBAR = "#E0A03A"
VERMELHO = "#D35450"
CINZA = "#B8C2D1"

# Séries sem cor própria (motivos, categorias livres).
SERIES = (AZUL, TEAL, NAVY, AMBAR, "#8E7CC3", AZUL_CLARO, TEAL_ESCURO, CINZA)
FONTE = "Inter, 'Segoe UI', system-ui, -apple-system, sans-serif"
FONTE_TITULO = FONTE

# Alturas padronizadas dos gráficos (cartões lado a lado ficam com a mesma altura).
ALTURA_ROSCA = 360
ALTURA_BARRAS = 360


# ─── Plotly ───────────────────────────────────────────────────────────────────

def _registrar_template_plotly():
    eixo = dict(gridcolor="#EEF1F6", griddash="dot", zerolinecolor=BORDA, linecolor=BORDA, showline=False,
                ticks="", title=dict(font=dict(size=11, color=TEXTO_FRACO), standoff=10),
                tickfont=dict(size=11, color=TEXTO_SUAVE), automargin=True)
    pio.templates["clarity"] = go.layout.Template(layout=dict(
        font=dict(family=FONTE, color=TEXTO, size=12),
        title=dict(font=dict(family=FONTE, size=14, color=TEXTO), x=0, xanchor="left"),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        colorway=list(SERIES), xaxis=dict(eixo, showgrid=False), yaxis=eixo,
        hoverlabel=dict(bgcolor=SUPERFICIE, bordercolor=BORDA, font=dict(family=FONTE, color=TEXTO, size=12)),
        legend=dict(font=dict(size=11, color=TEXTO_SUAVE), bgcolor="rgba(0,0,0,0)", itemsizing="constant",
                    itemwidth=30, tracegroupgap=4),
        barcornerradius=4, bargap=0.4,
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


# ─── CSS global ───────────────────────────────────────────────────────────────

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

:root {{
  --navy: {NAVY}; --navy-profundo: {NAVY_PROFUNDO}; --azul: {AZUL}; --azul-claro: {AZUL_CLARO};
  --azul-suave: {AZUL_SUAVE}; --teal: {TEAL}; --teal-escuro: {TEAL_ESCURO}; --fundo: {FUNDO};
  --superficie: {SUPERFICIE}; --borda: {BORDA}; --texto: {TEXTO}; --texto-suave: {TEXTO_SUAVE};
  --texto-fraco: {TEXTO_FRACO};
  --sombra: 0 1px 2px rgba(16,24,40,.04), 0 1px 3px rgba(16,24,40,.05);
  --sombra-media: 0 2px 4px rgba(16,24,40,.04), 0 8px 24px rgba(27,46,107,.07);
  --raio-sm: 8px; --raio: 12px; --raio-lg: 14px;
}}

html, body, .stApp, .stMarkdown, button, input, textarea, select, [data-testid="stMarkdownContainer"] {{
  font-family: {FONTE};
  -webkit-font-smoothing: antialiased;
}}
h1, h2, h3, h4, h5, h6 {{ font-family: {FONTE} !important; letter-spacing: -0.015em; color: var(--texto); }}

.stApp {{ background: var(--fundo); }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stMainBlockContainer"] {{ padding: 2rem 2.5rem 4rem; max-width: 1360px; }}
#MainMenu, footer, [data-testid="stStatusWidget"] {{ visibility: hidden; }}

.ic {{
  font-family: 'Material Symbols Rounded'; font-weight: normal; font-style: normal; line-height: 1;
  letter-spacing: normal; text-transform: none; display: inline-block; white-space: nowrap;
  -webkit-font-feature-settings: 'liga'; font-feature-settings: 'liga'; -webkit-font-smoothing: antialiased;
  vertical-align: middle;
}}

/* ── Barra lateral ── */
[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, var(--navy-profundo) 0%, #20367A 100%);
  border-right: 1px solid rgba(255,255,255,.06);
}}
[data-testid="stSidebarUserContent"] {{ padding: 0 1.25rem 1.5rem; }}
[data-testid="stSidebarHeader"] {{ padding: 1.4rem 1.25rem .6rem 1.4rem; }}
[data-testid="stSidebarLogo"] {{ height: 2.25rem !important; max-width: none; }}
[data-testid="stSidebarNav"] {{ padding: 0 .75rem; }}
[data-testid="stSidebar"] * {{ color: #E6ECF7; }}
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {{ color: rgba(230,236,247,.55) !important; font-size: .75rem; }}
[data-testid="stSidebar"] hr {{ border-color: rgba(255,255,255,.08); margin: 1rem 0; }}
[data-testid="stSidebarNavLink"] {{
  border-radius: var(--raio-sm); padding: .5rem .75rem; margin: 2px 0; transition: background .15s;
}}
[data-testid="stSidebarNavLink"]:hover {{ background: rgba(255,255,255,.06); }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{
  background: rgba(255,255,255,.10); box-shadow: inset 2px 0 0 var(--teal);
}}
[data-testid="stSidebarNavLink"] p {{ font-size: .875rem; font-weight: 500; color: rgba(242,246,253,.78) !important; }}
[data-testid="stSidebarNavLink"][aria-current="page"] p {{ color: #FFFFFF !important; font-weight: 600; }}
[data-testid="stSidebarNavLink"] [data-testid="stIconMaterial"] {{ color: rgba(242,246,253,.7) !important; }}
[data-testid="stSidebarNavLink"][aria-current="page"] [data-testid="stIconMaterial"] {{ color: var(--teal) !important; }}
[data-testid="stSidebar"] label[data-testid="stWidgetLabel"] p {{ font-size: .7rem !important; font-weight: 600; letter-spacing: .08em;
  text-transform: uppercase; color: rgba(230,236,247,.6) !important; }}
[data-testid="stSidebar"] label[data-testid="stWidgetLabel"] span[role="img"] {{ display: none !important; }}
[data-testid="stSidebar"] [data-baseweb="select"] > div {{
  background: rgba(255,255,255,.06) !important; border: 1px solid rgba(255,255,255,.14) !important; border-radius: var(--raio-sm);
  font-size: .875rem;
}}
[data-testid="stSidebar"] [data-baseweb="select"] > div:hover {{ border-color: rgba(125,189,194,.6) !important; }}
[data-testid="stSidebar"] [data-baseweb="select"] svg {{ fill: rgba(230,236,247,.7); }}
[data-testid="stSidebar"] [data-testid="stSelectbox"] div:has(> input) {{
  background: rgba(255,255,255,.06) !important; border: 1px solid rgba(255,255,255,.14) !important;
  border-radius: var(--raio-sm) !important; font-size: .875rem;
}}
[data-testid="stSidebar"] [data-testid="stSelectbox"] div:has(> input):hover {{ border-color: rgba(125,189,194,.6) !important; }}
[data-testid="stSidebar"] .stButton button {{
  background: transparent; border: 1px solid rgba(255,255,255,.14); border-radius: var(--raio-sm);
  min-height: 38px; font-size: .85rem; font-weight: 500; box-shadow: none;
}}
[data-testid="stSidebar"] .stButton button:hover {{ background: rgba(255,255,255,.06); border-color: rgba(125,189,194,.6); }}

.usuario {{
  display: flex; align-items: center; gap: .75rem; padding: .7rem .75rem; margin: .25rem 0 .25rem;
  border-radius: var(--raio-sm); background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.08);
}}
.usuario .avatar {{
  width: 34px; height: 34px; border-radius: 50%; display: grid; place-items: center; flex: none;
  background: rgba(125,189,194,.22); border: 1px solid rgba(125,189,194,.45); color: #fff !important;
  font-weight: 600; font-size: .85rem;
}}
.usuario .nome {{ font-weight: 600; font-size: .875rem; line-height: 1.2; }}
.usuario .papel {{ font-size: .72rem; color: rgba(230,236,247,.55) !important; }}

/* ── Cabeçalho das páginas ── */
.cabecalho {{
  border-radius: var(--raio-lg); padding: 1.4rem 1.75rem; margin-bottom: .25rem;
  background: linear-gradient(135deg, var(--navy-profundo) 0%, var(--navy) 45%, var(--azul) 100%);
  color: #fff; box-shadow: var(--sombra-media);
}}
.cabecalho .linha {{ display: flex; align-items: center; gap: 1rem; }}
.cabecalho .selo {{
  width: 44px; height: 44px; border-radius: 10px; display: grid; place-items: center; flex: none;
  background: rgba(255,255,255,.10); border: 1px solid rgba(255,255,255,.16);
}}
.cabecalho .selo .ic {{ font-size: 22px; color: #fff; }}
.cabecalho .textos {{ min-width: 0; }}
.cabecalho .sobre {{ font-size: .68rem; letter-spacing: .14em; text-transform: uppercase; color: rgba(255,255,255,.6); font-weight: 600; }}
.cabecalho h1 {{ color: #fff !important; font-size: 1.6rem; font-weight: 700; margin: .2rem 0; padding: 0;
  line-height: 1.2; letter-spacing: -0.02em; }}
.cabecalho .sub {{ color: rgba(255,255,255,.78); font-size: .9rem; font-weight: 400; }}
.cabecalho .chips {{ margin-left: auto; display: flex; gap: .5rem; flex-wrap: wrap; justify-content: flex-end; }}
.chip {{
  display: inline-flex; align-items: center; gap: .4rem; padding: .3rem .7rem; border-radius: 6px;
  font-size: .78rem; font-weight: 500; background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.14);
  color: rgba(255,255,255,.9); white-space: nowrap; font-variant-numeric: tabular-nums;
}}
.chip .ic {{ font-size: 15px; opacity: .8; }}

/* ── Títulos de seção ── */
.secao {{ display: flex; align-items: center; gap: .65rem; margin: 1.5rem 0 0; }}
.secao .ic {{
  font-size: 18px; color: var(--azul); background: var(--azul-suave); width: 30px; height: 30px;
  border-radius: var(--raio-sm); display: grid; place-items: center; flex: none;
}}
.secao .t {{ font-size: 1.05rem; font-weight: 600; color: var(--texto); letter-spacing: -0.01em; line-height: 1.3; }}
.secao .d {{ font-size: .8rem; color: var(--texto-suave); line-height: 1.3; }}

/* ── Cartões ── */
div[class*="st-key-cartao-"] {{
  background: var(--superficie); border: 1px solid var(--borda) !important; border-radius: var(--raio) !important;
  box-shadow: var(--sombra); padding: 1rem 1.25rem .5rem; gap: .25rem !important;
}}
.rotulo-card {{
  display: flex; align-items: center; gap: .5rem; font-weight: 600; font-size: .9rem; color: var(--texto);
  padding-bottom: .75rem; border-bottom: 1px solid #EEF1F6;
}}
.rotulo-card .ic {{ font-size: 18px; color: var(--azul); }}

/* ── Métricas (KPIs) ── */
[data-testid="stMetric"] {{
  background: var(--superficie); border: 1px solid var(--borda); border-radius: var(--raio);
  padding: 1rem 1.15rem 1.05rem; box-shadow: var(--sombra); height: 100%;
  display: flex; flex-direction: column; justify-content: space-between; gap: .5rem;
}}
/* Rótulos com altura fixa de duas linhas: os cinco cards ficam com a mesma altura e os números alinhados. */
[data-testid="stMetricLabel"] {{ min-height: 2.1rem; align-items: flex-start; }}
div[class*="st-key-kpi-"] [data-testid="stMetricLabel"] {{ min-height: 0; }}
[data-testid="stMetricLabel"] * {{ white-space: normal !important; overflow: visible !important; text-overflow: clip !important; }}
[data-testid="stMetricLabel"] p {{
  font-size: .78rem !important; color: var(--texto-suave) !important; font-weight: 500; line-height: 1.3;
}}
[data-testid="stMetricLabel"] span[role="img"] {{ color: var(--azul); font-size: 1rem !important; margin-right: .15rem;
  vertical-align: -3px !important; }}
[data-testid="stMetricValue"] {{ color: var(--texto); }}
[data-testid="stMetricValue"] * {{
  font-size: clamp(1.2rem, 1.5vw, 1.75rem) !important; font-weight: 700; letter-spacing: -0.02em;
  font-variant-numeric: tabular-nums; white-space: nowrap !important; overflow: visible !important;
  text-overflow: clip !important; line-height: 1.15;
}}
/* Cards de classificação: cor semântica numa barra fina e no número. */
div[class*="st-key-kpi-"] [data-testid="stMetric"] {{ padding: 1.15rem 1.35rem 1.2rem 1.5rem; position: relative; overflow: hidden; }}
div[class*="st-key-kpi-"] [data-testid="stMetric"]::before {{
  content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 3px;
}}
div[class*="st-key-kpi-"] [data-testid="stMetricValue"] * {{ font-size: clamp(1.55rem, 2vw, 2.1rem) !important; }}
div[class*="st-key-kpi-"] [data-testid="stMetricLabel"] p {{ font-size: .82rem !important; font-weight: 600; color: var(--texto) !important; }}
.st-key-kpi-conforme [data-testid="stMetric"]::before {{ background: {VERDE}; }}
.st-key-kpi-conforme [data-testid="stMetricValue"], .st-key-kpi-conforme span[role="img"] {{ color: {VERDE} !important; }}
.st-key-kpi-parcial [data-testid="stMetric"]::before {{ background: {AMBAR}; }}
.st-key-kpi-parcial [data-testid="stMetricValue"] {{ color: #B87A14; }}
.st-key-kpi-parcial span[role="img"] {{ color: {AMBAR} !important; }}
.st-key-kpi-nao-conforme [data-testid="stMetric"]::before {{ background: {VERMELHO}; }}
.st-key-kpi-nao-conforme [data-testid="stMetricValue"], .st-key-kpi-nao-conforme span[role="img"] {{ color: {VERMELHO} !important; }}

/* ── Formulários, expansores e botões ── */
[data-testid="stExpander"] details {{
  background: var(--superficie); border: 1px solid var(--borda); border-radius: var(--raio); box-shadow: var(--sombra);
}}
[data-testid="stExpander"] summary {{ font-weight: 600; font-size: .9rem; }}
[data-testid="stExpander"] summary [data-testid="stIconMaterial"] {{ color: var(--azul); }}
[data-testid="stForm"] {{ border: none; padding: 0; }}
[data-testid="stMain"] label[data-testid="stWidgetLabel"] p {{ font-size: .82rem; font-weight: 500; color: var(--texto-suave); }}
[data-testid="stMain"] label[data-testid="stWidgetLabel"] span[role="img"] {{ color: var(--azul); }}
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button {{
  border-radius: var(--raio-sm); font-weight: 500; font-size: .875rem; transition: background .15s, border-color .15s;
}}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"],
[data-testid="stMain"] [data-testid="stBaseButton-secondaryFormSubmit"] {{
  background: var(--superficie); border: 1px solid var(--borda); color: var(--texto); box-shadow: var(--sombra);
}}
[data-testid="stMain"] [data-testid="stBaseButton-secondary"]:hover,
[data-testid="stMain"] [data-testid="stBaseButton-secondaryFormSubmit"]:hover {{
  border-color: var(--azul); color: var(--azul);
}}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{
  background: var(--azul); border: 1px solid var(--azul); box-shadow: 0 1px 2px rgba(28,85,170,.2);
}}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {{
  background: var(--navy); border-color: var(--navy);
}}
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {{ border-radius: var(--raio-sm) !important; }}
[data-testid="stMain"] [data-baseweb="input"], [data-testid="stMain"] [data-baseweb="select"] > div {{
  background: var(--superficie); border-color: var(--borda);
}}
[data-testid="stDataFrame"] {{ border-radius: var(--raio-sm); overflow: hidden; }}
[data-testid="stAlert"] {{ border-radius: var(--raio-sm); }}
[data-testid="stPlotlyChart"] .modebar {{ opacity: 0; transition: opacity .15s; }}
[data-testid="stPlotlyChart"]:hover .modebar {{ opacity: .8; }}
[data-testid="stMain"] hr {{ border-color: var(--borda); }}

/* ── Login ── */
.login-hero {{
  position: relative; overflow: hidden; min-height: 76vh; border-radius: var(--raio-lg); padding: 2.75rem 2.75rem 2.25rem;
  background: linear-gradient(150deg, var(--navy-profundo) 0%, var(--navy) 50%, var(--azul) 100%);
  color: #fff; display: flex; flex-direction: column; box-shadow: var(--sombra-media);
}}
.login-hero::after {{ content: ""; position: absolute; width: 520px; height: 520px; right: -220px; top: -220px; border-radius: 50%;
  border: 1px solid rgba(255,255,255,.07); box-shadow: 0 0 0 80px rgba(255,255,255,.02), 0 0 0 160px rgba(255,255,255,.015); }}
.login-hero > * {{ position: relative; z-index: 1; }}
.login-hero .marca {{ display: flex; align-items: center; gap: .75rem; }}
.login-hero .marca img {{ width: 40px; }}
.login-hero .marca span {{ font-weight: 700; letter-spacing: .24em; font-size: .95rem; }}
.login-hero .meio {{ margin: auto 0; padding: 2rem 0; }}
.login-hero .sobre {{ color: var(--teal); font-weight: 600; letter-spacing: .14em; text-transform: uppercase; font-size: .72rem; }}
.login-hero h1 {{ color: #fff !important; font-size: 2.25rem; font-weight: 700; line-height: 1.15; margin: .6rem 0 .9rem;
  padding: 0; letter-spacing: -0.025em; max-width: 26rem; }}
.login-hero p {{ color: rgba(255,255,255,.75); font-size: 1rem; max-width: 28rem; line-height: 1.6; margin: 0; }}
.login-hero ul {{ list-style: none; padding: 0; margin: 1.75rem 0 0; display: grid; gap: .7rem; }}
.login-hero li {{ display: flex; align-items: center; gap: .7rem; color: rgba(255,255,255,.85); font-size: .92rem; }}
.login-hero li .ic {{
  font-size: 18px; width: 32px; height: 32px; border-radius: var(--raio-sm); display: grid; place-items: center;
  background: rgba(255,255,255,.07); border: 1px solid rgba(255,255,255,.12); color: var(--teal);
}}
.login-hero .rodape {{ font-size: .72rem; color: rgba(255,255,255,.45); letter-spacing: .02em; }}
.login-cabecalho {{ margin-bottom: 1rem; }}
.login-cabecalho .ic {{
  font-size: 22px; color: var(--azul); background: var(--azul-suave); width: 44px; height: 44px; border-radius: 10px;
  display: grid; place-items: center; margin-bottom: 1rem;
}}
.login-cabecalho h2 {{ font-size: 1.5rem; font-weight: 700; margin: 0; padding: 0; letter-spacing: -0.02em; }}
.login-cabecalho p {{ color: var(--texto-suave); margin: .3rem 0 0; font-size: .9rem; }}
.st-key-cartao-login {{ padding: 2rem 2rem 1.5rem !important; max-width: 440px; margin: 0 auto; }}

/* ── Resultado da avaliação ── */
.resultado {{
  display: flex; align-items: center; gap: 1rem; padding: 1rem 1.25rem; border-radius: var(--raio);
  background: var(--superficie); border: 1px solid var(--borda); box-shadow: var(--sombra); margin: .25rem 0 .5rem;
}}
.resultado .badge {{
  width: 44px; height: 44px; border-radius: 10px; display: grid; place-items: center; flex: none; color: #fff;
}}
.resultado .badge .ic {{ font-size: 24px; }}
.resultado .rotulo {{ font-size: .68rem; letter-spacing: .12em; text-transform: uppercase; color: var(--texto-fraco); font-weight: 600; }}
.resultado .status {{ font-size: 1.3rem; font-weight: 700; line-height: 1.25; letter-spacing: -0.015em; }}
.resultado .motivo {{ color: var(--texto-suave); font-size: .9rem; }}

.etapa {{ display: flex; align-items: center; gap: .65rem; margin: 1.5rem 0 0; }}
.etapa .n {{
  width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center; flex: none;
  background: var(--azul); color: #fff; font-weight: 600; font-size: .85rem;
}}
.etapa .t {{ font-size: 1.05rem; font-weight: 600; letter-spacing: -0.01em; }}

@media (max-width: 900px) {{
  [data-testid="stMainBlockContainer"] {{ padding: 1.5rem 1rem 3rem; }}
  .cabecalho .linha {{ flex-wrap: wrap; }}
  .cabecalho .chips {{ margin-left: 0; justify-content: flex-start; }}
  .login-hero {{ min-height: auto; padding: 2rem 1.5rem; }}
  .login-hero h1 {{ font-size: 1.85rem; }}
}}
</style>
"""


def aplicar():
    """Injeta o CSS global. Chamar uma vez por execução, logo após set_page_config."""
    st.html(CSS)


# ─── Blocos de layout ─────────────────────────────────────────────────────────

def cabecalho(titulo, subtitulo="", icone_nome="monitoring", sobre="CCIH · Clarity", chips=()):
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


def usuario_lateral(nome):
    inicial = escape((nome or "?")[:1].upper())
    st.sidebar.html(f"""<div class="usuario"><div class="avatar">{inicial}</div>
        <div><div class="nome">{escape(nome or '')}</div><div class="papel">Equipe CCIH</div></div></div>""")


def hero_login():
    st.html(f"""
    <div class="login-hero">
      <div class="marca"><img src="data:image/png;base64,{logo_base64()}" alt="Clarity"><span>CLARITY</span></div>
      <div class="meio">
        <div class="sobre">CCIH · Auditoria</div>
        <h1>Auditoria inteligente de antimicrobianos</h1>
        <p>Prescrições avaliadas por um motor de regras baseado nas diretrizes da CCIH,
           lado a lado com o parecer do auditor.</p>
        <ul>
          <li>{icone('rule')}Motor de regras por diretriz clínica</li>
          <li>{icone('compare_arrows')}Convergência entre motor e auditor</li>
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
    <div class="resultado" style="border-left: 3px solid {cor};">
      <div class="badge" style="background: {cor};">{icone(icone_nome)}</div>
      <div><div class="rotulo">Resultado</div><div class="status" style="color: {cor};">{escape(status)}</div>
        {f'<div class="motivo">{escape(motivo)}</div>' if motivo else ''}</div>
    </div>""")
