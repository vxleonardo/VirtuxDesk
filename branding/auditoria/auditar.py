#!/usr/bin/env python3
"""Auditoria de zero perdas do Virtux Desk (fork vxleonardo/rustdesk).

Conta, numa ref qualquer (branch, tag ou commit) lida pela API do GitHub:
  (a) chaves de opção: valores de `keys::OPTION_*` em
      libs/hbb_common/src/config.rs (submódulo), definições
      kOption*/kKey*/kCommConfKey* em flutter/lib/consts.dart e as
      referências a essas constantes nos 7 arquivos de superfície
      auditados na Etapa 20 do redesign;
  (b) chamadas FFI: nomes distintos de `bind.*` em todo o flutter/lib e
      nos 7 arquivos de superfície, e as funções `pub fn` de
      src/flutter_ffi.rs agrupadas por prefixo;
  (c) arquivos de páginas em flutter/lib/desktop/pages e
      flutter/lib/mobile/pages, e as classes das abas de configurações
      em desktop_setting_page.dart;
  (d) chaves de idioma em src/lang/en.rs e src/lang/pt_BR.rs.

Uso:
  python3 auditar.py [ref] [--repo dono/nome] [--saida-json caminho]
                     [--helper caminho] [--cache pasta]

A API é acessada SOMENTE pelo helper do conector custom.github-pat
(subprocesso), que injeta a credencial. Nenhum token passa por este
script. Sem o helper, defina VD_GH_HELPER com o caminho dele.

Saída: um resumo legível no stdout e, com --saida-json, o JSON completo
com todos os conjuntos (pra diff entre refs).
"""
import argparse
import base64
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

HELPER_PADRAO = os.path.expanduser(
    "~/workspace/custom-connectors/custom.github-pat/bin/gh_api.py")

ARQUIVOS_SUPERFICIE = [
    "flutter/lib/desktop/pages/desktop_setting_page.dart",
    "flutter/lib/common/widgets/setting_widgets.dart",
    "flutter/lib/common/widgets/peer_card.dart",
    "flutter/lib/common/widgets/toolbar.dart",
    "flutter/lib/desktop/widgets/remote_toolbar.dart",
    "flutter/lib/desktop/pages/server_page.dart",
    "flutter/lib/desktop/pages/desktop_home_page.dart",
]

ABAS_ESPERADAS = ["_General", "_Safety", "_Network", "_Display",
                  "_Account", "_Printer", "_About"]

RE_OPCAO_REF = re.compile(r"\b(kOption\w+|kCommConfKey\w+|kKey\w+)\b")
RE_OPCAO_DEF = re.compile(
    r"const\s+(?:String\s+)?(kOption\w+|kCommConfKey\w+|kKey\w+)\s*=\s*['\"]([^'\"]+)['\"]")
RE_HBB_KEY = re.compile(r"pub\s+const\s+(OPTION_\w+)\s*:\s*&str\s*=\s*\"([^\"]+)\"")
RE_BIND = re.compile(r"\bbind\.(\w+)")
RE_FFI_FN = re.compile(r"^\s*pub\s+(?:unsafe\s+)?fn\s+(\w+)", re.M)
RE_CLASSE = re.compile(r"^\s*class\s+(_\w+)\b", re.M)
RE_LANG = re.compile(r"\(\s*\"((?:[^\"\\]|\\.)*)\"\s*,")


class Api:
    def __init__(self, helper, cache_dir):
        self.helper = helper
        self.cache_dir = cache_dir
        os.makedirs(cache_dir, exist_ok=True)

    def get(self, path):
        proc = subprocess.run(
            [sys.executable, self.helper, "GET", path],
            capture_output=True, text=True, timeout=180)
        if proc.returncode != 0:
            raise RuntimeError(f"GET {path} falhou: {proc.stdout[:300]}")
        return json.loads(proc.stdout)

    def blob_texto(self, repo, blob_sha):
        cache = os.path.join(self.cache_dir, blob_sha)
        if os.path.exists(cache):
            with open(cache, encoding="utf-8", errors="replace") as fh:
                return fh.read()
        data = self.get(f"/repos/{repo}/git/blobs/{blob_sha}")
        texto = base64.b64decode(data["content"]).decode("utf-8", "replace")
        with open(cache, "w", encoding="utf-8") as fh:
            fh.write(texto)
        return texto


