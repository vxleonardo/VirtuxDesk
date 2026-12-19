import 'package:flutter/material.dart';

import 'vd_componentes.dart';
import 'vd_sidebar.dart';
import 'vd_tokens.dart';

/// Home desktop recriada (ESPEC-05, passo 3 da interface, §3.1).
///
/// Junta os cartões da tela inicial: Nova conexão em petróleo com
/// campo de ID remoto e menu de tipos, Seu dispositivo com ID e
/// senha temporária, a seção de recentes com busca e alternância
/// lista/tabela, os cartões de atalho do rodapé e o banner de
/// instalação. No modo somente entrada a home é só o cartão do
/// próprio dispositivo, centrado, sem os demais cartões.
///
/// Código novo, escrito a partir da especificação. Nenhuma função,
/// opção ou chamada do produto atual é alterada por este arquivo:
/// ele é a home da recriação, ainda não ligada às telas reais.
/// Quem chama fornece os dados e recebe os gestos por callbacks.

/// Tipo de conexão que o botão de seta do cartão Nova conexão abre.
enum VdTipoConexao { controle, arquivos, camera, terminal, tunel }

extension VdTipoConexaoLabel on VdTipoConexao {
  String get label => switch (this) {
        VdTipoConexao.controle => 'Controle remoto',
        VdTipoConexao.arquivos => 'Transferir arquivos',
        VdTipoConexao.camera => 'Visualizar câmera',
        VdTipoConexao.terminal => 'Terminal',
        VdTipoConexao.tunel => 'Tunelamento TCP',
      };
}

/// Um aparelho na lista de recentes da home.
class VdAparelhoRecente {
  final String id;
  final String nome;
  final String sistema;
  final bool online;

  const VdAparelhoRecente({
    required this.id,
    required this.nome,
    required this.sistema,
    required this.online,
  });
}

/// ID remoto digitado sem os espaços de agrupamento da exibição.
String vdLimparIdRemoto(String texto) => texto.replaceAll(RegExp(r'\s+'), '');

/// ID remoto pronto pra conectar: só dígitos, de 6 a 12 deles.
/// A validação é a da fronteira da home; ID desconhecido quem
/// responde é o servidor, não esta tela.
bool vdIdRemotoValido(String texto) {
  final String limpo = vdLimparIdRemoto(texto);
  if (limpo.length < 6 || limpo.length > 12) return false;
  return RegExp(r'^\d+$').hasMatch(limpo);
}

/// ID agrupado de 3 em 3 pra leitura, com algarismos tabulares
/// onde ele for exibido. Texto que não é só dígito volta como veio.
String vdFormatarIdExibicao(String id) {
  final String limpo = vdLimparIdRemoto(id);
  if (limpo.isEmpty || !RegExp(r'^\d+$').hasMatch(limpo)) return id;
  final StringBuffer out = StringBuffer();
  for (int i = 0; i < limpo.length; i++) {
    if (i > 0 && (limpo.length - i) % 3 == 0) out.write(' ');
    out.write(limpo[i]);
  }
  return out.toString();
}

/// Recentes que casam com a busca: nome, ID limpo ou sistema,
/// sem diferenciar caixa nem os espaços de agrupamento do ID.
/// Busca vazia devolve a lista inteira, na ordem recebida.
List<VdAparelhoRecente> vdFiltrarRecentes(
  List<VdAparelhoRecente> recentes,
  String busca,
) {
  final String q = busca.trim().toLowerCase();
  if (q.isEmpty) return List<VdAparelhoRecente>.of(recentes);
  final String qId = vdLimparIdRemoto(q);
  return recentes.where((VdAparelhoRecente a) {
    return a.nome.toLowerCase().contains(q) ||
        a.sistema.toLowerCase().contains(q) ||
        (qId.isNotEmpty && vdLimparIdRemoto(a.id).contains(qId));
  }).toList();
}

