import 'package:flutter/material.dart';

import 'vd_tokens.dart';

/// Chat da sessão e gravação pela barra recriados (ESPEC-05,
/// passo 8, §3.15 e §3.16).
///
/// O chat é por sessão: cada conversa guarda as próprias mensagens
/// e o próprio contador de não lidas, e trocar de sessão troca a
/// conversa e zera o contador da sessão que ficou ativa. Mensagens
/// do próprio usuário e do outro lado têm lados e cores diferentes.
/// O campo usa o texto da especificação e envia por Enter ou pelo
/// botão, só com texto de verdade.
///
/// A gravação é o botão REC da barra: liga e desliga, com indicador
/// visível enquanto grava. O estado é consultado na abertura da
/// janela e guardado por sessão. Gravar depende da permissão da
/// sessão; a gravação automática de entrada e de saída vem das
/// configurações, e o local dos arquivos é tratado pelo núcleo,
/// nunca escolhido por esta interface.
///
/// Código novo, escrito a partir da especificação. Nenhuma função,
/// opção ou chamada do produto atual é alterada por este arquivo:
/// quem chama fornece as mensagens e o estado real e recebe cada
/// ação por callback.

/// Uma mensagem do chat de uma sessão.
class VdMensagemChat {
  final String id;
  final String texto;
  final bool minha;
  final DateTime? hora;

  const VdMensagemChat({
    required this.id,
    required this.texto,
    required this.minha,
    this.hora,
  });
}

/// Conversa de uma sessão: mensagens em ordem e não lidas.
class VdConversaChat {
  final String sessaoId;
  final List<VdMensagemChat> mensagens;
  final int naoLidas;

  const VdConversaChat({
    required this.sessaoId,
    this.mensagens = const <VdMensagemChat>[],
    this.naoLidas = 0,
  });

  VdConversaChat copiar({List<VdMensagemChat>? mensagens, int? naoLidas}) {
    return VdConversaChat(
      sessaoId: sessaoId,
      mensagens: mensagens ?? this.mensagens,
      naoLidas: naoLidas ?? this.naoLidas,
    );
  }
}

/// Acrescenta uma mensagem à conversa. Mensagem do outro lado com
/// o chat fechado soma uma não lida; a própria nunca soma.
VdConversaChat vdReceberMensagem(
  VdConversaChat conversa,
  VdMensagemChat mensagem, {
  required bool chatAberto,
}) {
  final List<VdMensagemChat> novas = <VdMensagemChat>[
    ...conversa.mensagens,
    mensagem,
  ];
  final bool soma = !mensagem.minha && !chatAberto;
  return conversa.copiar(
    mensagens: novas,
    naoLidas: soma ? conversa.naoLidas + 1 : conversa.naoLidas,
  );
}

/// Abrir o chat da sessão zera o contador dela.
VdConversaChat vdAbrirConversa(VdConversaChat conversa) {
  return conversa.copiar(naoLidas: 0);
}

/// Total de não lidas de todas as sessões, pro selo geral.
int vdTotalNaoLidas(Iterable<VdConversaChat> conversas) {
  int total = 0;
  for (final VdConversaChat conversa in conversas) {
    total += conversa.naoLidas;
  }
  return total;
}

/// Conversa da sessão ativa num mapa por sessão. Sessão sem
/// conversa ainda nasce vazia, sem inventar mensagem.
VdConversaChat vdConversaDaSessao(
  Map<String, VdConversaChat> conversas,
  String sessaoId,
) {
  return conversas[sessaoId] ?? VdConversaChat(sessaoId: sessaoId);
}

/// Enviar só com texto de verdade: vazio ou só espaços não envia.
bool vdPodeEnviarChat(String texto) {
  return texto.trim().isNotEmpty;
}

/// Texto que sai no envio: sem espaços sobrando nas pontas.
String vdTextoParaEnviar(String texto) {
  return texto.trim();
}

/// Hora curta da mensagem, ou texto vazio sem hora real.
String vdFormatarHoraMensagem(DateTime? hora) {
  if (hora == null) return '';
  final String h = hora.hour.toString().padLeft(2, '0');
  final String m = hora.minute.toString().padLeft(2, '0');
  return '$h:$m';
}

/// Lado da bolha: a minha fica à direita, a do outro à esquerda.
bool vdBolhaADireita(VdMensagemChat mensagem) {
  return mensagem.minha;
}

/// Estado de gravação de uma sessão.
enum VdEstadoGravacao { desligada, gravando }

