import 'package:flutter/material.dart';

import 'vd_componentes.dart';
import 'vd_configuracoes.dart';
import 'vd_tokens.dart';

/// CM, o painel de acesso recebido (ESPEC-05, passo 7, §3.11 e §6.2).
///
/// É a janela de quem está sendo acessado: um componente só com a
/// solicitação aguardando aceite, a sessão conectada e a chamada de
/// voz dentro do mesmo painel. Nada conecta antes do aceite de quem
/// recebe, a grade de permissões segue editável enquanto a mudança
/// é permitida e aceitar ou recusar a chamada de voz é um fluxo
/// separado do aceite de acesso: um nunca muda o outro.
///
/// Código novo, escrito a partir da especificação. Nenhuma função,
/// opção ou chamada do produto atual é alterada por este arquivo:
/// quem chama fornece o estado real vindo do núcleo (clientes,
/// permissões, duração e chamada) e recebe cada ação por callback.
/// Sem clientes, a janela mostra o próprio ID e o estado do serviço.

/// Estado de um cliente no CM.
enum VdEstadoClienteCm { solicitacao, conectado }

/// Estado da chamada de voz dentro do painel, separado do acesso.
enum VdEstadoChamadaCm { nenhuma, chegando, emChamada }

/// Estado do serviço local, mostrado no estado vazio do CM.
enum VdEstadoServicoCm { pronto, conectando, parado }

extension VdEstadoServicoCmRotulo on VdEstadoServicoCm {
  String get rotulo => switch (this) {
        VdEstadoServicoCm.pronto => 'Pronto para receber conexões',
        VdEstadoServicoCm.conectando => 'Conectando...',
        VdEstadoServicoCm.parado => 'Serviço parado',
      };
}

/// Um cliente pedindo acesso ou já conectado neste aparelho.
class VdClienteCm {
  final String id;
  final String nome;
  final String idRemoto;
  final VdEstadoClienteCm estado;
  final Duration duracao;
  final Map<String, bool> permissoes;
  final bool podeModificarPermissoes;
  final bool podeElevar;
  final bool elevado;
  final VdEstadoChamadaCm chamada;
  final int naoLidasChat;

  const VdClienteCm({
    required this.id,
    required this.nome,
    required this.idRemoto,
    required this.estado,
    this.duracao = Duration.zero,
    this.permissoes = const <String, bool>{},
    this.podeModificarPermissoes = true,
    this.podeElevar = false,
    this.elevado = false,
    this.chamada = VdEstadoChamadaCm.nenhuma,
    this.naoLidasChat = 0,
  });

  bool get conectado => estado == VdEstadoClienteCm.conectado;
}

/// Rótulo do botão de aceite: eleva junto quando a elevação é
/// possível e ainda não foi aplicada.
String vdRotuloAceite(VdClienteCm cliente) {
  return cliente.podeElevar && !cliente.elevado
      ? 'Aceitar e elevar'
      : 'Aceitar';
}

/// Duração da sessão como MM:SS, ou H:MM:SS a partir de uma hora.
/// Valor negativo conta como zero.
String vdFormatarDuracaoCm(Duration duracao) {
  final Duration d = duracao.isNegative ? Duration.zero : duracao;
  final int total = d.inSeconds;
  final int horas = total ~/ 3600;
  final int minutos = (total % 3600) ~/ 60;
  final int segundos = total % 60;
  String dois(int v) => v.toString().padLeft(2, '0');
  if (horas > 0) return '$horas:${dois(minutos)}:${dois(segundos)}';
  return '${dois(minutos)}:${dois(segundos)}';
}

/// A grade pode mexer? Só com a sessão em solicitação ou conectada
/// e quando o núcleo permite modificar permissões nesta sessão.
/// A chamada de voz não trava nem libera a grade.
bool vdPodeEditarPermissoesCm(VdClienteCm cliente) {
  return cliente.podeModificarPermissoes;
}

/// Ações principais do painel, na ordem, por estado do cliente.
/// A chamada entra como ação própria, sem tocar nas de acesso.
List<String> vdAcoesCm(VdClienteCm cliente) {
  final List<String> acoes = <String>[];
  if (!cliente.conectado) {
    acoes.add(vdRotuloAceite(cliente));
    acoes.add('Cancelar');
    return acoes;
  }
  acoes.add('Chat');
  if (cliente.podeElevar && !cliente.elevado) acoes.add('Elevar');
  if (cliente.chamada == VdEstadoChamadaCm.chegando) {
    acoes.add('Aceitar chamada');
    acoes.add('Recusar chamada');
  } else if (cliente.chamada == VdEstadoChamadaCm.emChamada) {
    acoes.add('Encerrar chamada');
  }
  acoes.add('Desconectar');
  return acoes;
}

