# Virtux Desk - recriacao do assistente: copia de seguranca local (original)
# Os dados que o assistente acumula na maquina do prestador (historico,
# notas, fila, resumos e afins) so existem ali. Este modulo junta esses
# arquivos num pacote unico local, com manifesto e soma de conferencia
# por arquivo, pra o prestador guardar ou levar pra outra maquina e
# restaurar depois. A chave de API nunca entra: arquivo com cara de
# segredo no nome e pulado, e arquivo cujo conteudo tem cara de segredo
# tambem e pulado, com aviso. Restaurar exige confirmacao, confere a
# soma de cada arquivo antes de gravar e nunca toca na configuracao
# comum nem em arquivo de chave. Nada sai da maquina e o modulo nunca
# le a chave.
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

_VERSAO = 1
_PREFIXO = "assistente-"
_PASTA = "assistente-backups"
_EXTENSOES = {".json", ".jsonl", ".txt", ".log"}
_MAX_BACKUPS = 10
_MAX_ARQUIVOS = 200
_MAX_BYTES_ARQUIVO = 5 * 1024 * 1024
_MAX_BYTES_TOTAL = 20 * 1024 * 1024
_PROTEGIDOS_EXATOS = {"assistente-config.json"}
_SEGREDO_NOME_RE = re.compile(r"(chave|segredo|secret|senha|password|credencial)", re.I)
_SEGREDO_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{8,}|api[_ ]?key\s*[:=]|senha\s*[:=]|password\s*[:=]|"
    r"token\s*[:=]\s*\S{8,}|bearer\s+[A-Za-z0-9._-]{8,})",
    re.IGNORECASE,
)
_ROTULO_RE = re.compile(r"^[A-Za-z0-9 _.-]{1,60}$")


def _agora_padrao() -> datetime:
    return datetime.now()


def _nome_seguro(nome) -> bool:
    return (
        isinstance(nome, str)
        and nome.startswith(_PREFIXO)
        and "/" not in nome
        and "\\" not in nome
        and ".." not in nome
        and Path(nome).suffix.lower() in _EXTENSOES
        and not _SEGREDO_NOME_RE.search(nome)
    )


