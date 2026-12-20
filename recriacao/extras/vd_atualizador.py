"""Atualizador do Virtux Desk recriado (extra: updater).

Modulo original do projeto de recriacao do Virtux Desk. Nos programas
de acesso remoto (TeamViewer, guia de atualizacao oficial), a
verificacao e semanal por padrao, pode ser controlada por politica e
a atualizacao remota mostra a versao atual e a proposta antes de
confirmar, fechando e reconectando depois. Aqui essa logica fica
local, simples e sem executar nada sozinha:

- este modulo SO verifica e decide. Ele nao baixa, nao instala e nao
  executa instalador nenhum: baixar e instalar sao passos separados,
  fora daqui, e dependem de confirmacao de quem usa a maquina;
- a fonte do manifesto e injetavel (nos testes, uma funcao qualquer);
  sem fonte configurada, verificar() volta erro simples, sem rede
  inventada;
- manifesto valido exige versao maior que a atual, endereco https,
  sha256 com 64 caracteres hexadecimais e tamanho positivo. Manifesto
  fora disso e recusado inteiro, nunca aceito pela metade;
- politica local (modo manual, automatico ou nunca; intervalo em
  dias de 1 a 30, padrao 7; canal estavel ou teste) mora no diretorio
  de dados do usuario, fora do repo, em `atualizador-politica.json`;
- adiar guarda o prazo em `atualizador-estado.json`, no mesmo
  diretorio; com sessao ativa, instalar nunca pode comecar, nem
  quando a atualizacao e obrigatoria: ela espera a sessao acabar;
- nenhum segredo passa por aqui: o modulo nao le chave nenhuma.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

_ARQUIVO_POLITICA = "atualizador-politica.json"
_ARQUIVO_ESTADO = "atualizador-estado.json"
_MODOS = ("manual", "automatico", "nunca")
_CANAIS = ("estavel", "teste")
_RE_SHA256 = re.compile(r"^[0-9a-fA-F]{64}$")
_RE_VERSAO = re.compile(r"^\d+(\.\d+){0,3}$")


def analisar_versao(texto) -> tuple:
    """'1.5.5' -> (1, 5, 5). Fora do formato, levanta ValueError."""
    if not isinstance(texto, str) or not _RE_VERSAO.match(texto.strip()):
        raise ValueError("versao fora do formato esperado: %r" % (texto,))
    return tuple(int(p) for p in texto.strip().split("."))


def comparar_versoes(a: str, b: str) -> int:
    """-1 se a < b, 0 se iguais, 1 se a > b. Completa com zeros."""
    ta, tb = analisar_versao(a), analisar_versao(b)
    n = max(len(ta), len(tb))
    ta += (0,) * (n - len(ta))
    tb += (0,) * (n - len(tb))
    return (ta > tb) - (ta < tb)


def _agora_padrao() -> datetime:
    return datetime.now(timezone.utc)


def _validar_politica(bruta: dict) -> dict:
    politica = {"modo": "manual", "intervalo_dias": 7, "canal": "estavel"}
    if "modo" in bruta:
        if bruta["modo"] not in _MODOS:
            raise ValueError("modo fora das opcoes: %r" % (bruta["modo"],))
        politica["modo"] = bruta["modo"]
    if "canal" in bruta:
        if bruta["canal"] not in _CANAIS:
            raise ValueError("canal fora das opcoes: %r" % (bruta["canal"],))
        politica["canal"] = bruta["canal"]
    if "intervalo_dias" in bruta:
        valor = bruta["intervalo_dias"]
        if isinstance(valor, bool) or not isinstance(valor, int):
            raise ValueError("intervalo_dias precisa ser inteiro: %r" % (valor,))
        if valor < 1 or valor > 30:
            raise ValueError("intervalo_dias fora da faixa 1..30: %r" % (valor,))
        politica["intervalo_dias"] = valor
    return politica


def validar_manifesto(bruto) -> dict:
    """Valida o manifesto de uma versao nova. Recusa inteiro se falhar."""
    if not isinstance(bruto, dict):
        raise ValueError("manifesto precisa ser um objeto")
    versao = bruto.get("versao")
    analisar_versao(versao)
    endereco = bruto.get("url")
    if not isinstance(endereco, str) or not endereco.startswith("https://"):
        raise ValueError("manifesto sem endereco https valido")
    sha = bruto.get("sha256")
    if not isinstance(sha, str) or not _RE_SHA256.match(sha.strip()):
        raise ValueError("manifesto sem sha256 valido")
    tamanho = bruto.get("tamanho")
    if isinstance(tamanho, bool) or not isinstance(tamanho, int) or tamanho <= 0:
        raise ValueError("manifesto sem tamanho positivo")
    canal = bruto.get("canal", "estavel")
    if canal not in _CANAIS:
        raise ValueError("manifesto com canal desconhecido: %r" % (canal,))
    return {
        "versao": versao.strip(),
        "url": endereco.strip(),
        "sha256": sha.strip().lower(),
        "tamanho": tamanho,
        "obrigatoria": bool(bruto.get("obrigatoria", False)),
        "notas": str(bruto.get("notas", ""))[:500],
        "canal": canal,
    }


def conferir_sha256(dados: bytes, esperado: str) -> bool:
    """Confere o resumo de um pacote ja baixado por outro passo."""
    if not isinstance(esperado, str) or not _RE_SHA256.match(esperado.strip()):
        return False
    return hashlib.sha256(dados).hexdigest() == esperado.strip().lower()


class Atualizador:
    """Verificacao de atualizacao: verifica, decide e registra. Nao instala."""

    def __init__(self, diretorio, versao_atual: str, fonte=None, relogio=None):
        analisar_versao(versao_atual)
        self._diretorio = Path(diretorio)
        self.versao_atual = versao_atual
        self._fonte = fonte
        self._relogio = relogio or _agora_padrao
        self._politica = self._carregar_politica()
        self._estado = self._carregar_estado()

    # ----- persistencia local (fora do repo) -------------------------

    def _ler_json(self, nome: str) -> dict:
        caminho = self._diretorio / nome
        if not caminho.exists():
            return {}
        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return dados if isinstance(dados, dict) else {}

    def _gravar(self, nome: str, dados: dict) -> None:
        self._diretorio.mkdir(parents=True, exist_ok=True)
        (self._diretorio / nome).write_text(
            json.dumps(dados, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8")

    def _carregar_politica(self) -> dict:
        try:
            return _validar_politica(self._ler_json(_ARQUIVO_POLITICA))
        except ValueError:
            return {"modo": "manual", "intervalo_dias": 7, "canal": "estavel"}

    def _carregar_estado(self) -> dict:
        bruto = self._ler_json(_ARQUIVO_ESTADO)
        return {
            "ultima_verificacao": str(bruto.get("ultima_verificacao", "")),
            "adiado_ate": str(bruto.get("adiado_ate", "")),
            "versao_adiada": str(bruto.get("versao_adiada", "")),
        }

    # ----- politica ---------------------------------------------------

    @property
    def politica(self) -> dict:
        return dict(self._politica)

    def definir_politica(self, **mudancas) -> dict:
        candidata = dict(self._politica)
        candidata.update(mudancas)
        self._politica = _validar_politica(candidata)
        self._gravar(_ARQUIVO_POLITICA, self._politica)
        return dict(self._politica)

    def deve_verificar_agora(self) -> bool:
        if self._politica["modo"] == "nunca":
            return False
        ultima = self._estado["ultima_verificacao"]
        if not ultima:
            return True
        try:
            quando = datetime.fromisoformat(ultima)
        except ValueError:
            return True
        prazo = timedelta(days=self._politica["intervalo_dias"])
        return self._relogio() - quando >= prazo

    # ----- verificacao --------------------------------------------------

    def verificar(self, sessao_ativa: bool = False) -> dict:
        """Consulta a fonte injetada e devolve a decisao em linguagem simples."""
        base = {"versao_atual": self.versao_atual, "manifesto": None}
        if self._politica["modo"] == "nunca":
            return {**base, "estado": "desligado",
                    "motivo": "Verificacao de atualizacao desligada na politica."}
        if self._fonte is None:
            return {**base, "estado": "erro",
                    "motivo": "Nenhuma fonte de atualizacao configurada."}
        try:
            bruto = self._fonte(self._politica["canal"])
            manifesto = validar_manifesto(bruto)
        except Exception as exc:  # fonte ou manifesto ruins: falha fechada
            return {**base, "estado": "erro",
                    "motivo": "Nao deu pra conferir agora: %s" % (exc,)}
        self._estado["ultima_verificacao"] = self._relogio().isoformat()
        self._gravar(_ARQUIVO_ESTADO, self._estado)
        if manifesto["canal"] != self._politica["canal"]:
            return {**base, "estado": "em_dia", "manifesto": manifesto,
                    "motivo": "A versao nova e de outro canal."}
        if comparar_versoes(manifesto["versao"], self.versao_atual) <= 0:
            return {**base, "estado": "em_dia", "manifesto": manifesto,
                    "motivo": "Voce ja esta na versao mais nova."}
        if (self._estado["versao_adiada"] == manifesto["versao"]
                and self._estado["adiado_ate"]
                and not manifesto["obrigatoria"]):
            try:
                ate = datetime.fromisoformat(self._estado["adiado_ate"])
                if self._relogio() < ate:
                    return {**base, "estado": "adiada", "manifesto": manifesto,
                            "motivo": "Atualizacao adiada por voce."}
            except ValueError:
                pass
        if sessao_ativa:
            return {**base, "estado": "esperando_sessao", "manifesto": manifesto,
                    "motivo": "Tem versao nova, mas instalar espera a sessao acabar."}
        estado = "obrigatoria" if manifesto["obrigatoria"] else "disponivel"
        motivo = ("Tem uma atualizacao obrigatoria." if manifesto["obrigatoria"]
                  else "Tem uma versao nova disponivel.")
        return {**base, "estado": estado, "manifesto": manifesto, "motivo": motivo}

    def adiar(self, versao: str, horas: int = 24) -> dict:
        analisar_versao(versao)
        if isinstance(horas, bool) or not isinstance(horas, int) or horas < 1 or horas > 24 * 30:
            raise ValueError("horas fora da faixa 1..720: %r" % (horas,))
        ate = self._relogio() + timedelta(hours=horas)
        self._estado["versao_adiada"] = versao
        self._estado["adiado_ate"] = ate.isoformat()
        self._gravar(_ARQUIVO_ESTADO, self._estado)
        return {"versao": versao, "adiado_ate": ate.isoformat()}

    def pode_instalar_agora(self, sessao_ativa: bool) -> dict:
        if sessao_ativa:
            return {"pode": False,
                    "motivo": "Instalacao nunca comeca com sessao ativa."}
        return {"pode": True, "motivo": "Sem sessao ativa."}

    def plano_de_instalacao(self, manifesto: dict) -> list:
        """Passos que um instalador separado seguiria. Este modulo nao executa."""
        valido = validar_manifesto(manifesto)
        return [
            "Baixar o pacote do endereco oficial indicado no manifesto.",
            "Conferir o sha256 do pacote antes de abrir qualquer coisa.",
            "Fechar o Virtux Desk sem sessao ativa.",
            "Instalar a versao %s por cima da atual %s." % (
                valido["versao"], self.versao_atual),
            "Abrir de novo e conferir a versao na tela Sobre.",
        ]
