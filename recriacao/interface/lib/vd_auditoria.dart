import 'package:flutter/material.dart';

import 'vd_componentes.dart';
import 'vd_tokens.dart';

/// Auditoria final da interface recriada (ESPEC-RECRIACAO-05 §7,
/// passo 12): tema escuro completo em todas as superfícies e
/// conferência tela a tela contra a especificação, incluindo os
/// estados vazios, de erro e de espera, que são parte de cada tela
/// e não enfeite. Código novo, escrito da especificação; nenhum
/// trecho do projeto original foi copiado pra cá.

// ---------------------------------------------------------------------------
// Regras puras
// ---------------------------------------------------------------------------

/// Superfícies que a auditoria final precisa cobrir, na ordem em
/// que a interface foi recriada (§7, passos 1 a 11).
enum VdSuperficieAuditoria {
  fundacao,
  moldura,
  home,
  dialogos,
  configuracoes,
  sessao,
  cm,
  chatGravacao,
  secundarias,
  instalador,
  mobile,
}

String vdRotuloSuperficie(VdSuperficieAuditoria superficie) {
  switch (superficie) {
    case VdSuperficieAuditoria.fundacao:
      return 'Fundação visual';
    case VdSuperficieAuditoria.moldura:
      return 'Moldura do app';
    case VdSuperficieAuditoria.home:
      return 'Início';
    case VdSuperficieAuditoria.dialogos:
      return 'Diálogos de conexão';
    case VdSuperficieAuditoria.configuracoes:
      return 'Configurações';
    case VdSuperficieAuditoria.sessao:
      return 'Janela de sessão';
    case VdSuperficieAuditoria.cm:
      return 'Gerenciador de conexões';
    case VdSuperficieAuditoria.chatGravacao:
      return 'Chat e gravação';
    case VdSuperficieAuditoria.secundarias:
      return 'Janelas secundárias';
    case VdSuperficieAuditoria.instalador:
      return 'Instalador';
    case VdSuperficieAuditoria.mobile:
      return 'Mobile';
  }
}

/// Estados que toda tela precisa mostrar bem (§7, passo 12): o
/// estado normal e os estados vazio, de erro e de espera.
enum VdEstadoTela { normal, vazio, erro, espera }

String vdRotuloEstadoTela(VdEstadoTela estado) {
  switch (estado) {
    case VdEstadoTela.normal:
      return 'Normal';
    case VdEstadoTela.vazio:
      return 'Vazio';
    case VdEstadoTela.erro:
      return 'Erro';
    case VdEstadoTela.espera:
      return 'Espera';
  }
}

/// Um item conferido da auditoria: uma superfície, num estado,
/// com o tema escuro conferido ou não.
class VdItemAuditoria {
  const VdItemAuditoria({
    required this.superficie,
    required this.estado,
    required this.conforme,
    required this.temaEscuroConferido,
    this.observacao = '',
  });

  final VdSuperficieAuditoria superficie;
  final VdEstadoTela estado;
  final bool conforme;
  final bool temaEscuroConferido;
  final String observacao;
}

/// Superfícies obrigatórias da auditoria, na ordem da §7.
List<VdSuperficieAuditoria> vdSuperficiesObrigatorias() =>
    VdSuperficieAuditoria.values;

/// Estados obrigatórios em cada superfície (§7, passo 12).
List<VdEstadoTela> vdEstadosObrigatorios() => VdEstadoTela.values;

/// Pendências da auditoria em linguagem simples: falta de item,
/// item não conforme, estado sem conferência e tema escuro sem
/// conferência viram uma linha cada, na ordem das superfícies.
List<String> vdPendenciasAuditoria(List<VdItemAuditoria> itens) {
  final pendencias = <String>[];
  for (final superficie in vdSuperficiesObrigatorias()) {
    final daSuperficie =
        itens.where((i) => i.superficie == superficie).toList();
    if (daSuperficie.isEmpty) {
      pendencias.add('${vdRotuloSuperficie(superficie)}: sem conferência');
      continue;
    }
    for (final estado in vdEstadosObrigatorios()) {
      final item = daSuperficie.where((i) => i.estado == estado);
      if (item.isEmpty) {
        pendencias.add(
            '${vdRotuloSuperficie(superficie)}: estado ${vdRotuloEstadoTela(estado)} sem conferência');
      } else if (!item.first.conforme) {
        pendencias.add(
            '${vdRotuloSuperficie(superficie)}: estado ${vdRotuloEstadoTela(estado)} não conforme');
      }
    }
    if (daSuperficie.any((i) => !i.temaEscuroConferido)) {
      pendencias
          .add('${vdRotuloSuperficie(superficie)}: tema escuro sem conferir');
    }
  }
  return pendencias;
}

