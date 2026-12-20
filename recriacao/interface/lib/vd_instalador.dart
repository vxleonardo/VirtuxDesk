import 'package:flutter/material.dart';

import 'vd_tokens.dart';

/// Instalador do Windows recriado (ESPEC-05, passo 10, §3.14 e §6.5).
///
/// Janela própria no tema vd: título, caminho de instalação com
/// botão pra alterar, três opções marcáveis (atalho no menu
/// Iniciar, ícone na área de trabalho e impressora), texto do
/// acordo com link pro contrato de licença e os três caminhos de
/// saída: cancelar, aceitar e instalar ou executar sem instalar.
///
/// Sem instalar, o app roda em modo portátil com funções
/// reduzidas: sem serviço, sem elevação e sem impressora. O nome
/// interno de instalação é VirtuxDesk, sem espaço; o nome de
/// exibição é Virtux Desk.
///
/// Código novo, escrito a partir da especificação. Nenhuma função,
/// opção ou chamada do produto atual é alterada por este arquivo:
/// quem chama fornece o estado real e recebe cada ação por
/// callback.

// ---------------------------------------------------------------------------
// Regras puras
// ---------------------------------------------------------------------------

/// Nome interno de instalação, sem espaço.
const String vdNomeInternoInstalacao = 'VirtuxDesk';

/// Nome de exibição do produto.
const String vdNomeExibicao = 'Virtux Desk';

/// Estado da janela do instalador.
enum VdEstadoInstalador { escolhendo, instalando, concluido, portatil }

/// Opções marcáveis do instalador.
class VdOpcoesInstalacao {
  final bool atalhoMenuIniciar;
  final bool iconeAreaTrabalho;
  final bool instalarImpressora;

  const VdOpcoesInstalacao({
    this.atalhoMenuIniciar = true,
    this.iconeAreaTrabalho = true,
    this.instalarImpressora = false,
  });

  VdOpcoesInstalacao copiar({
    bool? atalhoMenuIniciar,
    bool? iconeAreaTrabalho,
    bool? instalarImpressora,
  }) {
    return VdOpcoesInstalacao(
      atalhoMenuIniciar: atalhoMenuIniciar ?? this.atalhoMenuIniciar,
      iconeAreaTrabalho: iconeAreaTrabalho ?? this.iconeAreaTrabalho,
      instalarImpressora: instalarImpressora ?? this.instalarImpressora,
    );
  }
}

/// Monta o caminho padrão: pasta de programas + VirtuxDesk.
/// Barra final da base é removida pra não duplicar o separador.
String vdCaminhoPadraoInstalacao(String pastaProgramas) {
  String base = pastaProgramas.trim();
  while (base.endsWith('\\') || base.endsWith('/')) {
    base = base.substring(0, base.length - 1);
  }
  if (base.isEmpty) {
    return vdNomeInternoInstalacao;
  }
  return '$base\\$vdNomeInternoInstalacao';
}

/// Caminho válido pra instalar: texto não vazio depois de aparar.
bool vdCaminhoInstalacaoValido(String caminho) {
  return caminho.trim().length >= 3 && caminho.trim().contains('\\');
}

/// Pode instalar: caminho válido e estado ainda em escolha.
bool vdPodeInstalar(String caminho, VdEstadoInstalador estado) {
  return estado == VdEstadoInstalador.escolhendo &&
      vdCaminhoInstalacaoValido(caminho);
}

/// Funções que o modo portátil não tem, em linguagem simples.
List<String> vdFuncoesReduzidasPortatil() {
  return <String>[
    'Sem serviço em segundo plano',
    'Sem elevação de privilégios',
    'Sem impressora do Virtux Desk',
  ];
}

/// Progresso da instalação limitado entre 0 e 1.
double vdProgressoInstalacao(double bruto) {
  if (bruto.isNaN || bruto < 0) {
    return 0;
  }
  if (bruto > 1) {
    return 1;
  }
  return bruto;
}

/// Instalação concluída só com progresso cheio no estado certo.
bool vdInstalacaoConcluida(VdEstadoInstalador estado, double progresso) {
  return estado == VdEstadoInstalador.concluido &&
      vdProgressoInstalacao(progresso) >= 1;
}

// ---------------------------------------------------------------------------
// Janela do instalador
// ---------------------------------------------------------------------------

class VdJanelaInstalador extends StatelessWidget {
  final String caminho;
  final VdOpcoesInstalacao opcoes;
  final VdEstadoInstalador estado;
  final double progresso;
  final ValueChanged<String>? aoAlterarCaminho;
  final ValueChanged<VdOpcoesInstalacao>? aoMudarOpcoes;
  final VoidCallback? aoAbrirLicenca;
  final VoidCallback? aoCancelar;
  final VoidCallback? aoInstalar;
  final VoidCallback? aoExecutarSemInstalar;

  const VdJanelaInstalador({
    super.key,
    required this.caminho,
    this.opcoes = const VdOpcoesInstalacao(),
    this.estado = VdEstadoInstalador.escolhendo,
    this.progresso = 0,
    this.aoAlterarCaminho,
    this.aoMudarOpcoes,
    this.aoAbrirLicenca,
    this.aoCancelar,
    this.aoInstalar,
    this.aoExecutarSemInstalar,
  });

  bool get _editando => estado == VdEstadoInstalador.escolhendo;