/// Cartão Nova conexão, em petróleo: campo de ID remoto com
/// sugestões do histórico, botão Conectar (só com ID válido) e a
/// seta que abre o menu de tipos de conexão.
class VdNovaConexaoCard extends StatelessWidget {
  final TextEditingController controller;
  final List<String> sugestoes;
  final ValueChanged<VdTipoConexao> onConectarTipo;
  final bool solicitarAprovacaoVisivel;

  const VdNovaConexaoCard({
    super.key,
    required this.controller,
    required this.onConectarTipo,
    this.sugestoes = const <String>[],
    this.solicitarAprovacaoVisivel = false,
  });

  void _conectar() {
    if (vdIdRemotoValido(controller.text)) {
      onConectarTipo(VdTipoConexao.controle);
    }
  }

  @override
  Widget build(BuildContext context) {
    return VdCard(
      dark: true,
      color: VdColors.petrol,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              const Expanded(
                child: Text(
                  'Nova conexão',
                  style: TextStyle(
                    fontFamily: VdType.fontFamily,
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: VdColors.textOnDark,
                  ),
                ),
              ),
              Tooltip(
                waitDuration: VdDurations.tooltipWait,
                message: 'Digite o ID do outro aparelho e toque em Conectar.',
                child: const Icon(
                  Icons.help_outline,
                  size: 18,
                  color: VdColors.textOnDark,
                ),
              ),
            ],
          ),
          const SizedBox(height: VdSpacing.md),
          ValueListenableBuilder<TextEditingValue>(
            valueListenable: controller,
            builder: (BuildContext context, TextEditingValue v, Widget? _) {
              final bool valido = vdIdRemotoValido(v.text);
              return Row(
                children: <Widget>[
                  Expanded(
                    child: TextField(
                      controller: controller,
                      keyboardType: TextInputType.number,
                      style: const TextStyle(
                        fontFamily: VdType.fontFamily,
                        fontSize: 15,
                        fontWeight: FontWeight.w700,
                        color: VdColors.textDark,
                        fontFeatures: VdType.tabularFigures,
                      ),
                      decoration: const InputDecoration(
                        hintText: 'ID do outro aparelho',
                        filled: true,
                        fillColor: VdColors.surface,
                        border: OutlineInputBorder(
                          borderRadius: VdRadius.fieldAll,
                          borderSide: BorderSide.none,
                        ),
                      ),
                      onSubmitted: (_) => _conectar(),
                    ),
                  ),
                  const SizedBox(width: VdSpacing.sm),
                  VdPrimaryButton(
                    label: 'Conectar',
                    onPressed: valido ? _conectar : null,
                  ),
                  const SizedBox(width: VdSpacing.xs),
                  PopupMenuButton<VdTipoConexao>(
                    tooltip: 'Outros tipos de conexão',
                    enabled: valido,
                    onSelected: onConectarTipo,
                    itemBuilder: (BuildContext context) =>
                        <PopupMenuEntry<VdTipoConexao>>[
                      for (final VdTipoConexao t in VdTipoConexao.values)
                        PopupMenuItem<VdTipoConexao>(value: t, child: Text(t.label)),
                    ],
                    child: const Icon(
                      Icons.arrow_drop_down,
                      color: VdColors.textOnDark,
                    ),
                  ),
                ],
              );
            },
          ),
          if (sugestoes.isNotEmpty) ...<Widget>[
            const SizedBox(height: VdSpacing.sm),
            Wrap(
              spacing: VdSpacing.sm,
              children: <Widget>[
                for (final String s in sugestoes.take(5))
                  ActionChip(
                    label: Text(vdFormatarIdExibicao(s)),
                    onPressed: () => controller.text = s,
                  ),
              ],
            ),
          ],
          if (solicitarAprovacaoVisivel)
            const Padding(
              padding: EdgeInsets.only(top: VdSpacing.sm),
              child: Text(
                'Também dá pra solicitar aprovação pelo menu da seta.',
                style: TextStyle(
                  fontFamily: VdType.fontFamily,
                  fontSize: 12.5,
                  color: VdColors.textOnDark,
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// Cartão Seu dispositivo: ID próprio com copiar, senha temporária
/// com olho, atualizar e atalho pra Segurança, e o aviso com ação
/// de iniciar quando o serviço está parado.
class VdSeuDispositivoCard extends StatelessWidget {
  final String idProprio;
  final String senhaTemporaria;
  final bool senhaVisivel;
  final bool mostrarSenhaTemporaria;
  final VdServiceStatus status;
  final VoidCallback onCopiarId;
  final VoidCallback onAlternarSenhaVisivel;
  final VoidCallback onAtualizarSenha;
  final VoidCallback onEditarSenha;
  final VoidCallback? onIniciarServico;

  const VdSeuDispositivoCard({
    super.key,
    required this.idProprio,
    required this.senhaTemporaria,
    required this.senhaVisivel,
    required this.onCopiarId,
    required this.onAlternarSenhaVisivel,
    required this.onAtualizarSenha,
    required this.onEditarSenha,
    this.mostrarSenhaTemporaria = true,
    this.status = VdServiceStatus.ready,
    this.onIniciarServico,
  });

  @override
  Widget build(BuildContext context) {
    final bool parado = status == VdServiceStatus.notReady;
    return VdCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          const Text(
            'Seu dispositivo',
            style: TextStyle(
              fontFamily: VdType.fontFamily,
              fontSize: 16,
              fontWeight: FontWeight.w800,
              color: VdColors.textDark,
            ),
          ),
          const SizedBox(height: VdSpacing.md),
          Row(
            children: <Widget>[
              Expanded(
                child: Text(
                  vdFormatarIdExibicao(idProprio),
                  style: const TextStyle(
                    fontFamily: VdType.fontFamily,
                    fontSize: 20,
                    fontWeight: FontWeight.w800,
                    color: VdColors.textDark,
                    fontFeatures: VdType.tabularFigures,
                  ),
                ),
              ),
              IconButton(
                tooltip: 'Copiar',
                onPressed: onCopiarId,
                icon: const Icon(Icons.content_copy, size: 18),
              ),
            ],
          ),
          if (mostrarSenhaTemporaria) ...<Widget>[
            const SizedBox(height: VdSpacing.sm),
            Row(
              children: <Widget>[
                Expanded(
                  child: Text(
                    senhaVisivel ? senhaTemporaria : '••••••••',
                    style: const TextStyle(
                      fontFamily: VdType.fontFamily,
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                      color: VdColors.textDark,
                      fontFeatures: VdType.tabularFigures,
                    ),
                  ),
                ),
                IconButton(
                  tooltip: senhaVisivel ? 'Ocultar senha' : 'Mostrar senha',
                  onPressed: onAlternarSenhaVisivel,
                  icon: Icon(
                    senhaVisivel ? Icons.visibility_off : Icons.visibility,
                    size: 18,
                  ),
                ),
                IconButton(
                  tooltip: 'Gerar outra senha',
                  onPressed: onAtualizarSenha,
                  icon: const Icon(Icons.refresh, size: 18),
                ),
                IconButton(
                  tooltip: 'Definir senha permanente',
                  onPressed: onEditarSenha,
                  icon: const Icon(Icons.edit, size: 18),
                ),
              ],
            ),
          ],
          if (parado) ...<Widget>[
            const SizedBox(height: VdSpacing.md),
            Container(
              padding: const EdgeInsets.all(VdSpacing.md),
              decoration: const BoxDecoration(
                color: VdColors.bannerBg,
                borderRadius: VdRadius.fieldAll,
              ),
              child: Row(
                children: <Widget>[
                  const Expanded(
                    child: Text(
                      'O serviço está parado. Este aparelho não recebe conexões.',
                      style: TextStyle(
                        fontFamily: VdType.fontFamily,
                        fontSize: 13,
                        fontWeight: FontWeight.w600,
                        color: VdColors.textDark,
                      ),
                    ),
                  ),
                  if (onIniciarServico != null)
                    VdSecondaryButton(
                      label: 'Iniciar',
                      onPressed: onIniciarServico,
                    ),
                ],
              ),
            ),
          ],
        ],
      ),
    );
  }
}

/// Seção de recentes: busca, alternância lista/tabela, estado
/// vazio e os aparelhos. Toque conecta; o menu de três pontos é
/// do chamador (menu contextual do passo seguinte da home).
class VdRecentesSection extends StatelessWidget {
  final List<VdAparelhoRecente> recentes;
  final String busca;
  final ValueChanged<String> onBusca;
  final bool tabela;
  final ValueChanged<bool> onAlternarTabela;
  final ValueChanged<VdAparelhoRecente> onConectar;
  final ValueChanged<VdAparelhoRecente>? onMenu;

