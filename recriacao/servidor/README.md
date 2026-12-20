# Servidor de encontro — recriação

A nossa versão do servidor de rendezvous (o papel que o hbbs faz no
desenho original), escrita do zero em Python puro (biblioteca padrão,
`asyncio`) a partir dos fluxos descritos em
`branding/ESPEC-RECRIACAO-02-protocolo.md`.

É o "catálogo e porteiro" do Virtux Desk recriado: guarda quem está
online e onde, apresenta um aparelho ao outro, coordena a tentativa de
conexão direta e pareia os dois lados quando a sessão precisa de relay.
Ele não vê imagem, som nem comandos da sessão.

Arquivo: `vd_servidor_encontro.py` (um arquivo só, sem dependências).

## Como subir

```bash
python3 vd_servidor_encontro.py                 # 0.0.0.0:21116
python3 vd_servidor_encontro.py --porta 21116 --ttl-presenca 45 --ttl-relay 120
```

- `--ttl-presenca`: segundos sem batimento até a presença do aparelho
  expirar (padrão 45). O servidor sugere ao aparelho um `keep_alive` de
  um terço desse valor na resposta do registro.
- `--ttl-relay`: segundos de validade do código de pareamento de relay
  (padrão 120).

## Protocolo (o nosso, interno da recriação)

Transporte: TCP, uma mensagem JSON por linha (terminada em `\n`), UTF-8.
Não é compatível com o protocolo original de propósito: é o protocolo
da recriação, desenhado a partir dos mesmos fluxos.

Toda conexão começa sem registro: qualquer mensagem antes de `registrar`
recebe `{"tipo": "erro", "motivo": "nao_registrado"}`. Depois do
registro, qualquer mensagem do aparelho renova a presença dele (o canal
vivo é o batimento, como no desenho estudado).

### Mensagens do aparelho para o servidor

| tipo | campos | o que faz |
|---|---|---|
| `registrar` | `id`, `chave_publica`, `uuid` | Registra o aparelho. O endereço público é o observado na conexão, nunca o declarado. |
| `presenca` | — | Batimento: renova a presença. |
| `consultar` | `ids` (lista) | Pergunta quem da lista está online. |
| `pedir_furo` | `alvo`, `nat`, `tipo_conexao` | Pede conexão com um aparelho. O servidor avisa o alvo na hora. |
| `furo_enviado` | `para`, `nat` | O alvo confirma que disparou o furo. O servidor libera os dois lados ao mesmo tempo. |
| `relay_criar` | — | Pede um código de pareamento de relay. |
| `relay_entrar` | `codigo` | O segundo lado apresenta o código e pareia. |
| `sair` | — | Encerra a conexão. A presença continua até o prazo vencer. |

### Mensagens do servidor

| tipo | quando |
|---|---|
| `registrado` | Resposta do registro: `resultado` é `ok`, `id_invalido`, `uuid_nao_confere`, `chave_nao_confere` ou `dados_faltando`; em `ok` vem o `keep_alive` sugerido. |
| `presenca_ok` | Resposta do batimento, com `expira_em_segundos`. |
| `presenca_resposta` | Resposta da consulta: `online` é um mapa id → verdadeiro/falso. |
| `furo` | Aviso ao alvo: quem chamou (`de`), endereço público dele, NAT e tipo de conexão. |
| `furo_a_caminho` | Ao solicitante: o alvo foi avisado. |
| `furo_resposta` | Ao solicitante: `resultado` `ok` com endereço público e `chave_publica` do alvo, ou o motivo (`alvo_offline`, `alvo_sem_canal`). |
| `furo_confirmado` | Ao alvo, no mesmo instante da `furo_resposta`: endereço do solicitante e o mesmo carimbo `agora`, pra os dois tentarem juntos. |
| `relay_codigo` | Ao criador: `codigo` (6 caracteres, sem ambíguos), `sessao` e o prazo. |
| `relay_pareado` | Aos dois lados ao parear: mesma `sessao`, o `par` e a `chave_publica_par`. |
| `relay_resposta` | Recusa do pareamento: `codigo_invalido`, `codigo_expirado`, `codigo_do_proprio_aparelho` ou `par_offline`. |
| `erro` | `json_invalido`, `nao_registrado`, `tipo_desconhecido` ou `controlador_offline`. |

### Regras que o servidor garante

- **Um ID, uma máquina**: re-registro do mesmo ID com outro UUID ou
  outra chave é recusado enquanto a presença estiver válida.
- **Presença com prazo**: sem batimento, o aparelho some da consulta
  quando o prazo vence (uma varredura a cada segundo limpa os vencidos).
- **Código de relay de uso único e com prazo**: pareou, o código deixa
  de existir; venceu o prazo, é recusado e apagado. O alfabeto não tem
  caracteres ambíguos (0/O, 1/I), pra poder ser ditado por telefone.

## Modelo de confiança

Hoje o servidor **confia na declaração** do aparelho no registro: quem
chega primeiro com um ID novo fica com ele, e a trava de UUID/chave só
protege IDs já registrados e presentes. A `chave_publica` entregue no
furo é a que o próprio aparelho declarou.

