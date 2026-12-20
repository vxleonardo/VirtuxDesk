#!/usr/bin/env python3
"""Virtux Desk — persistencia do servidor de encontro (recriacao).

Codigo novo e original, escrito do zero a partir da pendencia
"Persistencia" do README do servidor de encontro e da ESPEC-02:
no desenho estudado, a identidade e o cadastro dos aparelhos vivem
num diretorio de dados que sobrevive a reinicio e a troca do
programa; sem isso, reiniciar o servidor derruba a trava que liga
um ID a sua maquina e a sua chave.

Este modulo guarda SO o vinculo ID -> (uuid da maquina, chave
publica, ultimo endereco observado, quando foi visto). Presenca
continua sendo coisa de memoria: registro carregado com o prazo
vencido volta como vinculo conhecido, mas NAO volta online — o
aparelho precisa bater de novo pra ficar presente. E assim que a
trava uuid/chave sobrevive ao reinicio sem ressuscitar presenca.

Regras:
- arquivo JSON com versao, gravado de forma atomica (temporario no
  mesmo diretorio, fsync, troca) e com permissao restrita (0600);
- teto de aparelhos e de tamanho de arquivo; entrada invalida e
  pulada na carga com aviso contado, nunca derruba as demais;
- arquivo corrompido ou de outra versao: carga devolve vazio com
  aviso e NAO apaga nem sobrescreve o arquivo;
- campo com cara de segredo (senha, chave privada, token) recusa
  a gravacao inteira: este arquivo nunca guarda segredo;
- canal vivo (escritor) nunca e persistido.
"""
import json
import os
import time

VERSAO = 1
MAX_APARELHOS = 10000
MAX_BYTES_ARQUIVO = 10 * 1024 * 1024
_CAMPOS_PROIBIDOS = ("senha", "chave_privada", "chaveprivada", "token",
                     "segredo", "password", "private_key")


def _tem_campo_proibido(obj):
    if isinstance(obj, dict):
        for chave, valor in obj.items():
            if str(chave).strip().lower() in _CAMPOS_PROIBIDOS:
                return True
            if _tem_campo_proibido(valor):
                return True
    elif isinstance(obj, (list, tuple)):
        return any(_tem_campo_proibido(v) for v in obj)
    return False


def _registro_de(origem):
    """Normaliza dict ou objeto Aparelho num registro persistivel."""
    def campo(nome, alt=None):
        if isinstance(origem, dict):
            return origem.get(nome, origem.get(alt) if alt else None)
        return getattr(origem, nome, getattr(origem, alt, None) if alt else None)
    endereco = campo("endereco")
    end_norm = None
    if endereco:
        if isinstance(endereco, dict):
            ip, porta = endereco.get("ip"), endereco.get("porta")
        else:
            ip, porta = endereco[0], endereco[1]
        end_norm = {"ip": str(ip), "porta": int(porta)}
    visto = campo("visto_em")
    if visto is None:
        visto = time.time()
    criado = campo("created_at")
    if criado is None:
        criado = campo("criado_em")
    return {
        "id": str(campo("id") or ""),
        "chave_publica": str(campo("chave_publica") or ""),
        "uuid": str(campo("uuid", "uuid_maquina") or ""),
        "guid": str(campo("guid") or ""),
        "created_at": float(criado) if criado else float(visto),
        "endereco": end_norm,
        "visto_em": float(visto),
    }


def _registro_valido(reg):
    if not (reg["id"].isdigit() and 4 <= len(reg["id"]) <= 12):
        return False
    if not reg["chave_publica"] or len(reg["chave_publica"]) > 512:
        return False
    if not reg["uuid"] or len(reg["uuid"]) > 128:
        return False
    if len(str(reg.get("guid", ""))) > 64:
        return False
    if float(reg.get("created_at", 0) or 0) < 0:
        return False
    if reg["endereco"] is not None:
        if not reg["endereco"]["ip"] or not (0 < reg["endereco"]["porta"] <= 65535):
            return False
    return reg["visto_em"] > 0