  const VdRecentesSection({
    super.key,
    required this.recentes,
    required this.busca,
    required this.onBusca,
    required this.tabela,
    required this.onAlternarTabela,
    required this.onConectar,
    this.onMenu,
  });

  @override
  Widget build(BuildContext context) {
    final List<VdAparelhoRecente> visiveis = vdFiltrarRecentes(recentes, busca);
    return VdCard(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          Row(
            children: <Widget>[
              const Expanded(
                child: Text(
                  'Recentes',
                  style: TextStyle(
                    fontFamily: VdType.fontFamily,
                    fontSize: 16,
                    fontWeight: FontWeight.w800,
                    color: VdColors.textDark,
                  ),
                ),
              ),
              IconButton(
                tooltip: tabela ? 'Ver como lista' : 'Ver como tabela',
                onPressed: () => onAlternarTabela(!tabela),
                icon: Icon(tabela ? Icons.view_list : Icons.grid_view, size: 19),
              ),
            ],
          ),
          const SizedBox(height: VdSpacing.sm),
          TextField(
            onChanged: onBusca,
            decoration: const InputDecoration(
              hintText: 'Buscar aparelho',
              prefixIcon: Icon(Icons.search, size: 19),
              border: OutlineInputBorder(borderRadius: VdRadius.fieldAll),
            ),
          ),
          const SizedBox(height: VdSpacing.sm),
          if (visiveis.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: VdSpacing.xl),
              child: Center(
                child: Text(
                  'Nenhum aparelho por aqui ainda.',
                  style: TextStyle(
                    fontFamily: VdType.fontFamily,
                    fontSize: 13.5,
                    fontWeight: FontWeight.w600,
                    color: VdColors.textSecondary,
                  ),
                ),
              ),
            )
          else
            for (final VdAparelhoRecente a in visiveis)
              InkWell(
                onTap: () => onConectar(a),
                borderRadius: VdRadius.fieldAll,
                child: Padding(
                  padding: const EdgeInsets.symmetric(
                    horizontal: VdSpacing.sm,
                    vertical: VdSpacing.sm,
                  ),
                  child: Row(
                    children: <Widget>[
                      Container(
                        width: 8,
                        height: 8,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          color: a.online ? VdColors.lime : VdColors.border,
                        ),
                      ),
                      const SizedBox(width: VdSpacing.sm),
                      Expanded(
                        child: Text(
                          tabela
                              ? '${a.nome}  ·  ${vdFormatarIdExibicao(a.id)}  ·  ${a.sistema}'
                              : a.nome,
                          style: const TextStyle(
                            fontFamily: VdType.fontFamily,
                            fontSize: 14,
                            fontWeight: FontWeight.w600,
                            color: VdColors.textDark,
                            fontFeatures: VdType.tabularFigures,
                          ),
                        ),
                      ),
                      Text(
                        a.online ? 'Online' : 'Offline',
                        style: const TextStyle(
                          fontFamily: VdType.fontFamily,
                          fontSize: 12.5,
                          fontWeight: FontWeight.w600,
                          color: VdColors.textSecondary,
                        ),
                      ),
                      if (onMenu != null)
                        IconButton(
                          tooltip: 'Mais ações',
                          onPressed: () => onMenu!(a),
                          icon: const Icon(Icons.more_vert, size: 18),
                        ),
                    ],
                  ),
                ),
              ),
        ],
      ),
    );
  }
}

