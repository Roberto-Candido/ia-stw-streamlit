"""
Adaptador genérico: converte uma linha do dataset pivotado no paciente de uma diretriz,
seguindo a seção "dataset" do regras/<diretriz>/diretriz.json.

    "dataset": {
      "campos": {"texto": {campo: coluna}, "booleano": {campo: coluna}, "numero": {campo: coluna}},
      "derivados": [derivação, ...],            # avaliadas em ordem; podem usar campos anteriores
      "normalizar_nomes_antibioticos": false,   # "BENZILPENICILIN" → "BENZILPENICILINA"
      "pertence": [condição, ...],              # quais pacientes do dataset a diretriz avalia
      "resumo": campo                           # agrupamento do relatório do dataset
    }

Condição: {"campo": c, "igual": v} | {"campo": c, "em": [v, ...]} | {"campo": c, "preenchido": true}

Derivações (campos que não existem no dataset e são inferidos do texto livre):

- "classificacao": a primeira regra que casar define o valor; nenhuma → "padrao" (None se omitido).
      {"campo", "tipo": "classificacao", "fontes": [coluna ou campo, ...],
       "quando": condição,                    # opcional: fora dela o campo fica None
       "padroes": {"NOME": regex},            # trechos reaproveitados como {{NOME}} nas regras
       "regras": [{"regex": r, "valor": v}, {"igual": texto, "valor": v}, ...],  # "fonte" opcional por regra
       "padrao": v}
  Regex casa com o texto das fontes em maiúsculas, sem acento. "valor": null numa regra
  encerra a classificação sem valor (exclusões).

- "agente_em_cultura": agente e perfil de sensibilidade descritos no texto livre de cultura.
      {"campo", "tipo": "agente_em_cultura", "fontes": [...],
       "familias": {"NOME": {"regex": r, "perfis": [{"regex": r, "valor": v}], "padrao": v}},
       "outros_microrganismos": regex, "separador": regex, "tamanho_max_trecho": n,
       "polimicrobiano": v}
  O perfil de cada família é lido só no trecho que fala dela (até o próximo microrganismo,
  separador ou tamanho máximo). Mais de uma família no texto → valor de "polimicrobiano".
"""
import html
import re
import unicodedata
from functools import cached_property

from src.motor.dataset import extrair_antibioticos, para_bool, para_numero, para_texto, vazio
from src.motor.normalizacao import normalizar_nome_medicamento

CONVERSORES = {"texto": para_texto, "booleano": para_bool, "numero": para_numero}


def normalizar_texto(texto):
    sem_acento = unicodedata.normalize("NFKD", texto.upper())
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", sem_acento).strip()


def atende(condicao, valores):
    """Se o paciente (ou contexto) atende a uma condição do diretriz.json."""
    valor = valores.get(condicao["campo"])
    if "igual" in condicao:
        return valor == condicao["igual"]
    if "em" in condicao:
        return valor in condicao["em"]
    if "preenchido" in condicao:
        return (valor is not None) == condicao["preenchido"]
    raise ValueError(f"Condição sem operador: {condicao}")


class _Contexto(dict):
    """Campos do paciente já montados; o que não for campo cai na coluna da linha do dataset."""

    def __init__(self, paciente, linha):
        super().__init__(paciente)
        self.linha = linha

    def get(self, chave, padrao=None):
        return self[chave] if chave in self else self.linha.get(chave, padrao)


def _texto(contexto, fontes):
    partes = [str(contexto.get(f)) for f in fontes if not vazio(contexto.get(f))]
    # Laudos vêm com entidades HTML ("&GT;8"): o ";" delas cortaria trechos como separador.
    return normalizar_texto(html.unescape(" | ".join(partes)))