class PersistenciaEncontro:
    """Salva e carrega os vinculos do servidor de encontro em disco."""

    def __init__(self, caminho, ttl_presenca=45.0, agora=None):
        self.caminho = str(caminho)
        self.ttl_presenca = float(ttl_presenca)
        self._agora = agora or time.time

    # ---------- gravacao ----------

    def salvar(self, aparelhos):
        for origem in aparelhos:
            bruto = origem if isinstance(origem, dict) else vars(origem)
            if _tem_campo_proibido(bruto):
                raise ValueError("campo de segredo nao entra neste arquivo")
        registros = [_registro_de(a) for a in aparelhos]
        if len(registros) > MAX_APARELHOS:
            raise ValueError("aparelhos demais pra persistir")
        for reg in registros:
            if _tem_campo_proibido(reg):
                raise ValueError("campo de segredo nao entra neste arquivo")
            if not _registro_valido(reg):
                raise ValueError("registro invalido nao e persistido: %s" % reg.get("id", ""))
        dados = {"versao": VERSAO, "salvo_em": self._agora(),
                 "aparelhos": sorted(registros, key=lambda r: r["id"])}
        texto = json.dumps(dados, ensure_ascii=False, sort_keys=True)
        if len(texto.encode("utf-8")) > MAX_BYTES_ARQUIVO:
            raise ValueError("arquivo de persistencia grande demais")
        diretorio = os.path.dirname(os.path.abspath(self.caminho))
        os.makedirs(diretorio, exist_ok=True)
        temporario = self.caminho + ".tmp"
        with open(temporario, "w", encoding="utf-8") as arq:
            arq.write(texto)
            arq.flush()
            os.fsync(arq.fileno())
        os.replace(temporario, self.caminho)
        try:
            os.chmod(self.caminho, 0o600)
        except OSError:
            pass
        return len(registros)

    # ---------- carga ----------

    def carregar(self):
        """Devolve (registros, avisos). Registro traz 'online' calculado:
        vinculo vencido volta conhecido, mas fora de presenca."""
        if not os.path.exists(self.caminho):
            return [], []
        try:
            if os.path.getsize(self.caminho) > MAX_BYTES_ARQUIVO:
                return [], ["arquivo_grande_demais"]
            with open(self.caminho, "r", encoding="utf-8") as arq:
                dados = json.load(arq)
        except (OSError, ValueError):
            return [], ["arquivo_corrompido"]
        if not isinstance(dados, dict) or dados.get("versao") != VERSAO:
            return [], ["versao_desconhecida"]
        brutos = dados.get("aparelhos")
        if not isinstance(brutos, list):
            return [], ["formato_invalido"]
        agora = self._agora()
        registros, avisos, vistos = [], [], set()
        for bruto in brutos[:MAX_APARELHOS]:
            if not isinstance(bruto, dict) or _tem_campo_proibido(bruto):
                avisos.append("entrada_recusada")
                continue
            try:
                reg = _registro_de(bruto)
            except (TypeError, ValueError):
                avisos.append("entrada_recusada")
                continue
            if not _registro_valido(reg) or reg["id"] in vistos:
                avisos.append("entrada_recusada")
                continue
            vistos.add(reg["id"])
            reg["online"] = (agora - reg["visto_em"]) <= self.ttl_presenca
            registros.append(reg)
        return registros, avisos

    def vinculos(self):
        """So os vinculos ID -> uuid/chave, pra reaplicar a trava no
        servidor que acabou de subir (presenca ele reconquista)."""
        registros, _avisos = self.carregar()
        return {r["id"]: {"uuid": r["uuid"], "chave_publica": r["chave_publica"]}
                for r in registros}

    def resumo(self):
        registros, avisos = self.carregar()
        return {
            "total": len(registros),
            "online": sum(1 for r in registros if r["online"]),
            "so_vinculo": sum(1 for r in registros if not r["online"]),
            "avisos": len(avisos),
        }

    def texto(self):
        r = self.resumo()
        return ("Vinculos guardados: %d (%d ainda presentes, %d so com o "
                "vinculo esperando novo batimento). Avisos: %d."
                % (r["total"], r["online"], r["so_vinculo"], r["avisos"]))