/// Banner bege de instalação, só no Windows sem instalação.
class VdBannerInstalacao extends StatelessWidget {
  final VoidCallback onInstalar;
  const VdBannerInstalacao({super.key, required this.onInstalar});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(VdSpacing.lg),
      decoration: const BoxDecoration(
        color: VdColors.bannerBg,
        borderRadius: VdRadius.cardAll,
      ),
      child: Row(
        children: <Widget>[
          const Expanded(
            child: Text(
              'Instale o Virtux Desk pra receber conexões com o computador bloqueado.',
              style: TextStyle(
                fontFamily: VdType.fontFamily,
                fontSize: 13.5,
                fontWeight: FontWeight.w600,
                color: VdColors.textDark,
              ),
            ),
          ),
          VdPrimaryButton(label: 'Instalar', onPressed: onInstalar),
        ],
      ),
    );
  }
}

/// Cartão de ajuda contextual: aparece quando falta algo no
/// sistema (serviço, permissão, aviso de plataforma), cada um com
/// texto próprio e uma ação.
class VdCartaoAjuda extends StatelessWidget {
  final String texto;
  final String rotuloAcao;
  final VoidCallback onAcao;
  const VdCartaoAjuda({
    super.key,
    required this.texto,
    required this.rotuloAcao,
    required this.onAcao,
  });

