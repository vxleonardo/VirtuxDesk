"""Display virtual do Virtux Desk recriado (extra).

Modulo original do projeto de recriacao. Nos programas de referencia
(RustDesk com driver de exibicao indireto no Windows, AnyDesk e
TeamViewer com tela extra), o display virtual serve pra tres casos:

- aparelho sem monitor fisico (headless): sem uma tela, mesmo virtual,
  a sessao abre numa tela preta; o sistema cria um monitor de
  software, por padrao 1920x1080 a 60 Hz, num indice reservado;
- privacidade: trabalhar numa tela que quem esta na frente do
  aparelho nao ve;
- tela extra: estender a area de trabalho durante a sessao.

O driver de verdade e de sistema (no Windows, um driver de exibicao
indireto que pede administrador pra instalar) e fica fora daqui.
Este modulo guarda so a politica e o ciclo de vida, local e sem rede:

- modos: desligado, quando_precisar (padrao) e sempre; no modo
  quando_precisar, monitor criado pra sessao sai quando ela acaba;
- indice 0 e reservado pro monitor headless e so vale quando nao ha
  monitor fisico; telas extras usam indices a partir de 1;
- modo de tela validado: largura de 640 a 7680, altura de 480 a 4320,
  atualizacao de 24 a 240 Hz; teto de monitores virtuais ao mesmo
  tempo (padrao 2, faixa 1 a 4);
- ciclo fechado: criar so com o driver pronto (backend injetavel),
  trocar o modo so de monitor ligado, desligar um ou todos, e
  encerrar a sessao desliga o que a sessao criou no modo
  quando_precisar;
- o backend padrao nao toca no sistema: so registra o que faria
  (ligar, desligar, trocar modo), pra testar sem driver instalado;
- estado no diretorio de dados do usuario, fora do repo.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

_ARQUIVO = "display-virtual.json"
MODOS = ("desligado", "quando_precisar", "sempre")
MODO_HEADLESS_PADRAO = (1920, 1080, 60)
_TETO_PADRAO = 2


def _agora(agora=None):
    return time.time() if agora is None else float(agora)


def validar_modo_tela(largura, altura, hz):
    try:
        largura, altura, hz = int(largura), int(altura), int(hz)
    except Exception:
        return None, "Resolucao ou atualizacao invalida."
    if not 640 <= largura <= 7680:
        return None, "Largura fora da faixa de 640 a 7680."
    if not 480 <= altura <= 4320:
        return None, "Altura fora da faixa de 480 a 4320."
    if not 24 <= hz <= 240:
        return None, "Atualizacao fora da faixa de 24 a 240 Hz."
    return (largura, altura, hz), ""


class BackendRegistrador:
    """Backend padrao: nao instala driver nem cria tela de verdade."""

    def __init__(self, pronto=True):
        self.pronto = pronto
        self.chamadas = []

    def disponivel(self):
        return bool(self.pronto)

    def ligar(self, indice, modo_tela):
        self.chamadas.append(("ligar", indice, tuple(modo_tela)))
        return {"ok": True}

    def desligar(self, indice):
        self.chamadas.append(("desligar", indice))
        return {"ok": True}

    def trocar_modo(self, indice, modo_tela):
        self.chamadas.append(("trocar_modo", indice, tuple(modo_tela)))
        return {"ok": True}


class DisplayVirtual:
    def __init__(self, diretorio, backend=None):
        self._dir = Path(diretorio)
        self._caminho = self._dir / _ARQUIVO
        self._backend = backend if backend is not None else BackendRegistrador()
        self._dados = self._carregar()

    def _carregar(self):
        try:
            d = json.loads(self._caminho.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("monitores"), list):
                return d
        except Exception:
            pass
        return {"modo": "quando_precisar", "teto": _TETO_PADRAO, "monitores": []}

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        self._caminho.write_text(
            json.dumps(self._dados, ensure_ascii=False, indent=1), encoding="utf-8")

    # -- configuracao -------------------------------------------------
    def configurar(self, modo=None, teto=None):
        if modo is not None:
            if modo not in MODOS:
                return {"ok": False, "motivo": "Modo desconhecido."}
            self._dados["modo"] = modo
        if teto is not None:
            try:
                v = int(teto)
            except Exception:
                return {"ok": False, "motivo": "Teto invalido."}
            if not 1 <= v <= 4:
                return {"ok": False, "motivo": "Teto fora da faixa de 1 a 4."}
            if v < len(self._dados["monitores"]):
                return {"ok": False, "motivo": "Ja ha mais monitores ligados que o teto novo."}
            self._dados["teto"] = v
        self._salvar()
        return {"ok": True, "visao": self.visao()}

    def visao(self):
        return {"modo": self._dados["modo"], "teto": self._dados["teto"],
                "driver_pronto": bool(self._backend.disponivel()),
                "ligados": len(self._dados["monitores"]),
                "monitores": [dict(m) for m in self._dados["monitores"]]}

    # -- ciclo de vida --------------------------------------------------
    def _achar(self, indice):
        for m in self._dados["monitores"]:
            if m["indice"] == indice:
                return m
        return None

    def criar(self, finalidade="extra", largura=None, altura=None, hz=None,
              tem_fisico=True, sessao="", agora=None):
        if self._dados["modo"] == "desligado":
            return {"ok": False, "motivo": "Display virtual desligado nas configuracoes."}
        if finalidade not in ("headless", "extra", "privacidade"):
            return {"ok": False, "motivo": "Finalidade desconhecida."}
        if finalidade == "headless" and tem_fisico:
            return {"ok": False, "motivo": "Monitor headless so vale sem monitor fisico."}
        if not self._backend.disponivel():
            return {"ok": False, "motivo": "Driver do display virtual nao esta pronto."}
        if len(self._dados["monitores"]) >= self._dados["teto"]:
            return {"ok": False, "motivo": "Teto de monitores virtuais atingido."}
        padrao = MODO_HEADLESS_PADRAO if finalidade == "headless" else (1920, 1080, 60)
        modo_tela, erro = validar_modo_tela(
            padrao[0] if largura is None else largura,
            padrao[1] if altura is None else altura,
            padrao[2] if hz is None else hz)
        if modo_tela is None:
            return {"ok": False, "motivo": erro}
        if finalidade == "headless":
            indice = 0
        else:
            usados = {m["indice"] for m in self._dados["monitores"]}
            indice = next(i for i in range(1, self._dados["teto"] + 1) if i not in usados)
        if self._achar(indice) is not None:
            return {"ok": False, "motivo": "Esse monitor virtual ja esta ligado."}
        r = self._backend.ligar(indice, modo_tela)
        if not r.get("ok"):
            return {"ok": False, "motivo": "O driver nao ligou o monitor virtual."}
        mon = {"indice": indice, "finalidade": finalidade,
               "largura": modo_tela[0], "altura": modo_tela[1], "hz": modo_tela[2],
               "sessao": str(sessao or ""), "criado_em": _agora(agora)}
        self._dados["monitores"].append(mon)
        self._dados["monitores"].sort(key=lambda m: m["indice"])
        self._salvar()
        return {"ok": True, "monitor": dict(mon)}

    def trocar_modo(self, indice, largura, altura, hz):
        mon = self._achar(indice)
        if mon is None:
            return {"ok": False, "motivo": "Monitor virtual nao esta ligado."}
        modo_tela, erro = validar_modo_tela(largura, altura, hz)
        if modo_tela is None:
            return {"ok": False, "motivo": erro}
        r = self._backend.trocar_modo(indice, modo_tela)
        if not r.get("ok"):
            return {"ok": False, "motivo": "O driver nao trocou o modo do monitor."}
        mon["largura"], mon["altura"], mon["hz"] = modo_tela
        self._salvar()
        return {"ok": True, "monitor": dict(mon)}

    def desligar(self, indice):
        mon = self._achar(indice)
        if mon is None:
            return {"ok": False, "motivo": "Monitor virtual nao esta ligado."}
        self._backend.desligar(indice)
        self._dados["monitores"] = [m for m in self._dados["monitores"]
                                     if m["indice"] != indice]
        self._salvar()
        return {"ok": True, "desligado": indice}

    def encerrar_sessao(self, sessao):
        """No modo quando_precisar, desliga o que esta sessao criou."""
        if self._dados["modo"] != "quando_precisar":
            return {"ok": True, "desligados": []}
        alvo = [m["indice"] for m in self._dados["monitores"]
                if m["sessao"] == str(sessao or "")]
        for indice in alvo:
            self.desligar(indice)
        return {"ok": True, "desligados": alvo}

    def listar(self):
        return [dict(m) for m in self._dados["monitores"]]

    def resumo(self):
        r = {}
        for m in self._dados["monitores"]:
            r[m["finalidade"]] = r.get(m["finalidade"], 0) + 1
        return r