def auditar(api, repo, ref):
    commit = api.get(f"/repos/{repo}/commits/{ref}")["sha"]
    arvore = api.get(f"/repos/{repo}/git/trees/{commit}?recursive=1")
    if arvore.get("truncated"):
        raise RuntimeError("árvore truncada pela API; auditoria incompleta")
    blobs = {t["path"]: t["sha"] for t in arvore["tree"] if t["type"] == "blob"}
    submodulos = {t["path"]: t["sha"] for t in arvore["tree"] if t["type"] == "commit"}

    def texto(path, repo_alvo=None):
        return api.blob_texto(repo_alvo or repo, blobs[path])

    # ---- (a) chaves de opção -------------------------------------------
    # submódulo libs/hbb_common: repo e pino vêm da própria ref
    hbb = {"repo": None, "pino": None, "nomes": [], "valores": []}
    if "libs/hbb_common" in submodulos:
        entrada = api.get(
            f"/repos/{repo}/contents/libs/hbb_common?ref={commit}")
        url = entrada.get("submodule_git_url", "")
        hbb_repo = url.replace("https://github.com/", "").removesuffix(".git")
        hbb_pino = submodulos["libs/hbb_common"]
        arvore_hbb = api.get(f"/repos/{hbb_repo}/git/trees/{hbb_pino}?recursive=1")
        blobs_hbb = {t["path"]: t["sha"] for t in arvore_hbb["tree"]
                     if t["type"] == "blob"}
        config_rs = api.blob_texto(hbb_repo, blobs_hbb["src/config.rs"])
        pares = RE_HBB_KEY.findall(config_rs)
        hbb = {"repo": hbb_repo, "pino": hbb_pino,
               "nomes": sorted({n for n, _ in pares}),
               "valores": sorted({v for _, v in pares})}

    consts = texto("flutter/lib/consts.dart")
    defs = RE_OPCAO_DEF.findall(consts)

    dart_paths = sorted(p for p in blobs
                        if p.startswith("flutter/lib/") and p.endswith(".dart"))
    with ThreadPoolExecutor(max_workers=8) as pool:
        textos_dart = dict(zip(dart_paths, pool.map(
            lambda p: api.blob_texto(repo, blobs[p]), dart_paths)))

    sup_refs, sup_bind = {}, {}
    for path in ARQUIVOS_SUPERFICIE:
        conteudo = textos_dart.get(path, "")
        sup_refs[path] = sorted(set(RE_OPCAO_REF.findall(conteudo)))
        sup_bind[path] = sorted(set(RE_BIND.findall(conteudo)))

    # ---- (b) FFI ---------------------------------------------------------
    bind_total = set()
    for conteudo in textos_dart.values():
        bind_total.update(RE_BIND.findall(conteudo))
    ffi_nomes = RE_FFI_FN.findall(texto("src/flutter_ffi.rs"))
    prefixos = {"main_": 0, "session_": 0, "cm_": 0, "outros": 0}
    for nome in ffi_nomes:
        chave = next((p for p in ("main_", "session_", "cm_")
                      if nome.startswith(p)), "outros")
        prefixos[chave] += 1

    # ---- (c) páginas e abas ----------------------------------------------
    paginas = sorted(p for p in dart_paths if "/pages/" in p)
    setting = textos_dart.get(
        "flutter/lib/desktop/pages/desktop_setting_page.dart", "")
    classes = sorted(set(RE_CLASSE.findall(setting)))

    # ---- (d) idiomas -------------------------------------------------------
    def chaves_idioma(path):
        return sorted(set(RE_LANG.findall(texto(path))))

    en_chaves = chaves_idioma("src/lang/en.rs")
    pt_chaves = chaves_idioma("src/lang/pt_BR.rs")

    return {
        "repo": repo, "ref": ref, "commit": commit,
        "opcoes": {
            "hbb_config_keys": {"repo": hbb["repo"], "pino": hbb["pino"],
                                "total_nomes": len(hbb["nomes"]),
                                "total_valores": len(hbb["valores"]),
                                "nomes": hbb["nomes"], "valores": hbb["valores"]},
            "consts_dart": {"total_nomes": len({n for n, _ in defs}),
                            "total_valores": len({v for _, v in defs}),
                            "nomes": sorted({n for n, _ in defs}),
                            "valores": sorted({v for _, v in defs})},
            "superficies_referencias": {
                "total": len(set().union(*[set(v) for v in sup_refs.values()])),
                "uniao": sorted(set().union(*[set(v) for v in sup_refs.values()])),
                "por_arquivo": sup_refs},
        },
        "ffi": {
            "bind_total_flutter": {"total": len(bind_total),
                                   "nomes": sorted(bind_total)},
            "bind_superficies": {
                "total": len(set().union(*[set(v) for v in sup_bind.values()])),
                "uniao": sorted(set().union(*[set(v) for v in sup_bind.values()])),
                "por_arquivo": sup_bind},
            "flutter_ffi_rs": {"total": len(ffi_nomes),
                               "por_prefixo": prefixos,
                               "nomes": sorted(ffi_nomes)},
        },
        "paginas": {"total": len(paginas),
                    "desktop": [p for p in paginas if "/desktop/" in p],
                    "mobile": [p for p in paginas if "/mobile/" in p]},
        "abas_config": {
            "presentes": [a for a in ABAS_ESPERADAS if a in classes],
            "faltando": [a for a in ABAS_ESPERADAS if a not in classes],
            "classes_privadas_no_arquivo": classes},
        "idiomas": {
            "en": {"total": len(en_chaves), "chaves": en_chaves},
            "pt_BR": {"total": len(pt_chaves), "chaves": pt_chaves}},
    }