  @override
  Widget build(BuildContext context) {
    return VdCard(
      child: Row(
        children: <Widget>[
          const Icon(Icons.warning_amber, size: 20, color: VdColors.warn),
          const SizedBox(width: VdSpacing.md),
          Expanded(
            child: Text(
              texto,
              style: const TextStyle(
                fontFamily: VdType.fontFamily,
                fontSize: 13.5,
                fontWeight: FontWeight.w600,
                color: VdColors.textDark,
              ),
            ),
          ),
          VdSecondaryButton(label: rotuloAcao, onPressed: onAcao),
        ],
      ),
    );
  }
}

/// Home completa: empilha os cartões na ordem da especificação.
/// No modo somente entrada, devolve só o cartão do próprio
/// dispositivo, pra moldura centrar.
class VdHome extends StatelessWidget {
  final bool incomingOnly;
  final Widget novaConexao;
  final Widget seuDispositivo;
  final Widget? recentes;
  final List<Widget> ajudas;
  final List<Widget> atalhos;
  final Widget? bannerInstalacao;

  const VdHome({
    super.key,
    required this.novaConexao,
    required this.seuDispositivo,
    this.incomingOnly = false,
    this.recentes,
    this.ajudas = const <Widget>[],
    this.atalhos = const <Widget>[],
    this.bannerInstalacao,
  });

  @override
  Widget build(BuildContext context) {
    if (incomingOnly) return seuDispositivo;
    return SingleChildScrollView(
      padding: const EdgeInsets.all(VdSpacing.xl),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          for (final Widget a in ajudas) ...<Widget>[
            a,
            const SizedBox(height: VdSpacing.lg),
          ],
          novaConexao,
          const SizedBox(height: VdSpacing.lg),
          seuDispositivo,
          if (recentes != null) ...<Widget>[
            const SizedBox(height: VdSpacing.lg),
            recentes!,
          ],
          if (atalhos.isNotEmpty) ...<Widget>[
            const SizedBox(height: VdSpacing.lg),
            Wrap(spacing: VdSpacing.lg, runSpacing: VdSpacing.lg, children: atalhos),
          ],
          if (bannerInstalacao != null) ...<Widget>[
            const SizedBox(height: VdSpacing.lg),
            bannerInstalacao!,
          ],
        ],
      ),
    );
  }
}