class BackupAssistente:
    """Copia de seguranca local dos dados do assistente, sem a chave."""

    def __init__(self, diretorio_dados, agora=None):
        self._dir = Path(diretorio_dados)
        self._pasta = self._dir / _PASTA
        self._agora = agora or _agora_padrao

    # ---------- coleta ----------
    def _candidatos(self):
        if not self._dir.is_dir():
            return []
        saida = []
        for caminho in sorted(self._dir.iterdir()):
            if not caminho.is_file():
                continue
            if not caminho.name.startswith(_PREFIXO):
                continue
            if caminho.suffix.lower() not in _EXTENSOES:
                continue
            if caminho.name in _PROTEGIDOS_EXATOS:
                continue
            if _SEGREDO_NOME_RE.search(caminho.name):
                continue
            saida.append(caminho)
        return saida

    # ---------- criar ----------
    def criar(self, rotulo=None):
        """Junta os dados num pacote unico. Devolve (ok, resultado)."""
        if rotulo is not None:
            if not isinstance(rotulo, str) or not _ROTULO_RE.match(rotulo.strip()):
                return False, {"motivo": "rotulo invalido (1 a 60 letras, numeros, espaco, ponto ou hifen)"}
            rotulo = rotulo.strip()
        arquivos, pulados, total = [], [], 0
        for caminho in self._candidatos():
            if len(arquivos) >= _MAX_ARQUIVOS:
                pulados.append({"arquivo": caminho.name, "motivo": "teto de arquivos"})
                continue
            try:
                bruto = caminho.read_bytes()
            except OSError:
                pulados.append({"arquivo": caminho.name, "motivo": "nao deu pra ler"})
                continue
            if len(bruto) > _MAX_BYTES_ARQUIVO or total + len(bruto) > _MAX_BYTES_TOTAL:
                pulados.append({"arquivo": caminho.name, "motivo": "arquivo grande demais pro pacote"})
                continue
            try:
                texto = bruto.decode("utf-8")
            except UnicodeDecodeError:
                pulados.append({"arquivo": caminho.name, "motivo": "conteudo nao e texto"})
                continue
            if _SEGREDO_RE.search(texto):
                pulados.append({"arquivo": caminho.name, "motivo": "conteudo com cara de segredo"})
                continue
            arquivos.append({
                "nome": caminho.name,
                "bytes": len(bruto),
                "sha256": hashlib.sha256(bruto).hexdigest(),
                "conteudo": texto,
            })
            total += len(bruto)
        if not arquivos:
            return False, {"motivo": "nenhum dado do assistente pra guardar", "pulados": pulados}
        agora = self._agora()
        nome_pacote = f"assistente-backup-{agora.strftime('%Y%m%d-%H%M%S')}.json"
        pacote = {
            "versao": _VERSAO,
            "criado_em": agora.isoformat(timespec="seconds"),
            "rotulo": rotulo,
            "arquivos": arquivos,
        }
        self._pasta.mkdir(parents=True, exist_ok=True)
        destino = self._pasta / nome_pacote
        destino.write_text(json.dumps(pacote, ensure_ascii=False, indent=1), encoding="utf-8")
        removidos = self._podar()
        return True, {
            "pacote": nome_pacote,
            "arquivos": len(arquivos),
            "bytes": total,
            "pulados": pulados,
            "backups_removidos": removidos,
        }

    def _podar(self):
        pacotes = self.listar()
        removidos = 0
        for item in pacotes[_MAX_BACKUPS:]:
            try:
                (self._pasta / item["pacote"]).unlink()
                removidos += 1
            except OSError:
                pass
        return removidos

    # ---------- listar / ler ----------
    def listar(self):
        """Lista os pacotes, do mais novo pro mais antigo, sem conteudo."""
        if not self._pasta.is_dir():
            return []
        saida = []
        for caminho in sorted(self._pasta.iterdir(), reverse=True):
            if not caminho.is_file() or not caminho.name.startswith("assistente-backup-"):
                continue
            try:
                pacote = json.loads(caminho.read_text(encoding="utf-8"))
                total = len(pacote.get("arquivos", []))
                criado = pacote.get("criado_em")
                rotulo = pacote.get("rotulo")
            except Exception:
                total, criado, rotulo = None, None, None
            saida.append({"pacote": caminho.name, "criado_em": criado,
                          "rotulo": rotulo, "arquivos": total,
                          "bytes": caminho.stat().st_size if caminho.exists() else 0})
        return saida

    def _ler_pacote(self, nome_pacote):
        if not isinstance(nome_pacote, str) or "/" in nome_pacote or "\\" in nome_pacote:
            return None
        caminho = self._pasta / nome_pacote
        try:
            pacote = json.loads(caminho.read_text(encoding="utf-8"))
        except Exception:
            return None
        if not isinstance(pacote, dict) or pacote.get("versao") != _VERSAO:
            return None
        if not isinstance(pacote.get("arquivos"), list):
            return None
        return pacote

    # ---------- restaurar ----------
    def restaurar(self, nome_pacote, confirmar=False):
        """Grava os arquivos do pacote de volta. Exige confirmar=True.

        Confere a soma de cada arquivo antes de gravar; nome inseguro,
        arquivo protegido e soma divergente sao pulados com aviso.
        """
        if confirmar is not True:
            return False, {"motivo": "restaurar pede confirmacao do prestador"}
        pacote = self._ler_pacote(nome_pacote)
        if pacote is None:
            return False, {"motivo": "pacote nao encontrado ou invalido"}
        gravados, pulados = [], []
        for item in pacote["arquivos"]:
            if not isinstance(item, dict):
                continue
            nome = item.get("nome")
            conteudo = item.get("conteudo")
            if not _nome_seguro(nome) or nome in _PROTEGIDOS_EXATOS or not isinstance(conteudo, str):
                pulados.append({"arquivo": str(nome), "motivo": "nome ou conteudo invalido"})
                continue
            bruto = conteudo.encode("utf-8")
            if hashlib.sha256(bruto).hexdigest() != item.get("sha256") or len(bruto) != item.get("bytes"):
                pulados.append({"arquivo": nome, "motivo": "soma de conferencia nao bate"})
                continue
            if _SEGREDO_RE.search(conteudo):
                pulados.append({"arquivo": nome, "motivo": "conteudo com cara de segredo"})
                continue
            self._dir.mkdir(parents=True, exist_ok=True)
            (self._dir / nome).write_bytes(bruto)
            gravados.append(nome)
        return True, {"gravados": gravados, "pulados": pulados}

    # ---------- visoes ----------
    def resumo(self) -> dict:
        pacotes = self.listar()
        return {
            "backups": len(pacotes),
            "mais_novo": pacotes[0]["pacote"] if pacotes else None,
            "arquivos_no_mais_novo": pacotes[0]["arquivos"] if pacotes else 0,
            "dados_guardaveis": len(self._candidatos()),
        }

    def texto_simples(self) -> str:
        r = self.resumo()
        if r["backups"] == 0:
            return (f"Copia de seguranca do assistente: nenhum pacote guardado. "
                    f"Dados que da pra guardar agora: {r['dados_guardaveis']}.")
        return (f"Copia de seguranca do assistente: {r['backups']} pacote(s) guardado(s), "
                f"o mais novo com {r['arquivos_no_mais_novo']} arquivo(s). A chave nunca entra no pacote.")