class Classificacao:
    def __init__(self, config):
        self.fontes = config.get("fontes", [])
        self.quando = config.get("quando")
        self.padrao = config.get("padrao")
        padroes = config.get("padroes", {})
        self.regras = []
        for regra in config["regras"]:
            regex = regra.get("regex")
            if regex is not None:
                for nome, trecho in padroes.items():
                    regex = regex.replace("{{" + nome + "}}", trecho)
                regex = re.compile(regex)
            self.regras.append((regra.get("fonte"), regex, regra.get("igual"), regra["valor"]))

    def __call__(self, contexto):
        if self.quando and not atende(self.quando, contexto):
            return None
        for fonte, regex, igual, valor in self.regras:
            fontes = [fonte] if fonte else self.fontes
            if regex is not None:
                if regex.search(_texto(contexto, fontes)):
                    return valor
            elif para_texto(contexto.get(fontes[0])) == igual:
                return valor
        return self.padrao


class AgenteEmCultura:
    def __init__(self, config):
        self.fontes = config["fontes"]
        self.polimicrobiano = config["polimicrobiano"]
        self.tamanho_max_trecho = config["tamanho_max_trecho"]
        familias = config["familias"]
        self.familias = {nome: re.compile(f["regex"]) for nome, f in familias.items()}
        self.perfis = {nome: [(re.compile(p["regex"]), p["valor"]) for p in f.get("perfis", [])]
                       for nome, f in familias.items()}
        self.padroes = {nome: f["padrao"] for nome, f in familias.items()}
        # O trecho de uma família termina no próximo microrganismo de OUTRA família.
        self.fim_trecho = {
            nome: re.compile("|".join([config["separador"], config["outros_microrganismos"]]
                                      + [f["regex"] for outra, f in familias.items() if outra != nome]))
            for nome in familias
        }

    def trechos(self, texto, familia):
        """Trechos do texto que descrevem os isolados de uma família de agentes."""
        trechos = []
        for m in self.familias[familia].finditer(texto):
            resto = texto[m.start():m.start() + self.tamanho_max_trecho]
            fim = self.fim_trecho[familia].search(resto, m.end() - m.start())
            trechos.append(resto[:fim.start()] if fim else resto)
        return trechos

    def detectar(self, texto):
        familias = [nome for nome, regex in self.familias.items() if regex.search(texto)]
        if not familias:
            return None
        if len(familias) > 1:
            return self.polimicrobiano
        familia = familias[0]
        trechos = self.trechos(texto, familia)
        for regex, valor in self.perfis[familia]:
            if any(regex.search(t) for t in trechos):
                return valor
        return self.padroes[familia]

    def __call__(self, contexto):
        return self.detectar(_texto(contexto, self.fontes))


DERIVACOES = {"classificacao": Classificacao, "agente_em_cultura": AgenteEmCultura}


class Adaptador:
    def __init__(self, config):
        self.config = config
        self.normalizar_nomes = config.get("normalizar_nomes_antibioticos", False)

    @cached_property
    def derivados(self):
        return {d["campo"]: DERIVACOES[d["tipo"]](d) for d in self.config.get("derivados", [])}

    def __call__(self, linha):
        paciente = {}
        for tipo, campos in self.config.get("campos", {}).items():
            converter = CONVERSORES[tipo]
            for campo, coluna in campos.items():
                paciente[campo] = converter(linha.get(coluna))
        for campo, derivar in self.derivados.items():
            paciente[campo] = derivar(_Contexto(paciente, linha))
        paciente["antibióticos"] = self._antibioticos(linha)
        return paciente

    def _antibioticos(self, linha):
        extraidos = extrair_antibioticos(linha)
        if not self.normalizar_nomes:
            return extraidos
        antibioticos = {}
        for nome, detalhes in extraidos.items():
            nome = normalizar_nome_medicamento(nome) or nome
            if nome not in antibioticos or antibioticos[nome]["dose_em_g"] is None:
                antibioticos[nome] = detalhes
        return antibioticos

    def pertence(self, paciente):
        return all(atende(c, paciente) for c in self.config.get("pertence", []))