**Próximo passo (desenhado na ESPEC-02, seção 6):** o servidor ganha um
par de chaves raiz próprio e passa a **assinar o vínculo ID + chave
pública** de cada aparelho registrado. Quem recebe a chave de um par
confere a assinatura da raiz embutida no programa, e o aparelho prova
ser dono da chave privada no aperto de mão da sessão. Só com isso o
vínculo vira prova, e não declaração. A troca de chaves da sessão
(cifragem de ponta a ponta) é frente do transporte, não deste servidor.

## O que falta

- **UDP**: o registro de presença por datagrama (que revela o endereço
  público também atrás de NATs mais chatos) e o furo em UDP.
- ~~**Persistência**~~: feita em `vd_servidor_persistencia.py` (abaixo);
  falta só o servidor principal chamar salvar/carregar na subida e na
  varredura.
- **Assinatura do vínculo ID + chave** pela raiz do servidor (acima).
- **Teste de NAT** assistido pelo servidor (medir o mapeamento em duas
  conexões e classificar cone/simétrico).
- **Canal cifrado** entre aparelho e servidor.
- **Atalho de mesma rede** (endereço local quando os dois estão na
  mesma LAN).

## Teste

O módulo foi validado nesta máquina antes de subir, com dois aparelhos
falsos falando o protocolo de verdade: registro dos dois, recusa de
UUID de outra máquina, consulta de presença, batimento, furo coordenado
com liberação simultânea dos dois lados, furo pra alvo offline, relay
com código errado, pareamento com a mesma sessão dos dois lados e
reuso de código recusado. Numa segunda instância com presença de 2
segundos, o aparelho some da consulta quando o prazo vence.


## Servidor de sessão (o lado controlado)

Arquivo: `vd_servidor_sessao.py` (um arquivo só, sem dependências),
escrito do zero a partir da ESPEC-01 §3.2/§5, ESPEC-02 §5.2 e
ESPEC-03 §3/§7/§8. É quem atende uma conexão já transportada:
máquina de estados aguardando_login -> desafio -> ativa (com parada
opcional em aguardando_aprovacao), autenticação por sal + desafio
sem a senha trafegar, freio de tentativas por endereço, negociação
de codec por interseção com queda pra VP9, permissões efetivas com
modo somente-ver, serviços por conexão com distribuição de quadros
só pra quem assinou o monitor atual, test_delay, troca de monitor
validada e a lista de sessões pro gerenciador de conexões. Senha e
prova nunca entram na auditoria. Validado localmente com 27
verificações antes de subir (login, freio, aprovação, somente-ver,
fallback de codec, quadros por monitor e limite de sessões).
Falta: transporte TCP real ligando este núcleo, captura/encoder de
verdade atrás das injeções, e a cifragem de ponta a ponta.

## Servidor de relé de tráfego (o nosso hbbr)

Arquivo: `vd_servidor_rele.py` (um arquivo só, sem dependências),
escrito do zero a partir da ESPEC-02. Quando a conexão direta não sai,
os dois aparelhos se ligam ao relé com a sessão que o servidor de
encontro pareou e ele repassa os pacotes de um lado pro outro.

O relé é cego de propósito: o tráfego já vai cifrado de ponta a ponta,
então os pacotes são bytes opacos — nunca abertos, nunca registrados,
só contados (pacotes e bytes por direção). Sessão nasce `aguardando`,
vira `ativa` quando os dois lados anexam o transporte e encerra pros
dois quando um lado cai, quando o prazo de pareamento vence ou quando
o teto de bytes da sessão (se configurado) estoura. Pacote acima do
teto (padrão 4 MiB) é recusado sem derrubar a sessão. Quem não é
participante da sessão não anexa nem encaminha: falha fechada.

`ServidorReleTcp` sobe o núcleo em TCP: a primeira linha é um JSON
`{"sessao": ..., "aparelho": ...}` e depois os pacotes seguem com
moldura de 4 bytes (tamanho em big-endian). Validado localmente com
21 verificações antes de subir, incluindo dois clientes TCP de
verdade em localhost trocando um pacote intacto pelo relé.
Falta: ligar o pareamento do servidor de encontro direto neste
módulo (hoje quem chama `registrar_sessao` é o integrador) e o
transporte UDP do relé.

## Persistência dos vínculos do encontro

Arquivo: `vd_servidor_persistencia.py` (um arquivo só, sem
dependências), escrito do zero a partir desta pendência e da ESPEC-02
(no desenho estudado, identidade e cadastro vivem num diretório de
dados que sobrevive a reinício e a troca do programa).

Guarda só o vínculo ID -> uuid da máquina, chave pública, último
endereço observado e quando foi visto, em JSON com versão, gravado
de forma atômica (temporário, fsync, troca) com permissão 0600.
Presença não é persistida como estado: registro carregado com o
prazo vencido volta como vínculo conhecido, mas fora de presença —
o aparelho bate de novo pra ficar online. É assim que a trava
uuid/chave sobrevive ao reinício sem ressuscitar presença. Entrada
inválida é pulada com aviso contado; arquivo corrompido ou de outra
versão devolve vazio com aviso e não é apagado; campo com cara de
segredo recusa a gravação inteira. `vinculos()` devolve o mapa pra
reaplicar a trava. Validado localmente com 22 verificações antes de
subir (ida e volta, online x só vínculo, segredo recusado,
corrompido intacto, duplicado pulado). Falta: o servidor de
encontro principal chamar salvar/carregar (hoje quem chama é o
integrador).
