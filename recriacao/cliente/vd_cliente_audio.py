"""Audio remoto do cliente de sessao - recriacao original.

A partir de branding/ESPEC-RECRIACAO-03-sessao-midia.md (secoes 3 e 8):
o audio viaja em servico proprio, separado do video, em pacotes curtos
com sequencia propria. Este modulo fica atras da entrega de audio de
vd_cliente_sessao.py: valida o pacote, segura os que chegam fora de
ordem numa fila de jitter, manda pro backend do codec e so entrega
PCM valido pro dispositivo de saida (que e da interface/sistema).

- fila de jitter: pacotes fora de ordem esperam a vez; duplicado ou
  atrasado (sequencia ja tocada) e descartado e contado;
- buraco: quando a fila enche alem da profundidade alvo sem o pacote
  que falta, o buraco e ocultado (backend.ocultar() ou silencio do
  tamanho do quadro) e a sequencia anda - pacote atrasado e perdido;
- codec/formatos: OPUS e o codec comprimido esperado; taxa em
  8000/12000/16000/24000/48000 e 1 ou 2 canais; troca de codec, taxa
  ou canais fecha o backend antigo e cria outro pela fabrica;
- backend injetavel: fabrica(codec) devolve objeto com
  decodificar(dados) -> {"taxa","canais","pcm_hex"} e ocultar()/
  fechar() opcionais. OPUS sem fabrica falha fechado
  (backend_indisponivel) - nenhuma biblioteca e fingida; libopus
  entra atras da fabrica na maquina do prestador;
- backend cru puro CRU pra prova local: cabecalho taxa/canais +
  PCM int16 LE;
- volume 0..100 e mudo: mudo descarta sem decodificar; volume e
  aplicado no PCM int16 entregue (0 = silencio, 100 = intacto);
- desligado descarta e limpa a fila; fechar() apaga o backend;
- campo com cara de segredo em qualquer mensagem recusa o pacote.

Modulo puro, sem rede e sem tocar som: quem toca e o callback.
"""
from __future__ import annotations
import re, struct
__all__ = ["TocadorAudioCliente", "montar_pacote_cru", "CODECS_AUDIO", "TAXAS"]
CODECS_AUDIO = ("OPUS", "CRU")
TAXAS = (8000, 12000, 16000, 24000, 48000)
_TETO_PACOTE = 64 * 1024
_CAMPOS_SEGREDO = ("senha","password","token","segredo","secret","api_key","apikey","chave_api","credencial")
def _segredo(v):
    if isinstance(v, dict):
        return any(any(m in str(k).lower() for m in _CAMPOS_SEGREDO) or _segredo(x) for k,x in v.items())
    if isinstance(v,(list,tuple)):
        return any(_segredo(x) for x in v)
    return False
def _int(v): return isinstance(v,int) and not isinstance(v,bool)
def _backend_cru():
    class _Cru:
        def decodificar(self, dados):
            if len(dados) < 4: raise ValueError("cru curto")
            taxa, canais = struct.unpack(">HBx", dados[:4])
            pcm = dados[4:]
            if taxa not in TAXAS or canais not in (1,2) or len(pcm)%(2*canais): raise ValueError("cru invalido")
            return {"taxa": taxa, "canais": canais, "pcm_hex": pcm.hex()}
        def ocultar(self, taxa, canais, amostras):
            return {"taxa": taxa, "canais": canais, "pcm_hex": (b"\x00\x00"*canais*amostras).hex()}
        def fechar(self): pass
    return _Cru()
def montar_pacote_cru(taxa, canais, pcm: bytes) -> bytes:
    return struct.pack(">HBx", taxa, canais) + pcm
def _aplicar_volume(pcm_hex, volume):
    if volume >= 100: return pcm_hex
    b = bytes.fromhex(pcm_hex)
    out = bytearray()
    for i in range(0, len(b)-1, 2):
        (s,) = struct.unpack_from("<h", b, i)
        out += struct.pack("<h", int(s*volume/100))
    return out.hex()