/// A interface só está pronta pra entrega quando a auditoria não
/// tem pendência nenhuma (§7, passo 12).
bool vdProntaParaEntrega(List<VdItemAuditoria> itens) =>
    vdPendenciasAuditoria(itens).isEmpty;

/// Resumo curto da auditoria: quantos itens conferidos estão
/// conformes, de quantos itens no total.
String vdResumoAuditoria(List<VdItemAuditoria> itens) {
  if (itens.isEmpty) return 'Nenhum item conferido';
  final conformes = itens.where((i) => i.conforme).length;
  return '$conformes de ${itens.length} itens conformes';
}

/// Porcentagem de itens conformes, de 0 a 100, sem casa decimal.
int vdPorcentagemConforme(List<VdItemAuditoria> itens) {
  if (itens.isEmpty) return 0;
  final conformes = itens.where((i) => i.conforme).length;
  return (conformes * 100 / itens.length).round();
}

// ---------------------------------------------------------------------------
// Widgets
// ---------------------------------------------------------------------------

/// Selo de um estado de tela na lista da auditoria: cor e ícone
/// mudam com o estado, o texto vem da regra pura.
class VdSeloEstado extends StatelessWidget {
  const VdSeloEstado({super.key, required this.estado, required this.conforme});

  final VdEstadoTela estado;
  final bool conforme;

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final cor = !conforme
        ? VdCores.erro
        : dark
            ? VdCores.lima
            : VdCores.corId;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(conforme ? Icons.check_circle_outline : Icons.error_outline,
            size: 16, color: cor),
        const SizedBox(width: VdEspacamentos.pp),
        Text(vdRotuloEstadoTela(estado),
            style: TextStyle(
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: cor)),
      ],
    );
  }
}

/// Estado de uma tela quando não há conteúdo, quando algo falhou
/// ou enquanto espera: as três caras que a auditoria confere em
/// cada superfície (§7, passo 12). O estado normal não usa este
/// widget, mostra o conteúdo da própria tela.
class VdEstadoDeTela extends StatelessWidget {
  const VdEstadoDeTela({
    super.key,
    required this.estado,
    required this.mensagem,
    this.onTentarDeNovo,
  });

  final VdEstadoTela estado;
  final String mensagem;
  final VoidCallback? onTentarDeNovo;

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final corTexto = dark ? VdCores.textoSobreEscuro : VdCores.textoEscuro;
    final corSecundaria =
        dark ? VdCores.textoSobreEscuro.withOpacity(0.7) : VdCores.textoSecundario;
    Widget simbolo;
    switch (estado) {
      case VdEstadoTela.vazio:
        simbolo = Icon(Icons.inbox_outlined, size: 40, color: corSecundaria);
        break;
      case VdEstadoTela.erro:
        simbolo =
            const Icon(Icons.error_outline, size: 40, color: VdCores.erro);
        break;
      case VdEstadoTela.espera:
        simbolo = SizedBox(
          width: 32,
          height: 32,
          child: CircularProgressIndicator(
              strokeWidth: 3,
              color: dark ? VdCores.lima : VdCores.petroleo),
        );
        break;
      case VdEstadoTela.normal:
        simbolo = Icon(Icons.check_circle_outline,
            size: 40, color: dark ? VdCores.lima : VdCores.corId);
        break;
    }
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(VdEspacamentos.gg),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            simbolo,
            const SizedBox(height: VdEspacamentos.m),
            Text(mensagem,
                textAlign: TextAlign.center,
                style: TextStyle(
                    fontFamily: VdTipografia.familiaFonte,
                    fontSize: 14,
                    fontWeight: FontWeight.w500,
                    color: corTexto)),
            if (estado == VdEstadoTela.erro && onTentarDeNovo != null) ...[
              const SizedBox(height: VdEspacamentos.m),
              VdBotaoSecundario(
                  label: 'Tentar novamente', onPressed: onTentarDeNovo),
            ],
          ],
        ),
      ),
    );
  }
}