def resumo(r):
    o, f = r["opcoes"], r["ffi"]
    linhas = [
        f"Ref {r['ref']} @ {r['commit'][:7]} ({r['repo']})",
        f"  Opções  hbb keys::OPTION_* : {o['hbb_config_keys']['total_valores']} valores",
        f"  Opções  consts.dart        : {o['consts_dart']['total_nomes']} constantes definidas",
        f"  Opções  refs. superfícies  : {o['superficies_referencias']['total']} distintas nos 7 arquivos",
        f"  FFI     bind.* flutter todo: {f['bind_total_flutter']['total']} nomes distintos",
        f"  FFI     bind.* superfícies : {f['bind_superficies']['total']} nomes distintos nos 7 arquivos",
        f"  FFI     flutter_ffi.rs     : {f['flutter_ffi_rs']['total']} pub fn "
        f"({f['flutter_ffi_rs']['por_prefixo']})",
        f"  Páginas flutter            : {r['paginas']['total']} arquivos",
        f"  Abas de configurações      : {len(r['abas_config']['presentes'])}/7 "
        f"(faltando: {r['abas_config']['faltando'] or 'nenhuma'})",
        f"  Idiomas en / pt_BR         : {r['idiomas']['en']['total']} / {r['idiomas']['pt_BR']['total']} chaves",
    ]
    return "\n".join(linhas)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ref", nargs="?", default="master")
    ap.add_argument("--repo", default="vxleonardo/rustdesk")
    ap.add_argument("--saida-json")
    ap.add_argument("--helper", default=os.environ.get("VD_GH_HELPER", HELPER_PADRAO))
    ap.add_argument("--cache", default=os.path.join(
        tempfile.gettempdir(), "vd-auditoria-cache"))
    args = ap.parse_args()
    resultado = auditar(Api(args.helper, args.cache), args.repo, args.ref)
    print(resumo(resultado))
    if args.saida_json:
        with open(args.saida_json, "w", encoding="utf-8") as fh:
            json.dump(resultado, fh, ensure_ascii=False, indent=1, sort_keys=True)
        print(f"JSON completo em {args.saida_json}")


if __name__ == "__main__":
    main()