  @override
  Widget build(BuildContext context) {
    final bool escuro = Theme.of(context).brightness == Brightness.dark;
    final Color fundo = escuro ? VdCores.superficieEscura : VdCores.superficie;
    final Color texto = escuro ? VdCores.textoSobreEscuro : VdCores.textoEscuro;
    final Color secundario =
        escuro ? VdCores.textoSobreEscuro.withOpacity(0.65) : VdCores.textoSecundario;
    return Container(
      decoration: BoxDecoration(
        color: fundo,
        borderRadius: VdRaios.dialogoBordas,
        border: Border.all(color: VdCores.borda),
      ),
      padding: const EdgeInsets.all(VdEspacamentos.gg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: <Widget>[
          Text('Instalação',
              style: TextStyle(
                  fontFamily: VdTipografia.familiaFonte,
                  fontSize: 20,
                  fontWeight: FontWeight.w700,
                  color: texto)),
          const SizedBox(height: VdEspacamentos.g),
          Text('Caminho de instalação',
              style: TextStyle(
                  fontFamily: VdTipografia.familiaFonte, fontSize: 13, color: secundario)),
          const SizedBox(height: VdEspacamentos.p),
          Row(
            children: <Widget>[
              Expanded(
                child: Text(caminho,
                    overflow: TextOverflow.ellipsis,
                    style: TextStyle(
                        fontFamily: VdTipografia.familiaFonte,
                        fontSize: 14,
                        color: texto)),
              ),
              const SizedBox(width: VdEspacamentos.m),
              OutlinedButton(
                onPressed: _editando
                    ? () => aoAlterarCaminho?.call(caminho)
                    : null,
                child: const Text('Alterar caminho'),
              ),
            ],
          ),
          const SizedBox(height: VdEspacamentos.g),
          CheckboxListTile(
            contentPadding: EdgeInsets.zero,
            controlAffinity: ListTileControlAffinity.leading,
            value: opcoes.atalhoMenuIniciar,
            onChanged: _editando
                ? (bool? v) => aoMudarOpcoes
                    ?.call(opcoes.copiar(atalhoMenuIniciar: v ?? false))
                : null,
            title: const Text('Criar atalhos no menu Iniciar'),
          ),
          CheckboxListTile(
            contentPadding: EdgeInsets.zero,
            controlAffinity: ListTileControlAffinity.leading,
            value: opcoes.iconeAreaTrabalho,
            onChanged: _editando
                ? (bool? v) => aoMudarOpcoes
                    ?.call(opcoes.copiar(iconeAreaTrabalho: v ?? false))
                : null,
            title: const Text('Criar ícone na área de trabalho'),
          ),
          CheckboxListTile(
            contentPadding: EdgeInsets.zero,
            controlAffinity: ListTileControlAffinity.leading,
            value: opcoes.instalarImpressora,
            onChanged: _editando
                ? (bool? v) => aoMudarOpcoes
                    ?.call(opcoes.copiar(instalarImpressora: v ?? false))
                : null,
            title: const Text('Instalar a impressora do Virtux Desk'),
          ),
          const SizedBox(height: VdEspacamentos.m),
          InkWell(
            onTap: aoAbrirLicenca,
            child: Text(
              'Ao instalar, você aceita o contrato de licença do usuário final.',
              style: TextStyle(
                  fontFamily: VdTipografia.familiaFonte,
                  fontSize: 12,
                  color: VdCores.destaque,
                  decoration: TextDecoration.underline),
            ),
          ),
          if (estado == VdEstadoInstalador.instalando) ...<Widget>[
            const SizedBox(height: VdEspacamentos.g),
            LinearProgressIndicator(value: vdProgressoInstalacao(progresso)),
            const SizedBox(height: VdEspacamentos.p),
            Text('Instalando...',
                style: TextStyle(
                    fontFamily: VdTipografia.familiaFonte,
                    fontSize: 13,
                    color: secundario)),
          ],
          if (estado == VdEstadoInstalador.concluido) ...<Widget>[
            const SizedBox(height: VdEspacamentos.g),
            Text('Instalação concluída.',
                style: TextStyle(
                    fontFamily: VdTipografia.familiaFonte,
                    fontSize: 14,
                    fontWeight: FontWeight.w600,
                    color: texto)),
          ],
          if (estado == VdEstadoInstalador.portatil) ...<Widget>[
            const SizedBox(height: VdEspacamentos.g),
            Text('Modo portátil: funções reduzidas.',
                style: TextStyle(
                    fontFamily: VdTipografia.familiaFonte,
                    fontSize: 13,
                    fontWeight: FontWeight.w600,
                    color: texto)),
            for (final String item in vdFuncoesReduzidasPortatil())
              Text(item,
                  style: TextStyle(
                      fontFamily: VdTipografia.familiaFonte,
                      fontSize: 12,
                      color: secundario)),
          ],
          const SizedBox(height: VdEspacamentos.gg),
          Row(
            mainAxisAlignment: MainAxisAlignment.end,
            children: <Widget>[
              TextButton(
                onPressed: aoExecutarSemInstalar,
                child: const Text('Executar sem instalar'),
              ),
              const SizedBox(width: VdEspacamentos.p),
              OutlinedButton(
                onPressed: aoCancelar,
                child: const Text('Cancelar'),
              ),
              const SizedBox(width: VdEspacamentos.p),
              ElevatedButton(
                style: ElevatedButton.styleFrom(
                  backgroundColor: VdCores.lima,
                  foregroundColor: VdCores.petroleoProfundo,
                ),
                onPressed: vdPodeInstalar(caminho, estado) ? aoInstalar : null,
                child: const Text('Aceitar e Instalar'),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