/// Aceitar a chamada muda só a chamada, nunca o aceite de acesso:
/// cliente em solicitação continua em solicitação.
VdEstadoChamadaCm vdAoAceitarChamada(VdClienteCm cliente) {
  return cliente.chamada == VdEstadoChamadaCm.chegando
      ? VdEstadoChamadaCm.emChamada
      : cliente.chamada;
}

/// Inicial do avatar: primeira letra do nome, maiúscula.
String vdInicialCliente(String nome) {
  final String limpo = nome.trim();
  if (limpo.isEmpty) return '?';
  return limpo.substring(0, 1).toUpperCase();
}

/// Painel de um cliente no CM, nos estados da especificação.
class VdPainelClienteCm extends StatelessWidget {
  final VdClienteCm cliente;
  final bool windows;
  final VoidCallback? onCopiarId;
  final void Function(String idPermissao, bool valor)? onAlternarPermissao;
  final VoidCallback? onAceitar;
  final VoidCallback? onCancelar;
  final VoidCallback? onAbrirChat;
  final VoidCallback? onElevar;
  final VoidCallback? onDesconectar;
  final VoidCallback? onAceitarChamada;
  final VoidCallback? onRecusarChamada;
  final VoidCallback? onEncerrarChamada;

  const VdPainelClienteCm({
    super.key,
    required this.cliente,
    this.windows = true,
    this.onCopiarId,
    this.onAlternarPermissao,
    this.onAceitar,
    this.onCancelar,
    this.onAbrirChat,
    this.onElevar,
    this.onDesconectar,
    this.onAceitarChamada,
    this.onRecusarChamada,
    this.onEncerrarChamada,
  });

  @override
  Widget build(BuildContext context) {
    final bool editavel = vdPodeEditarPermissoesCm(cliente);
    final List<VdPermissaoDef> visiveis =
        vdPermissoesVisiveis(windows: windows);
    return VdCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          Row(
            children: <Widget>[
              CircleAvatar(
                backgroundColor: VdCores.petroleo,
                foregroundColor: VdCores.textoSobreEscuro,
                child: Text(vdInicialCliente(cliente.nome)),
              ),
              const SizedBox(width: VdEspacamentos.m),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: <Widget>[
                    Text(
                      cliente.nome,
                      style: const TextStyle(
                        fontFamily: VdTipografia.familiaFonte,
                        fontSize: 15,
                        fontWeight: FontWeight.w700,
                        color: VdCores.textoEscuro,
                      ),
                    ),
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: <Widget>[
                        Text(
                          'ID ${cliente.idRemoto}',
                          style: const TextStyle(
                            fontFamily: VdTipografia.familiaFonte,
                            fontSize: 13,
                            color: VdCores.textoSecundario,
                            fontFeatures: VdTipografia.algarismosTabulares,
                          ),
                        ),
                        IconButton(
                          tooltip: 'Copiar ID',
                          icon: const Icon(Icons.content_copy, size: 16),
                          onPressed: onCopiarId,
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              Text(
                cliente.conectado
                    ? vdFormatarDuracaoCm(cliente.duracao)
                    : 'Aguardando aceite',
                style: const TextStyle(
                  fontFamily: VdTipografia.familiaFonte,
                  fontSize: 13,
                  fontWeight: FontWeight.w600,
                  color: VdCores.textoEscuro,
                  fontFeatures: VdTipografia.algarismosTabulares,
                ),
              ),
            ],
          ),
          const SizedBox(height: VdEspacamentos.m),
          Wrap(
            spacing: VdEspacamentos.g,
            runSpacing: VdEspacamentos.p,
            children: <Widget>[
              for (final VdPermissaoDef p in visiveis)
                SizedBox(
                  width: 220,
                  child: VdSwitch(
                    value: cliente.permissoes[p.id] ?? false,
                    onChanged: editavel && onAlternarPermissao != null
                        ? (bool v) => onAlternarPermissao!(p.id, v)
                        : null,
                    label: p.rotulo,
                  ),
                ),
            ],
          ),
          if (cliente.chamada != VdEstadoChamadaCm.nenhuma) ...<Widget>[
            const SizedBox(height: VdEspacamentos.m),
            Row(
              children: <Widget>[
                const Icon(Icons.call, size: 18, color: VdCores.destaque),
                const SizedBox(width: VdEspacamentos.p),
                Expanded(
                  child: Text(
                    cliente.chamada == VdEstadoChamadaCm.chegando
                        ? 'Chamada de voz chegando'
                        : 'Chamada de voz em andamento',
                    style: const TextStyle(
                      fontFamily: VdTipografia.familiaFonte,
                      fontSize: 13,
                      fontWeight: FontWeight.w600,
                      color: VdCores.textoEscuro,
                    ),
                  ),
                ),
                if (cliente.chamada == VdEstadoChamadaCm.chegando) ...<Widget>[
                  VdBotaoPrimario(
                    label: 'Aceitar chamada',
                    onPressed: onAceitarChamada,
                  ),
                  const SizedBox(width: VdEspacamentos.p),
                  VdBotaoSecundario(
                    label: 'Recusar chamada',
                    onPressed: onRecusarChamada,
                  ),
                ] else
                  VdBotaoSecundario(
                    label: 'Encerrar chamada',
                    onPressed: onEncerrarChamada,
                  ),
              ],
            ),
          ],
          const SizedBox(height: VdEspacamentos.g),
          if (!cliente.conectado)
            Row(
              mainAxisAlignment: MainAxisAlignment.end,
              children: <Widget>[
                VdBotaoSecundario(label: 'Cancelar', onPressed: onCancelar),
                const SizedBox(width: VdEspacamentos.p),
                VdBotaoPrimario(
                  label: vdRotuloAceite(cliente),
                  onPressed: onAceitar,
                ),
              ],
            )
          else
            Row(
              mainAxisAlignment: MainAxisAlignment.end,
              children: <Widget>[
                VdBotaoSecundario(
                  label: cliente.naoLidasChat > 0
                      ? 'Chat (${cliente.naoLidasChat})'
                      : 'Chat',
                  onPressed: onAbrirChat,
                ),
                if (cliente.podeElevar && !cliente.elevado) ...<Widget>[
                  const SizedBox(width: VdEspacamentos.p),
                  VdBotaoSecundario(label: 'Elevar', onPressed: onElevar),
                ],
                const SizedBox(width: VdEspacamentos.p),
                VdBotaoPrimario(
                  label: 'Desconectar',
                  onPressed: onDesconectar,
                ),
              ],
            ),
        ],
      ),
    );
  }
}

