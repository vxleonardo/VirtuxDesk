# Virtux Desk - recriacao do assistente: avisos ao prestador (original)
# No suporte remoto o prestador nem sempre esta olhando o painel:
# TeamViewer e AnyDesk avisam por fora quando a sessao muda de estado
# (confirmacao pedida, fim de sessao, desconexao). Aqui a politica e
# local do prestador: quais eventos do assistente avisam, com som ou
# sem som, e agrupamento de avisos repetidos do mesmo evento numa
# janela curta pra nao virar chuva de aviso. A politica fica no
# diretorio de dados do usuario, fora do repositorio, e o modulo
# nunca le a chave de API nem mostra aviso de verdade: so decide.
from __future__ import annotations

import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-avisos.json"
EVENTOS = (
    "precisa_confirmacao",
    "concluiu_pedido",
    "parou",
    "erro",
    "aviso_de_teto",
    "sessao_encerrada",
)
_PADRAO_EVENTOS = {
    "precisa_confirmacao": True,
    "concluiu_pedido": False,
    "parou": True,
    "erro": True,
    "aviso_de_teto": True,
    "sessao_encerrada": False,
}
_MIN_AGRUPAR = 0
_MAX_AGRUPAR = 300
_PADRAO_AGRUPAR = 30
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})",
    re.IGNORECASE,
)


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


class AvisosAssistente:
    """Politica local de avisos do assistente ao prestador."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._ligado = True
        self._som = False
        self._agrupar_seg = _PADRAO_AGRUPAR
        self._eventos = dict(_PADRAO_EVENTOS)
        self._ultimo = {}
        self._totais = {e: 0 for e in EVENTOS}
        self._carregar()

    def _carregar(self):
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict):
            return
        if any(k in bruto for k in ("api_key", "chave", "senha", "token")):
            return
        if isinstance(bruto.get("ligado"), bool):
            self._ligado = bruto["ligado"]
        if isinstance(bruto.get("som"), bool):
            self._som = bruto["som"]
        ag = bruto.get("agrupar_seg")
        if isinstance(ag, int) and not isinstance(ag, bool) \
                and _MIN_AGRUPAR <= ag <= _MAX_AGRUPAR:
            self._agrupar_seg = ag
        ev = bruto.get("eventos")
        if isinstance(ev, dict):
            for nome in EVENTOS:
                if isinstance(ev.get(nome), bool):
                    self._eventos[nome] = ev[nome]
        tot = bruto.get("totais")
        if isinstance(tot, dict):
            for nome in EVENTOS:
                v = tot.get(nome)
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                    self._totais[nome] = v

    def _salvar(self):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"ligado": self._ligado, "som": self._som,
                 "agrupar_seg": self._agrupar_seg,
                 "eventos": dict(self._eventos),
                 "totais": dict(self._totais)}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._caminho)

    def configurar(self, ligado=None, som=None, agrupar_seg=None,
                   eventos=None):
        if ligado is not None and not isinstance(ligado, bool):
            return {"ok": False, "motivo_recusa": "ligado_invalido"}
        if som is not None and not isinstance(som, bool):
            return {"ok": False, "motivo_recusa": "som_invalido"}
        if agrupar_seg is not None:
            if isinstance(agrupar_seg, bool) \
                    or not isinstance(agrupar_seg, int) \
                    or not (_MIN_AGRUPAR <= agrupar_seg <= _MAX_AGRUPAR):
                return {"ok": False, "motivo_recusa": "agrupar_fora_da_faixa"}
        if eventos is not None:
            if not isinstance(eventos, dict):
                return {"ok": False, "motivo_recusa": "eventos_invalidos"}
            for nome, valor in eventos.items():
                if nome not in EVENTOS:
                    return {"ok": False, "motivo_recusa": "evento_desconhecido"}
                if not isinstance(valor, bool):
                    return {"ok": False, "motivo_recusa": "evento_invalido"}
        if ligado is not None:
            self._ligado = ligado
        if som is not None:
            self._som = som
        if agrupar_seg is not None:
            self._agrupar_seg = agrupar_seg
        if eventos:
            self._eventos.update(eventos)
        self._salvar()
        return {"ok": True}

    def deve_avisar(self, evento):
        if _parece_segredo(evento) or evento not in EVENTOS:
            return {"avisa": False, "motivo": "evento_desconhecido"}
        if not self._ligado:
            return {"avisa": False, "motivo": "avisos_desligados"}
        if not self._eventos[evento]:
            return {"avisa": False, "motivo": "evento_desligado"}
        return {"avisa": True, "motivo": "avisos_ligados", "som": self._som}

    def registrar_aviso(self, evento):
        decisao = self.deve_avisar(evento)
        if not decisao["avisa"]:
            return {"avisou": False, "motivo": decisao["motivo"]}
        agora = float(self._agora())
        ultimo = self._ultimo.get(evento)
        if ultimo is not None and self._agrupar_seg > 0 \
                and agora - ultimo < self._agrupar_seg:
            return {"avisou": False, "motivo": "agrupado"}
        self._ultimo[evento] = agora
        self._totais[evento] += 1
        self._salvar()
        return {"avisou": True, "motivo": "avisou", "som": self._som,
                "total_evento": self._totais[evento]}

    def visao(self):
        return {"ligado": self._ligado, "som": self._som,
                "agrupar_seg": self._agrupar_seg,
                "eventos": dict(self._eventos),
                "totais": dict(self._totais)}

    def texto_simples(self):
        v = self.visao()
        if not v["ligado"]:
            return "Avisos do assistente desligados."
        ligados = [e for e in EVENTOS if v["eventos"][e]]
        return (f"Avisos ligados pra {len(ligados)} de {len(EVENTOS)} "
                f"eventos, som {'ligado' if v['som'] else 'desligado'}.")
