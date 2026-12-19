# Contas no Virtux Desk: precisa de backend?

Estudo de decisão, 19/12/2026. Pergunta: pra ter login de prestador, cadastro de clientes e controle de quem ativa o assistente de IA, precisa de algo tipo Supabase?

Resposta curta: hoje não. Detalhe abaixo.

## Ponto de partida

O servidor open source (hbbs/hbbr) não tem contas. A conexão é ID do dispositivo + senha, direto entre cliente e servidor. Conta, usuário, grupo, permissão e log central são recursos do Server Pro, pago. Qualquer rota de contas é uma camada por cima, nenhuma muda o transporte.

## Rota 1: seguir sem contas (como está hoje)

- Custo: zero, além da VPS do servidor.
- Esforço: zero, já funciona.
- Ganha: simplicidade total, nada novo pra manter nem pra vazar.
- Perde: sem login individual não há rastro de quem conectou em quem, sem revogação por pessoa (trocar alguém da equipe = trocar a senha dos dispositivos), cadastro de clientes fica em planilha ou na cabeça, e a permissão do assistente de IA é só o arquivo local de configuração em cada máquina.
- Risco: baixo enquanto forem poucos prestadores conhecidos. Cresce junto com a equipe.

## Rota 2: RustDesk Server Pro

- O que inclui: contas de usuário com login no cliente e no console web, 2FA, console de administração (dispositivos, grupos, permissões, estratégias de configuração sincronizadas), catálogo de endereços compartilhado, logs de conexão e de transferência, controle de acesso por usuário/grupo, gerador de cliente personalizado. No plano Basic entram SSO OIDC e LDAP.
- Preço oficial (rustdesk.com/pricing, conferido em dezembro/2026): Individual US$ 11,88/mês cobrado por ano (1 usuário de login, 20 dispositivos gerenciados); Basic US$ 23,88/mês anual (10 usuários, 100 dispositivos); acima disso, +US$ 1,20 por usuário e +US$ 0,12 por dispositivo ao mês. Continua self-hosted, não é SaaS: o servidor roda na VPS da Virtux.
- Ganha: contas de verdade, integradas ao transporte. O console enxerga e bloqueia dispositivo, aplica permissão e guarda log. É a única rota pronta em que a permissão vale dentro da conexão, não só no papel.
- Perde: custo recorrente em dólar, dependência de fornecedor fechado, e teto por dispositivo gerenciado (passou do plano, dispositivo é desativado até ajustar a licença).
- Risco: trocar o hbbs atual pelo Pro mexe no coração do produto e exige reteste completo das conexões.

## Rota 3: backend próprio com Supabase (só a camada de gestão)

Desenho: Supabase (auth + Postgres) guarda prestadores, clientes, dispositivos e a flag de quem pode ativar o assistente. O app consulta esse backend no login do prestador e baixa as regras. hbbs/hbbr seguem cuidando só do transporte.

- Custo: plano free do Supabase cobre o começo; Pro é US$ 25/mês quando precisar. Mais o tempo de desenvolvimento, que é o custo real.
- O que dá pra controlar de verdade por fora:
  - Login do prestador no app (conta Virtux, não conta do transporte).
  - Cadastro de clientes e dispositivos (nome, empresa, ID, observações), virando um catálogo próprio, melhor que o do Pro pra necessidade local.
  - Permissão do assistente de IA: o backend diz sim ou não e o app respeita, no mesmo modelo do arquivo de configuração local já criado na recriação.
  - Registro de atendimentos que o próprio app enviar (início, fim, cliente), como relatório.
- O que NÃO dá pra controlar por fora:
  - Bloquear uma conexão no transporte. Quem souber ID e senha de um dispositivo conecta direto pelo hbbs, sem passar pelo backend. A permissão vira regra do app, não trava técnica.
  - Log autoritativo do servidor: o hbbs open source não expõe log de conexões pra auditar por fora.
  - Empurrar configuração e senha pros clientes de forma central e garantida.
- Ganha: dados e regras são da Virtux, sem mensalidade por dispositivo, e a camada de gestão evolui no ritmo do produto.
- Perde: é um segundo sistema pra construir, hospedar e dar suporte. E a limitação acima é estrutural: gestão forte, trava fraca.
- Risco: vender internamente a ideia de "controle" quando o controle é parcial. Se um dia a exigência for travar de verdade, essa rota não entrega sozinha.

## Rota 4: mínimo interno (arquivo/serviço simples da Virtux)

- Desenho: um cadastro simples (planilha estruturada ou um servicinho interno com banco local) com prestadores, clientes e IDs, mantido pelo admin. Permissão do assistente continua no arquivo local de cada máquina, revisado pelo admin.
- Custo: praticamente zero. Esforço: horas, não semanas.
- Ganha: sai do improviso sem construir sistema. Dá nome e dono pra cada dispositivo.
- Perde: sem login, sem automação, sem sincronia. É organização, não controle.
- Risco: virar a solução definitiva por inércia e ficar devendo a mesma decisão depois, com mais gente dentro.

## Recomendação

Pro estágio atual (uso interno, poucos prestadores, produto ainda em construção): ficar na Rota 1 com o tempero da Rota 4. Ou seja, sem backend nenhum agora, mas com o cadastro simples de clientes e dispositivos organizado desde já, e a permissão do assistente no arquivo local que a recriação já implementou. Não construir Supabase agora: seria pagar custo de desenvolvimento e manutenção pra controlar uma camada que ainda não tem escala, e com trava fraca mesmo assim.

Gatilho pra mudar de rota: quando acontecer qualquer um destes, reabrir a decisão:
- Entrar o segundo ou terceiro prestador usando o sistema com clientes de verdade (aí login individual e rastro viram necessidade, não luxo).
- Um cliente pedir relatório de acessos ou exigir controle formal de quem acessa a máquina dele.
- A Virtux decidir vender o Virtux Desk como serviço pra fora (aí a conversa muda de escala e de responsabilidade).

Nesse ponto, a escolha provável é o Server Pro (Rota 2), porque é a única com trava real no transporte, e o custo anual do Basic (cerca de US$ 287/ano) sai mais barato que desenvolver e manter a mesma coisa no Supabase. A Rota 3 só ganha se o cadastro próprio e as regras locais pesarem mais que a trava, o que não é o caso hoje.

## Fontes

- Página oficial de preços do RustDesk (planos, limites e valores): https://rustdesk.com/pricing
- Documentação oficial do Server Pro e do console web: https://rustdesk.com/docs/en/self-host/rustdesk-server-pro/console/
- Resumo de preços conferido em dezembro/2026: https://techpresso.co/blog/rustdesk-pricing
- Preços do Supabase: https://supabase.com/pricing