/// Linha de uma superfície na página da auditoria, com os selos
/// dos quatro estados e o aviso do tema escuro.
class VdLinhaAuditoria extends StatelessWidget {
  const VdLinhaAuditoria({super.key, required this.itensDaSuperficie});

  final List<VdItemAuditoria> itensDaSuperficie;

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final superficie = itensDaSuperficie.first.superficie;
    final escuroOk =
        itensDaSuperficie.every((i) => i.temaEscuroConferido);
    return VdCard(
      dark: dark,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(vdRotuloSuperficie(superficie),
                    style: TextStyle(
                        fontFamily: VdTipografia.familiaFonte,
                        fontSize: 14,
                        fontWeight: FontWeight.w700,
                        color:
                            dark ? VdCores.textoSobreEscuro : VdCores.textoEscuro)),
              ),
              Icon(Icons.dark_mode_outlined,
                  size: 16,
                  color: escuroOk
                      ? (dark ? VdCores.lima : VdCores.corId)
                      : VdCores.aviso),
              const SizedBox(width: VdEspacamentos.pp),
              Text(escuroOk ? 'Escuro conferido' : 'Escuro pendente',
                  style: TextStyle(
                      fontFamily: VdTipografia.familiaFonte,
                      fontSize: 12,
                      fontWeight: FontWeight.w600,
                      color: escuroOk
                          ? (dark ? VdCores.lima : VdCores.corId)
                          : VdCores.aviso)),
            ],
          ),
          const SizedBox(height: VdEspacamentos.p),
          Wrap(
            spacing: VdEspacamentos.m,
            runSpacing: VdEspacamentos.pp,
            children: [
              for (final item in itensDaSuperficie)
                VdSeloEstado(estado: item.estado, conforme: item.conforme),
            ],
          ),
        ],
      ),
    );
  }
}

/// Página da auditoria final: resumo no topo, uma linha por
/// superfície obrigatória e a lista de pendências em linguagem
/// simples. Sem itens, mostra o estado vazio pela própria regra.
class VdPaginaAuditoria extends StatelessWidget {
  const VdPaginaAuditoria({super.key, required this.itens});

  final List<VdItemAuditoria> itens;

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    if (itens.isEmpty) {
      return const VdEstadoDeTela(
          estado: VdEstadoTela.vazio,
          mensagem: 'Nenhuma conferência registrada ainda');
    }
    final pendencias = vdPendenciasAuditoria(itens);
    final corTexto = dark ? VdCores.textoSobreEscuro : VdCores.textoEscuro;
    return ListView(
      padding: const EdgeInsets.all(VdEspacamentos.g),
      children: [
        Text(vdResumoAuditoria(itens),
            style: TextStyle(
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 16,
                fontWeight: FontWeight.w800,
                color: corTexto)),
        const SizedBox(height: VdEspacamentos.pp),
        Text(
            vdProntaParaEntrega(itens)
                ? 'Auditoria completa, sem pendências'
                : '${pendencias.length} pendências pra fechar a auditoria',
            style: TextStyle(
                fontFamily: VdTipografia.familiaFonte,
                fontSize: 13,
                fontWeight: FontWeight.w500,
                color: dark
                    ? VdCores.textoSobreEscuro.withOpacity(0.7)
                    : VdCores.textoSecundario)),
        const SizedBox(height: VdEspacamentos.g),
        for (final superficie in vdSuperficiesObrigatorias()) ...[
          if (itens.any((i) => i.superficie == superficie)) ...[
            VdLinhaAuditoria(
                itensDaSuperficie:
                    itens.where((i) => i.superficie == superficie).toList()),
            const SizedBox(height: VdEspacamentos.m),
          ],
        ],
        if (pendencias.isNotEmpty) ...[
          const SizedBox(height: VdEspacamentos.p),
          for (final pendencia in pendencias)
            Padding(
              padding: const EdgeInsets.only(bottom: VdEspacamentos.pp),
              child: Text('• $pendencia',
                  style: TextStyle(
                      fontFamily: VdTipografia.familiaFonte,
                      fontSize: 13,
                      fontWeight: FontWeight.w500,
                      color: corTexto)),
            ),
        ],
      ],
    );
  }
}
