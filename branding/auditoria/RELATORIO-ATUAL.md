# Auditoria de zero perdas — relatório atual (19/12/2026)

Ferramenta: `branding/auditoria/auditar.py` (Python stdlib, lê o repo pela API do GitHub via helper do conector custom.github-pat; nenhum token dentro do script). Ref auditada: **master @ `ff8dd626c0e66e73c86ed39ad4037cabba4ac18b`**. A master anda a cada rodada do ciclo de evolução; este relatório é a foto deste commit. Pra repetir: `python3 branding/auditoria/auditar.py <ref> --saida-json saida.json` e comparar os conjuntos de dois JSONs.

## Números de hoje (master @ ff8dd62)

| Medida | Hoje |
|---|---|
| Chaves `keys::OPTION_*` em `libs/hbb_common/src/config.rs` (submódulo `rustdesk/hbb_common` @ `4aa4ed2`) | 34 valores |
| Constantes `kOption*`/`kKey*`/`kCommConfKey*` definidas em `flutter/lib/consts.dart` | 160 nomes / 160 valores |
| Opções referenciadas nos 7 arquivos de superfície da Etapa 20 | 127 distintas |
| `bind.*` distintos nos 7 arquivos de superfície | 127 na união (47 setting, 33 toolbar, 29 home, 28 remote_toolbar, 16 peer_card, 14 server_page, 5 setting_widgets) |
| `bind.*` distintos em todo o `flutter/lib` | 292 |
| Funções `pub fn` em `src/flutter_ffi.rs` | 317 (152 `main_`, 112 `session_`, 18 `cm_`, 35 outras) |
| Arquivos de páginas | 29 (19 desktop, 10 mobile) |
| Classes das abas de configurações | 7 de 7 (`_General`, `_Safety`, `_Network`, `_Display`, `_Account`, `_Printer`, `_About`) |
| Chaves de idioma | en 336, pt_BR 873 |

## Comparação com a Etapa 20

O script reproduziu os números históricos registrados no `branding/BRANDING.md` (base `dff642d` × head `eeb0058`): opções nas superfícies 126 → 127, en 295 → 336, pt_BR 833 → 873. Método calibrado.

Contra o head da Etapa 20 (`eeb0058`), a master atual tem **conjuntos idênticos** em: opções referenciadas nas superfícies (127), `bind.*` em todo o `flutter/lib` (292), funções de `flutter_ffi.rs` (317), constantes do `consts.dart` (nomes e valores), chaves `OPTION_*` do hbb_common (34), lista de páginas (29) e chaves de idioma (en e pt_BR). **Zero perdas confirmadas.**

## A única diferença, explicada

- **`bind.*` nas superfícies: 128 (eeb0058) → 127 (hoje).** O nome que saiu é `mainGetAppNameSync`, e saiu de um arquivo só: `flutter/lib/desktop/pages/desktop_home_page.dart` (30 → 29 nomes `bind.*`).
- **Não é perda.** No head da Etapa 20, a home chamava `bind.mainGetAppNameSync()` direto na linha 489, na mensagem de nova versão. Hoje a mesma linha 489 usa a constante `$kAppDisplayName` (nome de exibição definido na rodada de correção do nome interno, Ponto 1 de 18/12/2026), e a chamada FFI continua viva em `flutter/lib/common.dart`, linha 4357, dentro do getter `appName`. O conjunto total de `bind.*` do app não mudou (292 × 292) e a função segue existindo em `flutter_ffi.rs`.

## O que esta auditoria não cobre

- Comportamento em tela: ela prova presença de opções, chamadas e classes no código, não que cada fluxo funciona no app rodando (isso é o `branding/ROTEIRO-DIA-DO-BUILD.md`).
- Os mapas `DEFAULT_SETTINGS`/`OVERWRITE_SETTINGS` do `config.rs` são montados em tempo de execução e não entram na contagem; as chaves contadas no Rust são as do `pub mod keys`, que são só as que o próprio hbb_common referencia (o restante mora no `consts.dart` e nos usos).