/// Direção da sessão, pras regras de gravação automática.
enum VdDirecaoSessao { saida, entrada }

/// Gravar pede a permissão de gravar sessão ligada na sessão.
bool vdPodeGravar({required bool permissaoGravar}) {
  return permissaoGravar;
}

/// Automática: saída grava se a opção de saída está ligada, e o
/// mesmo vale pra entrada. Sem a opção, nada grava sozinho.
bool vdDeveGravarAutomatico({
  required VdDirecaoSessao direcao,
  required bool automaticoSaida,
  required bool automaticoEntrada,
}) {
  return switch (direcao) {
    VdDirecaoSessao.saida => automaticoSaida,
    VdDirecaoSessao.entrada => automaticoEntrada,
  };
}

/// Estado na abertura da janela: gravando só quando o núcleo diz
/// que aquela sessão já está gravando e a permissão segue ligada.
VdEstadoGravacao vdEstadoGravacaoInicial({
  required bool gravandoNoNucleo,
  required bool permissaoGravar,
}) {
  if (gravandoNoNucleo && permissaoGravar) {
    return VdEstadoGravacao.gravando;
  }
  return VdEstadoGravacao.desligada;
}

/// Rótulo do botão REC nos dois estados.
String vdRotuloGravacao(VdEstadoGravacao estado) {
  return switch (estado) {
    VdEstadoGravacao.gravando => 'Parar gravação',
    VdEstadoGravacao.desligada => 'Gravar',
  };
}

/// Bolha de mensagem: minha em petróleo com texto claro à direita,
/// do outro lado em superfície com texto escuro à esquerda.
class VdBolhaChat extends StatelessWidget {
  final VdMensagemChat mensagem;

  const VdBolhaChat({super.key, required this.mensagem});

