#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lançador do assistente de IA do Virtux Desk (companheiro Freefall).

Este script é fino de propósito: ele NÃO contém o agente. Ele só:
  1. lê a configuração freefall-virtux.json (na mesma pasta deste script);
  2. valida os campos e localiza o executável do Freefall;
  3. lê o pedido do prestador em request.txt (gravado pelo painel do app);
  4. roda o Freefall uma vez com esse pedido, espelhando a saída no log;
  5. para junto quando o app pai morre ou quando aparece o arquivo stop.flag.

O Freefall (github.com/walidboulanouar/freefall) é um projeto separado,
licença MIT, e precisa estar instalado ao lado do Virtux Desk.

Códigos de saída:
  0  terminou normalmente
  2  assistente desabilitado na configuração (enabled = false)
  3  modelo não configurado (campo model vazio)
  4  Freefall não encontrado (nem VIRTUX_FREEFALL_CMD, nem `freefall` no PATH)
  5  pedido não encontrado (request.txt vazio ou ausente)
  6  configuração inválida (JSON quebrado, mode ou capture_scope desconhecidos)

Nenhuma chave de API passa por aqui: a chave fica na configuração local do
próprio Freefall, no computador do prestador, nunca neste repositório.
"""

import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

# A pasta do assistente é a pasta onde este script mora. É nela que ficam o
# JSON de configuração, o request.txt, o stop.flag e o log.
ASSISTANT_DIR = Path(__file__).resolve().parent
CONFIG_FILE = ASSISTANT_DIR / "freefall-virtux.json"
REQUEST_FILE = ASSISTANT_DIR / "request.txt"
STOP_FLAG = ASSISTANT_DIR / "stop.flag"

EXIT_OK = 0
EXIT_DISABLED = 2
EXIT_NO_MODEL = 3
EXIT_NO_FREEFALL = 4
EXIT_NO_REQUEST = 5
EXIT_BAD_CONFIG = 6

# Estado simples compartilhado entre a thread que lê a saída do Freefall e o
# laço principal que vigia o stop.flag e o processo pai.
_stop_requested = threading.Event()


def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class Logger:
    """Escreve no log da sessão e também na saída padrão."""

    def __init__(self, log_path):
        self.log_path = log_path

    def write(self, message):
        line = "[%s] %s" % (_now(), message)
        try:
            with open(self.log_path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError:
            pass  # sem log não é motivo pra derrubar o assistente
        print(line, flush=True)


def _fail(log, code, message):
    log.write("ERRO: " + message)
    return code


def _load_config(log):
    """Lê e valida o JSON. Devolve o dict ou None (já logando o motivo)."""
    try:
        raw = CONFIG_FILE.read_text(encoding="utf-8")
        cfg = json.loads(raw)
    except OSError:
        log.write("ERRO: arquivo de configuração não encontrado: %s" % CONFIG_FILE)
        return None
    except json.JSONDecodeError as exc:
        log.write("ERRO: freefall-virtux.json inválido: %s" % exc)
        return None
    if not isinstance(cfg, dict):
        log.write("ERRO: freefall-virtux.json precisa ser um objeto JSON.")
        return None
    return cfg


def _find_freefall():
    """Localiza o comando do Freefall.

    Ordem: variável de ambiente VIRTUX_FREEFALL_CMD (pode trazer o comando
    com argumentos, ex.: "python -m freefall"), senão o executável
    `freefall` no PATH. Devolve a lista de argumentos base ou None.
    """
    cmd_env = os.environ.get("VIRTUX_FREEFALL_CMD", "").strip()
    if cmd_env:
        try:
            parts = shlex.split(cmd_env)
        except ValueError:
            parts = []
        if parts:
            return parts
    exe = shutil.which("freefall")
    if exe:
        return [exe]
    return None


def _parent_alive(parent_pid):
    """True se o processo pai (o Virtux Desk) ainda está vivo."""
    if not parent_pid:
        return True
    try:
        os.kill(parent_pid, 0)
    except OSError:
        return False
    except Exception:
        return True  # na dúvida, não derruba o assistente
    return True


def _pump_output(proc, log):
    """Copia a saída do Freefall pro log, linha a linha."""
    try:
        for line in proc.stdout:
            text = line.rstrip("\n").rstrip("\r")
            if text:
                log.write("freefall: " + text)
    except Exception:
        pass


def main():
    # O log é definido pela configuração, mas precisamos dele antes de ler o
    # JSON; então começamos com o nome padrão e trocamos se o JSON mandar.
    log = Logger(ASSISTANT_DIR / "assistant.log")

    cfg = _load_config(log)
    if cfg is None:
        return EXIT_BAD_CONFIG

    log_name = str(cfg.get("log_file") or "assistant.log").strip() or "assistant.log"
    if Path(log_name).name != log_name:
        # log_file é um nome de arquivo dentro da pasta do assistente,
        # nunca um caminho pra fora dela.
        return _fail(log, EXIT_BAD_CONFIG,
                     "log_file deve ser só um nome de arquivo: %s" % log_name)
    log = Logger(ASSISTANT_DIR / log_name)

    log.write("=== Assistente Virtux Desk: início do lançador ===")

    if cfg.get("enabled") is not True:
        return _fail(log, EXIT_DISABLED,
                     "assistente desabilitado (enabled=false em freefall-virtux.json).")

    model = str(cfg.get("model") or "").strip()
    if not model:
        return _fail(log, EXIT_NO_MODEL,
                     "modelo não configurado (campo model vazio em freefall-virtux.json).")

    mode = str(cfg.get("mode") or "dry-run").strip()
    if mode not in ("dry-run", "drive"):
        return _fail(log, EXIT_BAD_CONFIG,
                     "mode desconhecido: %r (use dry-run ou drive)." % mode)

    scope = str(cfg.get("capture_scope") or "session-window").strip()
    if scope != "session-window":
        return _fail(log, EXIT_BAD_CONFIG,
                     "capture_scope não suportado nesta versão: %r "
                     "(só session-window)." % scope)

    try:
        request = REQUEST_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        request = ""
    if not request:
        return _fail(log, EXIT_NO_REQUEST,
                     "nenhum pedido encontrado em request.txt.")

    base_cmd = _find_freefall()
    if not base_cmd:
        return _fail(log, EXIT_NO_FREEFALL,
                     "Freefall não encontrado. Instale o Freefall ou defina "
                     "VIRTUX_FREEFALL_CMD com o comando dele.")

    # Monta o comando do Freefall. O CLI do Freefall é dry-run por padrão e
    # só age de verdade com --live, o que combina com os nossos modos:
    #   dry-run -> mostra o que faria, não clica
    #   drive   -> --live, executa na sessão
    cmd = base_cmd + ["run", "--provider", model, "--text", request]
    if mode == "drive":
        cmd.append("--live")

    # Um stop.flag esquecido de uma sessão anterior não pode matar esta.
    try:
        STOP_FLAG.unlink()
    except OSError:
        pass

    parent_pid = 0
    raw_pid = os.environ.get("VIRTUX_PARENT_PID", "").strip()
    if raw_pid.isdigit():
        parent_pid = int(raw_pid)

    def _on_signal(signum, frame):
        _stop_requested.set()

    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass  # sem handler neste ambiente; o stop.flag continua valendo

    log.write("Modo: %s | Modelo: %s | Escopo: %s" % (mode, model, scope))
    log.write("Pedido: %s" % request)
    log.write("Comando: %s" % " ".join(cmd))

    try:
        proc = subprocess.Popen(
            cmd,
            cwd=str(ASSISTANT_DIR),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        return _fail(log, EXIT_NO_FREEFALL,
                     "não consegui iniciar o Freefall: %s" % exc)

    reader = threading.Thread(target=_pump_output, args=(proc, log), daemon=True)
    reader.start()

    reason = "fim normal do Freefall"
    while proc.poll() is None:
        if _stop_requested.is_set():
            reason = "parada pedida (sinal do sistema)"
            break
        if STOP_FLAG.exists():
            reason = "parada pedida (stop.flag)"
            break
        if not _parent_alive(parent_pid):
            reason = "o Virtux Desk fechou"
            break
        time.sleep(0.25)

    if proc.poll() is None:
        log.write("Encerrando o Freefall: %s." % reason)
        try:
            proc.terminate()
            proc.wait(timeout=5)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass

    code = proc.wait()
    reader.join(timeout=2)
    log.write("=== Assistente Virtux Desk: fim (código do Freefall: %s; %s) ==="
              % (code, reason))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
