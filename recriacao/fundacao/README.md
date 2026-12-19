# Fundação recriada: identidade e configuração

Primeira camada da recriação do Virtux Desk (método REA: entender →
recriar com código novo), escrita em Python puro (só stdlib) a partir do
comportamento descrito em `branding/ESPEC-RECRIACAO-01-arquitetura.md`
e `branding/ESPEC-RECRIACAO-02-protocolo.md`. É a base da ordem de
recriação da ESPEC-01: tudo o que vem depois (transporte, servidor,
cliente, interface) depende de identidade e configuração.

## O que tem aqui

### `vd_identidade.py` — quem o aparelho é

- Na primeira execução gera o par de chaves de assinatura **Ed25519**,
  a identidade criptográfica permanente do aparelho.
- A matemática da curva está implementada no próprio módulo, seguindo a
  **RFC 8032** (a stdlib não tem Ed25519). Conferido contra o vetor
  oficial de teste 1 da RFC: chave pública e assinatura batem byte a
  byte.
- Guarda a semente em `identidade.json`, no diretório de dados do
  usuário, com permissão restrita (0600 fora do Windows; pasta 0700).
  A chave privada **nunca** sai da máquina nem aparece em `repr`/log.
- API: `Identidade.carregar_ou_gerar()`, `.chave_publica` (bytes, hex
  ou base64), `.assinar(msg)`, `Identidade.verificar(pub, msg, sig)`.
  Verificação adulterada (mensagem, assinatura ou chave trocada)
  retorna `False`, sem exceção.

### `vd_config.py` — como o aparelho se apresenta

- `servidor`: endereço do servidor de encontro próprio. Vazio significa
  "usar o embutido" (no produto, o endereço e a chave do servidor da
  Virtux nascem injetados na compilação).
- `id_exibido`: ID numérico de 9 dígitos, o número que o usuário digita
  pra conectar. Nasce sorteado na primeira execução.
- `uuid_aparelho`: UUID que o servidor usa pra reconhecer a máquina por
  trás do ID (é o que amarra o registro da chave, o `RegisterPk`).
- Opções básicas: `qualidade_padrao` (`rapida`, `equilibrada` ou
  `nitida`; padrão `equilibrada`) e `gravar_sessao` (padrão desligado).
- Carrega/salva em `config.json` no mesmo diretório de dados, com
  valores padrão pra campo ausente e validação simples na entrada.

O diretório de dados segue a convenção dos demais módulos recriados:
`VIRTUX_DESK_DATA_DIR` se definido; senão `%APPDATA%\VirtuxDesk`
(Windows), `~/Library/Application Support/VirtuxDesk` (macOS) ou
`$XDG_DATA_HOME/VirtuxDesk` / `~/.local/share/VirtuxDesk` (Linux).

## Como os módulos de cima usam

- **Transporte e encontro**: lê `servidor` da config, registra a chave
  pública da identidade (`RegisterPk` com ID + UUID + chave) e assina o
  vínculo de sessão (`SignedId`) com `assinar()`.
- **Servidor e cliente de sessão**: conferem a assinatura do parceiro
  com `verificar()` antes de confiar no vínculo ID + chave.
- **Interface**: mostra `id_exibido`, edita servidor e opções pela
  config, e nunca toca na semente da identidade.

## Testes feitos antes de subir

- Vetor oficial 1 da RFC 8032 (chave e assinatura exatas).
- Assinar/verificar mensagem; recusa de mensagem adulterada, assinatura
  adulterada, chave de outro aparelho e assinatura truncada.
- Guarda e recarga da identidade mantendo a mesma chave, com permissão
  0600; assinatura depois da recarga verifica.
- Config: padrões corretos, salvar/carregar idêntico, e validação
  recusando qualidade inválida, ID fora do intervalo, UUID inválido e
  servidor malformado.

## O que falta

- **Framing** (o enquadramento de pacotes da ESPEC-02) — outro item
  desta mesma frente de fundação, ainda não recriado.
- Ligação real com o transporte: registro `RegisterPk`/`RegisterPeer`
  de verdade é do módulo de transporte e encontro.
- No produto final esta camada é reescrita na linguagem do núcleo; o
  comportamento e os formatos de arquivo daqui são o contrato.