/// Janela do CM: lista de clientes, ou o estado vazio com o
/// próprio ID e o estado do serviço. Cliente desconectado sai da
/// lista porque quem chama só passa os clientes atuais.
class VdJanelaCm extends StatelessWidget {
  final List<VdClienteCm> clientes;
  final String meuId;
  final VdEstadoServicoCm estadoServico;
  final VoidCallback? onCopiarMeuId;
  final Widget Function(VdClienteCm cliente)? painelBuilder;

  const VdJanelaCm({
    super.key,
    required this.clientes,
    required this.meuId,
    required this.estadoServico,
    this.onCopiarMeuId,
    this.painelBuilder,
  });

  @override
  Widget build(BuildContext context) {
    if (clientes.isEmpty) {
      return VdCard(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: <Widget>[
            Row(
              mainAxisSize: MainAxisSize.min,
              children: <Widget>[
                Text(
                  'Seu ID: $meuId',
                  style: const TextStyle(
                    fontFamily: VdTipografia.familiaFonte,
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                    color: VdCores.textoEscuro,
                    fontFeatures: VdTipografia.algarismosTabulares,
                  ),
                ),
                IconButton(
                  tooltip: 'Copiar ID',
                  icon: const Icon(Icons.content_copy, size: 16),
                  onPressed: onCopiarMeuId,
                ),
              ],
            ),
            const SizedBox(height: VdEspacamentos.p),
            Text(
              estadoServico.rotulo,
              style: const TextStyle(
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 13,
                color: VdCores.textoSecundario,
              ),
            ),
            const SizedBox(height: VdEspacamentos.p),
            const Text(
              'Nenhum cliente conectado agora. Quem pedir acesso '
              'aparece aqui pra você aceitar.',
              style: TextStyle(
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 13,
                color: VdCores.textoSecundario,
              ),
            ),
          ],
        ),
      );
    }
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      mainAxisSize: MainAxisSize.min,
      children: <Widget>[
        for (int i = 0; i < clientes.length; i++) ...<Widget>[
          if (i > 0) const SizedBox(height: VdEspacamentos.g),
          painelBuilder?.call(clientes[i]) ??
              VdPainelClienteCm(cliente: clientes[i]),
        ],
      ],
    );
  }
}
