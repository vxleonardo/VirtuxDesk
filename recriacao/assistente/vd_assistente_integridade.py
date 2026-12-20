# Virtux Desk - recriacao do assistente: integridade dos arquivos (original)
# Ferramentas de suporte guardam estado local que decide acesso e
# comportamento (TeamViewer protege mudancas de configuracao exigindo
# direitos de administrador, teamviewer.com, politicas de seguranca).
# Pro assistente do prestador a mesma preocupacao vira conferencia
# local: um manifesto com o resumo (sha256) de cada arquivo de estado
# do assistente, gravado no diretorio de dados do usuario, fora do
# repo. conferir() compara o disco com o manifesto e aponta o que
# mudou, sumiu ou apareceu, sem corrigir nada sozinho: quem decide o
# que fazer e o prestador. Nome com cara de segredo nunca entra no
# manifesto, e o modulo nunca le a chave de API nem chama o provedor.
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

_ARQUIVO = "assistente-integridade.json"
_PREFIXO = "assistente-"
_SUFIXOS = (".json", ".txt", ".log")
_MAX_ARQUIVOS = 200
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|api[_ ]?key|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]|bearer\s+[A-Za-z0-9._\-]{8,})",
    re.IGNORECASE,
)


def _parece_segredo(texto) -> bool:
    return isinstance(texto, str) and bool(_SEGREDO_RE.search(texto))


def _nome_valido(nome) -> bool:
    if not isinstance(nome, str) or _parece_segredo(nome):
        return False
    n = nome.strip()
    return (n.startswith(_PREFIXO) and n.endswith(_SUFIXOS)
            and n != _ARQUIVO and "/" not in n and "\\" not in n
            and ".." not in n)


def _resumo(dados: bytes) -> str:
    return hashlib.sha256(dados).hexdigest()


class IntegridadeAssistente:
    """Manifesto local de resumos: conferir so aponta, nao corrige."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._caminho = self._dir / _ARQUIVO
        self._agora = agora or time.time
        self._totais = {"manifestos": 0, "conferencias": 0,
                        "divergencias": 0}
        self._carregar_totais()

    def _carregar_totais(self):
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return
        if not isinstance(bruto, dict):
            return
        tot = bruto.get("totais")
        if isinstance(tot, dict):
            for nome in self._totais:
                v = tot.get(nome)
                if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                    self._totais[nome] = v

    def _ler_manifesto(self):
        try:
            bruto = json.loads(self._caminho.read_text(encoding="utf-8"))
        except Exception:
            return None
        if not isinstance(bruto, dict):
            return None
        if any(k in bruto for k in ("api_key", "chave", "senha", "token")):
            return None
        itens = bruto.get("arquivos")
        if not isinstance(itens, dict):
            return None
        limpo = {}
        for nome, resumo in itens.items():
            if _nome_valido(nome) and isinstance(resumo, str) \
                    and re.fullmatch(r"[0-9a-f]{64}", resumo):
                limpo[nome.strip()] = resumo
        return limpo

    def _salvar(self, arquivos):
        self._dir.mkdir(parents=True, exist_ok=True)
        dados = {"arquivos": arquivos, "gerado_em": float(self._agora()),
                 "totais": dict(self._totais)}
        tmp = self._caminho.with_suffix(".tmp")
        tmp.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        try:
            tmp.chmod(0o600)
        except Exception:
            pass
        tmp.replace(self._caminho)

    def _varrer(self):
        """Le o diretorio e devolve {nome: (resumo, tamanho)} validos."""
        achados = {}
        try:
            entradas = sorted(self._dir.iterdir())
        except Exception:
            return achados
        for entrada in entradas:
            if len(achados) >= _MAX_ARQUIVOS:
                break
            try:
                if not entrada.is_file():
                    continue
            except Exception:
                continue
            if not _nome_valido(entrada.name):
                continue
            try:
                dados = entrada.read_bytes()
            except Exception:
                continue
            achados[entrada.name] = (_resumo(dados), len(dados))
        return achados

    def gerar_manifesto(self):
        achados = self._varrer()
        arquivos = {nome: v[0] for nome, v in achados.items()}
        self._totais["manifestos"] += 1
        self._salvar(arquivos)
        return {"ok": True, "arquivos": len(arquivos),
                "nomes": sorted(arquivos)}

    def conferir(self):
        """So consulta: compara o disco com o manifesto gravado."""
        manifesto = self._ler_manifesto()
        if manifesto is None:
            return {"ok": False, "motivo_recusa": "sem_manifesto"}
        achados = self._varrer()
        iguais, mudados, sumidos, novos = [], [], [], []
        for nome, resumo in manifesto.items():
            if nome not in achados:
                sumidos.append(nome)
            elif achados[nome][0] != resumo:
                mudados.append(nome)
            else:
                iguais.append(nome)
        for nome in achados:
            if nome not in manifesto:
                novos.append(nome)
        divergencias = len(mudados) + len(sumidos) + len(novos)
        self._totais["conferencias"] += 1
        self._totais["divergencias"] += divergencias
        self._salvar(manifesto)
        return {"ok": True, "integro": divergencias == 0,
                "iguais": sorted(iguais), "mudados": sorted(mudados),
                "sumidos": sorted(sumidos), "novos": sorted(novos)}

    def estado(self):
        manifesto = self._ler_manifesto()
        return {"tem_manifesto": manifesto is not None,
                "arquivos_no_manifesto": len(manifesto or {}),
                "totais": dict(self._totais)}

    def visao(self):
        e = self.estado()
        if not e["tem_manifesto"]:
            situacao = "Sem manifesto: gere um pra conferir os arquivos depois."
        else:
            situacao = (f"Manifesto com {e['arquivos_no_manifesto']} arquivo(s) "
                        f"do assistente sob conferencia.")
        return {"tem_manifesto": e["tem_manifesto"], "situacao": situacao,
                "totais": e["totais"]}
