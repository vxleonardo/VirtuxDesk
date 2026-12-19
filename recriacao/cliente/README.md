# Cliente de sessão — recriação

A nossa versão do lado controlador da sessão (quem pede e conduz o
atendimento), escrita do zero em Python puro (biblioteca padrão) a
partir de `branding/ESPEC-RECRIACAO-01-arquitetura.md` (§3.1 e §5),
`ESPEC-RECRIACAO-02-protocolo.md` (§5.2) e
`ESPEC-RECRIACAO-03-sessao-midia.md` (§3, §7 e §8).

É a contraparte do servidor de sessão recriado
(`recriacao/servidor/vd_servidor_sessao.py`): fala o mesmo protocolo
interno da recriação, com mensagens em dict. Não é compatível com o
protocolo original de propósito.

Arquivo: `vd_cliente_sessao.py` (um arquivo só, sem dependências).

## O que faz

- Máquina de estados: ocioso -> aguardando_desafio ->
  aguardando_login -> (aguardando_aprovacao) -> ativa -> encerrada,
  com prazo de espera configurável (`expirada()`).
- Autenticação sem trafegar a senha: guarda só o hash e monta a prova
  `sha256(sal + desafio + hash_da_senha)` quando o par emite o
  desafio. Senha e prova nunca entram no histórico nem na visão local.
- Aprovação do outro lado: `login_pendente` só muda o estado pra
  aguardando_aprovacao; nada é reenviado por conta própria.
- `login_ok` conferido: o codec devolvido precisa estar entre os que
  este cliente decodifica; guarda permissões efetivas, plataforma e
  monitores, e o monitor atual começa no primeiro anunciado.
- Permissões respeitadas aqui também: sem a permissão efetiva,
  entrada, clipboard e arquivo nem saem do cliente.
- Serviços assinados localmente (vídeo, áudio, entrada, clipboard,
  exibição, arquivo, terminal, cursor); quadro de vídeo só é
  entregue quando o vídeo está assinado e o quadro é do monitor
  atual — o resto é contado como ignorado.
- `test_delay` com carimbo: na resposta, calcula o tempo de ida e
  volta pelo relógio injetável e guarda em `ultimo_atraso`.
- Troca de monitor só pra índice anunciado pelo par.

## Uso

```python
cliente = ClienteSessao(ConfigCliente(senha="...", nome="prestador"))
saida = cliente.iniciar()          # mensagens pro transporte enviar
for msg in mensagens_do_par:
    saida += cliente.tratar(msg)   # desafio -> login, login_ok -> ativa
```

## O que falta

- Transporte real (direto, relay e LAN) ligando este núcleo.
- Decodificador de vídeo de verdade atrás da entrega de quadros e
  renderização/cursor/áudio na interface.
- Cifragem de ponta a ponta (frente do transporte) e 2FA no login.
- Reconexão automática com retomada de serviços assinados.

## Teste

Validado localmente antes de subir, falando de verdade com o
servidor de sessão recriado: fluxo completo até ativa, prova que
interopera byte a byte com a do servidor, senha errada encerrando,
aprovação local, somente-ver bloqueando entrada e clipboard no
próprio cliente, codec negociado, quadro só do monitor atual,
troca de monitor válida e inválida, atraso medido com relógio
falso, prazo de espera e encerramento local. 24 verificações
passaram.