class TocadorAudioCliente:
    def __init__(self, codec="OPUS", fabrica=None, ao_entregar=None, profundidade=3, volume=100):
        if codec not in CODECS_AUDIO: raise ValueError("codec de audio desconhecido")
        if not _int(profundidade) or not (1 <= profundidade <= 20): raise ValueError("profundidade fora de 1..20")
        if not _int(volume) or not (0 <= volume <= 100): raise ValueError("volume fora de 0..100")
        self._codec = codec; self._fabrica = fabrica; self._ao_entregar = ao_entregar
        self._profundidade = profundidade; self._volume = volume
        self._mudo = False; self._ligado = True
        self._fila = {}; self._proxima = None; self._backend = None; self._formato = None
        self.recebidos=0; self.entregues=0; self.descartados=0; self.ocultados=0; self.trocas_formato=0; self.ultimo_erro=""
    def _obter_backend(self, codec):
        if codec == "CRU": return _backend_cru()
        if self._fabrica is None: return None
        return self._fabrica(codec)
    def definir_volume(self, volume):
        if not _int(volume) or not (0 <= volume <= 100): raise ValueError("volume fora de 0..100")
        self._volume = volume; return self.visao()
    def definir_mudo(self, mudo):
        if not isinstance(mudo, bool): raise ValueError("mudo invalido")
        self._mudo = mudo; return self.visao()
    def definir_ligado(self, ligado):
        if not isinstance(ligado, bool): raise ValueError("ligado invalido")
        self._ligado = ligado
        if not ligado: self._fila.clear()
        return self.visao()
    def _entregar_pcm(self, pcm, seq, ocultado=False):
        pcm2 = dict(pcm); pcm2["pcm_hex"] = _aplicar_volume(str(pcm.get("pcm_hex","")), self._volume)
        pcm2.update({"codec": self._codec, "sequencia": seq, "ocultado": ocultado, "volume": self._volume})
        self.entregues += 1
        if self._ao_entregar: self._ao_entregar(pcm2)
        return pcm2
    def _drenar(self, entregues):
        while self._proxima is not None:
            if self._proxima in self._fila:
                dados, taxa, canais = self._fila.pop(self._proxima)
                try:
                    pcm = self._backend.decodificar(dados)
                except Exception:
                    self.descartados += 1; self.ultimo_erro="backend_falhou"; self._proxima += 1; continue
                if int(pcm.get("taxa", taxa)) != taxa or int(pcm.get("canais", canais)) != canais:
                    self.descartados += 1; self.ultimo_erro="formato_divergente"; self._proxima += 1; continue
                entregues.append(self._entregar_pcm(pcm, self._proxima)); self._proxima += 1; continue
            if len(self._fila) >= self._profundidade:
                # buraco: oculta um quadro do formato atual e anda
                taxa, canais = self._formato[1], self._formato[2]
                amostras = max(1, taxa // 50)  # quadro de 20 ms
                try:
                    pcm = self._backend.ocultar(taxa, canais, amostras) if hasattr(self._backend, "ocultar") else {"taxa": taxa, "canais": canais, "pcm_hex": (b"\x00\x00"*canais*amostras).hex()}
                except Exception:
                    pcm = {"taxa": taxa, "canais": canais, "pcm_hex": (b"\x00\x00"*canais*amostras).hex()}
                self.ocultados += 1; entregues.append(self._entregar_pcm(pcm, self._proxima, ocultado=True)); self._proxima += 1; continue
            break
    def processar(self, msg) -> dict:
        if not isinstance(msg, dict) or _segredo(msg):
            self.descartados += 1; return {"ok": False, "motivo": "mensagem_invalida"}
        if msg.get("tipo") not in (None, "audio"):
            self.descartados += 1; return {"ok": False, "motivo": "tipo_desconhecido"}
        if not self._ligado or self._mudo:
            self.descartados += 1; return {"ok": False, "motivo": "audio_desligado" if not self._ligado else "audio_mudo"}
        codec = msg.get("codec", self._codec)
        taxa, canais, seq = msg.get("taxa"), msg.get("canais"), msg.get("sequencia")
        dados_hex = msg.get("dados_hex", "")
        if codec not in CODECS_AUDIO:
            self.descartados += 1; return {"ok": False, "motivo": "codec_desconhecido"}
        if not _int(taxa) or taxa not in TAXAS or not _int(canais) or canais not in (1,2):
            self.descartados += 1; return {"ok": False, "motivo": "formato_invalido"}
        if not _int(seq) or seq < 0:
            self.descartados += 1; return {"ok": False, "motivo": "sequencia_invalida"}
        if not isinstance(dados_hex, str) or not re.fullmatch(r"([0-9a-fA-F]{2})+", dados_hex or ""):
            self.descartados += 1; return {"ok": False, "motivo": "dados_invalidos"}
        dados = bytes.fromhex(dados_hex)
        if len(dados) > _TETO_PACOTE:
            self.descartados += 1; return {"ok": False, "motivo": "pacote_acima_do_teto"}
        formato = (codec, taxa, canais)
        if formato != self._formato:
            backend = self._obter_backend(codec)
            if backend is None:
                self.descartados += 1; self.ultimo_erro="backend_indisponivel"; return {"ok": False, "motivo": "backend_indisponivel"}
            if self._backend is not None and hasattr(self._backend, "fechar"):
                try: self._backend.fechar()
                except Exception: pass
            if self._formato is not None: self.trocas_formato += 1
            self._backend = backend; self._formato = formato; self._codec = codec
        if self._proxima is None: self._proxima = seq
        if seq < self._proxima or seq in self._fila:
            self.descartados += 1; return {"ok": False, "motivo": "duplicado_ou_atrasado"}
        self._fila[seq] = (dados, taxa, canais); self.recebidos += 1
        entregues = []; self._drenar(entregues)
        return {"ok": True, "entregues": len(entregues), "na_fila": len(self._fila), **self.visao()}
    def drenar_fim(self) -> dict:
        """Esvazia a fila no fim: buracos restantes viram ocultacao."""
        entregues = []
        if self._backend is not None and self._proxima is not None:
            while self._fila:
                alvo = min(self._fila)
                while self._proxima < alvo:
                    taxa, canais = self._formato[1], self._formato[2]
                    amostras = max(1, taxa//50)
                    pcm = {"taxa": taxa, "canais": canais, "pcm_hex": (b"\x00\x00"*canais*amostras).hex()}
                    self.ocultados += 1; entregues.append(self._entregar_pcm(pcm, self._proxima, ocultado=True)); self._proxima += 1
                self._drenar(entregues)
                if self._proxima is not None and self._proxima not in self._fila and self._fila:
                    # _drenar parou por profundidade; forca avanco ja tratado acima
                    if min(self._fila) == self._proxima: continue
                    break
        return {"ok": True, "entregues": len(entregues), **self.visao()}
    def visao(self) -> dict:
        return {"codec": self._codec, "formato": self._formato, "ligado": self._ligado, "mudo": self._mudo, "volume": self._volume, "proxima_sequencia": self._proxima, "na_fila": len(self._fila)}
    def resumo(self) -> dict:
        return {**self.visao(), "recebidos": self.recebidos, "entregues": self.entregues, "descartados": self.descartados, "ocultados": self.ocultados, "trocas_formato": self.trocas_formato, "ultimo_erro": self.ultimo_erro}
    def como_callback(self):
        return lambda msg: self.processar(msg)
    def fechar(self):
        if self._backend is not None and hasattr(self._backend, "fechar"):
            try: self._backend.fechar()
            except Exception: pass
        self._backend = None; self._fila.clear()
