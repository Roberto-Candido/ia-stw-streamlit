"""
Diretrizes avaliadas pelo fluxo comum (src/motor/avaliacao.py).

Cada diretriz é uma pasta em regras/ só com JSON:
    regras/<chave>/diretriz.json   nome, caminhos (árvore, casos, documento .docx da diretriz) e a seção
                                   "dataset" (ver src/motor/adaptador.py)
    regras/<chave>/regras.json     árvore de decisão
    regras/<chave>/casos.json      casos de exemplo: [{"nome", "esperado", "dados"}]

Incluir ou alterar uma diretriz não exige código: basta editar ou criar a pasta.
"""
import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from src.motor.adaptador import Adaptador

RAIZ = Path(__file__).resolve().parents[2]
REGRAS_DIR = RAIZ / "regras"


def _ler_json(caminho):
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


@dataclass(frozen=True)
class Diretriz:
    chave: str
    pasta: Path

    @cached_property
    def config(self):
        return _ler_json(self.pasta / "diretriz.json")

    @property
    def nome(self):
        return self.config["nome"]

    @cached_property
    def regras(self):
        return _ler_json(self.pasta / self.config["regras"])

    @cached_property
    def casos(self):
        return _ler_json(self.pasta / self.config["casos"]) if "casos" in self.config else []

    @property
    def documento(self):
        """Diretriz completa (.docx), usada pelo fallback por LLM; caminho relativo à raiz do projeto."""
        return RAIZ / self.config["documento"] if "documento" in self.config else None

    @property
    def avaliar_posologia(self):
        """Desligado quando o dataset não traz a posologia que a diretriz especifica (ex.: duração)."""
        return self.config.get("avaliar_posologia", True)

    @cached_property
    def adaptador(self):
        """None quando a diretriz só tem casos de exemplo (sem seção "dataset")."""
        return Adaptador(self.config["dataset"]) if "dataset" in self.config else None

    @property
    def campo_resumo(self):
        return self.config.get("dataset", {}).get("resumo")


def carregar_diretrizes(pasta=REGRAS_DIR):
    return [Diretriz(p.name, p) for p in sorted(pasta.iterdir()) if (p / "diretriz.json").exists()]


DIRETRIZES = carregar_diretrizes()
POR_CHAVE = {d.chave: d for d in DIRETRIZES}