  @override
  Widget build(BuildContext context) {
    final bool direita = vdBolhaADireita(mensagem);
    final bool escuro =
        Theme.of(context).brightness == Brightness.dark;
    final Color fundo = direita
        ? VdCores.petroleo
        : (escuro ? VdCores.superficieEscura : VdCores.superficie);
    final Color corTexto =
        direita ? VdCores.textoSobreEscuro : (escuro ? VdCores.textoSobreEscuro : VdCores.textoEscuro);
    final String hora = vdFormatarHoraMensagem(mensagem.hora);
    return Align(
      alignment: direita ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: const BoxConstraints(maxWidth: 420),
        margin: const EdgeInsets.symmetric(
          horizontal: VdEspacamentos.m,
          vertical: VdEspacamentos.pp,
        ),
        padding: const EdgeInsets.all(VdEspacamentos.m),
        decoration: BoxDecoration(
          color: fundo,
          borderRadius: VdRaios.cartaoBordas,
          border: direita
              ? null
              : Border.all(color: VdCores.borda),
        ),
        child: Column(
          crossAxisAlignment:
              direita ? CrossAxisAlignment.end : CrossAxisAlignment.start,
          children: <Widget>[
            Text(mensagem.texto, style: TextStyle(color: corTexto)),
            if (hora.isNotEmpty) ...<Widget>[
              const SizedBox(height: VdEspacamentos.pp),
              Text(
                hora,
                style: TextStyle(
                  color: corTexto.withValues(alpha: 0.7),
                  fontSize: 11,
                  fontFeatures: VdTipografia.algarismosTabulares,
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

/// Botão de chat com contador de não lidas. Sem não lidas, o
/// contador não aparece.
class VdBotaoChat extends StatelessWidget {
  final int naoLidas;
  final VoidCallback? onAbrir;

  const VdBotaoChat({super.key, this.naoLidas = 0, this.onAbrir});

  @override
  Widget build(BuildContext context) {
    return Stack(
      clipBehavior: Clip.none,
      children: <Widget>[
        IconButton(
          onPressed: onAbrir,
          tooltip: 'Chat',
          icon: const Icon(Icons.chat_bubble_outline),
        ),
        if (naoLidas > 0)
          Positioned(
            right: 2,
            top: 2,
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 5, vertical: 1),
              decoration: const BoxDecoration(
                color: VdCores.erro,
                borderRadius: BorderRadius.all(Radius.circular(9)),
              ),
              child: Text(
                naoLidas > 99 ? '99+' : '$naoLidas',
                style: const TextStyle(
                  color: VdCores.textoSobreEscuro,
                  fontSize: 10,
                  fontFeatures: VdTipografia.algarismosTabulares,
                ),
              ),
            ),
          ),
      ],
    );
  }
}

/// Painel de chat de uma sessão: lista, estado vazio e campo de
/// envio por Enter ou pelo botão.
class VdPainelChat extends StatefulWidget {
  final VdConversaChat conversa;
  final ValueChanged<String>? onEnviar;

  const VdPainelChat({super.key, required this.conversa, this.onEnviar});

  @override
  State<VdPainelChat> createState() => _VdPainelChatState();
}

class _VdPainelChatState extends State<VdPainelChat> {
  final TextEditingController _campo = TextEditingController();

  @override
  void dispose() {
    _campo.dispose();
    super.dispose();
  }

  void _enviar() {
    if (!vdPodeEnviarChat(_campo.text)) return;
    widget.onEnviar?.call(vdTextoParaEnviar(_campo.text));
    _campo.clear();
    setState(() {});
  }

  @override
  Widget build(BuildContext context) {
    final List<VdMensagemChat> mensagens = widget.conversa.mensagens;
    return Column(
      children: <Widget>[
        Expanded(
          child: mensagens.isEmpty
              ? const Center(child: Text('Nenhuma mensagem ainda.'))
              : ListView.builder(
                  itemCount: mensagens.length,
                  itemBuilder: (BuildContext context, int indice) {
                    return VdBolhaChat(mensagem: mensagens[indice]);
                  },
                ),
        ),
        Padding(
          padding: const EdgeInsets.all(VdEspacamentos.m),
          child: Row(
            children: <Widget>[
              Expanded(
                child: TextField(
                  controller: _campo,
                  decoration: const InputDecoration(
                    hintText: 'Escreva uma mensagem',
                  ),
                  onChanged: (String _) => setState(() {}),
                  onSubmitted: (String _) => _enviar(),
                ),
              ),
              const SizedBox(width: VdEspacamentos.p),
              IconButton(
                onPressed: vdPodeEnviarChat(_campo.text) ? _enviar : null,
                tooltip: 'Enviar',
                icon: const Icon(Icons.send),
              ),
            ],
          ),
        ),
      ],
    );
  }
}

/// Botão REC da barra da sessão, com indicador visível gravando.
/// Sem a permissão de gravar, o botão fica desligado.
class VdBotaoGravar extends StatelessWidget {
  final VdEstadoGravacao estado;
  final bool permissaoGravar;
  final VoidCallback? onAlternar;

  const VdBotaoGravar({
    super.key,
    this.estado = VdEstadoGravacao.desligada,
    this.permissaoGravar = false,
    this.onAlternar,
  });

  @override
  Widget build(BuildContext context) {
    final bool gravando = estado == VdEstadoGravacao.gravando;
    final bool pode = vdPodeGravar(permissaoGravar: permissaoGravar);
    return TextButton.icon(
      onPressed: pode ? onAlternar : null,
      icon: Icon(
        Icons.fiber_manual_record,
        size: 14,
        color: gravando ? VdCores.erro : null,
      ),
      label: Row(
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          const Text('REC'),
          if (gravando) ...<Widget>[
            const SizedBox(width: VdEspacamentos.pp),
            Container(
              width: 8,
              height: 8,
              decoration: const BoxDecoration(
                color: VdCores.erro,
                shape: BoxShape.circle,
              ),
            ),
          ],
        ],
      ),
    );
  }
}

/// Cartão das opções de gravação ligadas à sessão: permissão,
/// automáticas de saída e de entrada e o local tratado pelo
/// núcleo, mostrado só como informação quando ele é conhecido.
class VdOpcoesGravacao extends StatelessWidget {
  final bool permissaoGravar;
  final bool automaticoSaida;
  final bool automaticoEntrada;
  final String localArquivos;

  const VdOpcoesGravacao({
    super.key,
    this.permissaoGravar = false,
    this.automaticoSaida = false,
    this.automaticoEntrada = false,
    this.localArquivos = '',
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: <Widget>[
        Text('Gravar sessão: ${permissaoGravar ? 'permitido' : 'não permitido'}'),
        Text(
          'Gravar automaticamente as sessões de saída: '
          '${automaticoSaida ? 'ligado' : 'desligado'}',
        ),
        Text(
          'Gravar automaticamente as sessões de entrada: '
          '${automaticoEntrada ? 'ligado' : 'desligado'}',
        ),
        if (localArquivos.isNotEmpty)
          Text('Local dos arquivos: $localArquivos'),
      ],
    );
  }
}
