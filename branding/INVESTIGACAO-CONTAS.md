# Virtux Desk — contas centralizadas: investigação

Registro da rodada de administração do ciclo horário, em 19/12/2026.
Pergunta: dá pra ter contas de prestador, lista de clientes que segue o
prestador e registro de acessos no Virtux Desk?

Resposta curta: no servidor open source atual, não. Ele só faz encontro
e relay. Conta é camada de administração, e hoje ela mora fora dele.

## O que o servidor atual faz e não faz

O servidor que o Virtux Desk usa (hbbs + hbbr, open source, AGPL) entrega
ID, encontro entre as pontas e relay quando a conexão direta não fecha.
Ele não tem login, não tem lista de endereços central, não tem console
web, não tem registro de auditoria e não tem controle de quem pode
acessar qual máquina. Cada cliente guarda a própria lista, na própria
máquina.

## Opções

### 1. Continuar sem contas (estado atual)

- Bom: custo zero, já funciona, nada pra manter.
- Ruim: cada prestador monta a lista na mão, sem visão central de quem
  atendeu quem, e sem como desligar um acesso de forma central.

### 2. RustDesk Server Pro (pago, da RustDesk)

- Bom: console web, contas de login, lista de endereços que segue o
  usuário, 2FA, controle de acesso, registro de auditoria e relays
  distribuídos já prontos. Plano Individual traz 1 usuário e 20
  aparelhos; o Basic traz 10 usuários, 100 aparelhos, OIDC, LDAP e o
  gerador de cliente personalizado.
- Ruim: licença anual paga por usuário e por aparelho, é software
  fechado rodando junto do nosso servidor, e a Virtux fica dependente
  do preço e das regras deles. Preços conferidos em dezembro de 2026:
  a partir de US$ 11,88 por mês no Individual e US$ 23,88 no Basic,
  cobrados por ano.
- Fontes: comparativo de servidor auto-hospedado em noded.cloud e
  levantamento de preços em techpresso.co, lidos em 19/12/2026.

### 3. Fork de servidor com console e contas (open source)

- Existe fork ativo do servidor (linha lejianwen/rustdesk-server, usada
  por imagens como a junkerderprovinz/rustdesk) que adiciona console
  web, contas, lista de endereços sincronizada e cliente web, sem
  licença paga, mantendo AGPL.
- Bom: custo zero e contas de verdade.
- Ruim: é código de terceiro fora da linha oficial; a Virtux assume a
  manutenção, as atualizações de segurança e o risco do fork parar.
  Trocar o servidor embutido também mexe no coração do produto, então
  só com teste completo de ponta a ponta antes.

### 4. Backend próprio da Virtux (tipo Supabase)

- Bom: contas, lista e auditoria do jeito da Virtux, sem licença por
  aparelho, e reaproveita o que a equipe já usa em outros produtos.
- Ruim: é um produto dentro do produto. Precisa desenhar login, sessão,
  permissão, sincronia da lista e registro de acesso, e depois manter
  isso seguro pra sempre. O cliente atual fala com o servidor pela API
  do Server Pro; um backend próprio precisa imitar essa conversa ou
  mudar o cliente, o que aumenta o risco de quebrar função existente.

## Recomendação registrada

Pra agora: manter a opção 1 e não implementar backend. Quando a VPS
entrar e tiver mais de um prestador atendendo, reavaliar entre a
opção 3 (testar o fork em ambiente separado, sem tocar no servidor
atual) e a opção 2 (pagar o Pro se o volume justificar). A opção 4 só
vale se contas virar um diferencial que a Virtux quer vender.

Decisão final é do Leozera. Nada foi implementado nesta rodada além
deste registro.
