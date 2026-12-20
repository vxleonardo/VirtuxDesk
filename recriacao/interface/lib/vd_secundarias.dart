import 'package:flutter/material.dart';

import 'vd_tokens.dart';

/// Janelas secundárias recriadas (ESPEC-05, passo 9, §3.12 e §3.13).
///
/// Transferência de arquivos em janela própria com abas: dois
/// painéis lado a lado, local à esquerda e remoto à direita, cada
/// um com barra de ferramentas, trilha de pastas, campo de caminho
/// e lista ordenável com seleção múltipla. A fila mostra progresso
/// por arquivo, velocidade e os estados de erro sem esconder nada.
///
/// Câmera, terminal e tunelamento também são janelas próprias com
/// abas: a câmera usa a mesma moldura de sessão, o terminal guarda
/// várias abas por sessão e o túnel nasce de um formulário simples
/// (porta local, destino e porta remota) com a lista de ativos.
/// A página de atalhos é só consulta.
///
/// Código novo, escrito a partir da especificação. Nenhuma função,
/// opção ou chamada do produto atual é alterada por este arquivo:
/// quem chama fornece os dados reais e recebe cada ação por
/// callback.

// ---------------------------------------------------------------------------
// Transferência de arquivos
// ---------------------------------------------------------------------------

/// Lado de um painel de arquivos.
enum VdLadoArquivos { local, remoto }

/// Um item da lista de arquivos.
class VdEntradaArquivo {
  final String nome;
  final bool pasta;
  final int tamanhoBytes;
  final DateTime? modificadoEm;

  const VdEntradaArquivo({
    required this.nome,
    required this.pasta,
    this.tamanhoBytes = 0,
    this.modificadoEm,
  });
}

/// Coluna de ordenação da lista.
enum VdOrdenacaoArquivos { nome, tamanho, data }

/// Ordena as entradas: pastas primeiro, depois pela coluna pedida.
/// Na data, item sem data vai pro fim. Não altera a lista original.
List<VdEntradaArquivo> vdOrdenarEntradas(
  List<VdEntradaArquivo> entradas,
  VdOrdenacaoArquivos ordenacao, {
  bool crescente = true,
}) {
  final List<VdEntradaArquivo> copia = <VdEntradaArquivo>[...entradas];
  copia.sort((VdEntradaArquivo a, VdEntradaArquivo b) {
    if (a.pasta != b.pasta) {
      return a.pasta ? -1 : 1;
    }
    int resultado;
    switch (ordenacao) {
      case VdOrdenacaoArquivos.nome:
        resultado = a.nome.toLowerCase().compareTo(b.nome.toLowerCase());
        break;
      case VdOrdenacaoArquivos.tamanho:
        resultado = a.tamanhoBytes.compareTo(b.tamanhoBytes);
        break;
      case VdOrdenacaoArquivos.data:
        if (a.modificadoEm == null && b.modificadoEm == null) {
          resultado = 0;
        } else if (a.modificadoEm == null) {
          return 1;
        } else if (b.modificadoEm == null) {
          return -1;
        } else {
          resultado = a.modificadoEm!.compareTo(b.modificadoEm!);
        }
        break;
    }
    return crescente ? resultado : -resultado;
  });
  return copia;
}

/// Formata um tamanho em bytes de forma curta e legível.
String vdFormatarTamanho(int bytes) {
  if (bytes < 1024) {
    return '$bytes B';
  }
  const List<String> unidades = <String>['KB', 'MB', 'GB', 'TB'];
  double valor = bytes / 1024;
  int indice = 0;
  while (valor >= 1024 && indice < unidades.length - 1) {
    valor /= 1024;
    indice++;
  }
  final String texto =
      valor >= 100 ? valor.toStringAsFixed(0) : valor.toStringAsFixed(1);
  return '$texto ${unidades[indice]}';
}

/// Estado de um item da fila de transferências.
enum VdEstadoTransferencia { aguardando, transferindo, concluida, erro, cancelada }

/// Um arquivo na fila de transferências.
class VdItemTransferencia {
  final String id;
  final String nome;
  final VdLadoArquivos origem;
  final int totalBytes;
  final int enviadosBytes;
  final double velocidadeBps;
  final VdEstadoTransferencia estado;
  final String? erro;

  const VdItemTransferencia({
    required this.id,
    required this.nome,
    required this.origem,
    required this.totalBytes,
    this.enviadosBytes = 0,
    this.velocidadeBps = 0,
    this.estado = VdEstadoTransferencia.aguardando,
    this.erro,
  });

  /// Progresso de 0 a 1; arquivo vazio concluído vale 1.
  double get progresso {
    if (totalBytes <= 0) {
      return estado == VdEstadoTransferencia.concluida ? 1 : 0;
    }
    final double valor = enviadosBytes / totalBytes;
    if (valor < 0) {
      return 0;
    }
    if (valor > 1) {
      return 1;
    }
    return valor;
  }

  bool get ativa =>
      estado == VdEstadoTransferencia.aguardando ||
      estado == VdEstadoTransferencia.transferindo;
}

/// Remove da fila só os itens que já terminaram (concluída, erro
/// ou cancelada). Item ativo nunca sai no meio da transferência.
List<VdItemTransferencia> vdLimparFila(List<VdItemTransferencia> fila) {
  return fila
      .where((VdItemTransferencia item) => item.ativa)
      .toList(growable: false);
}

/// Painel de arquivos de um lado (local ou remoto).
class VdPainelArquivos extends StatelessWidget {
  final VdLadoArquivos lado;
  final List<String> trilha;
  final String caminhoTexto;
  final List<VdEntradaArquivo> entradas;
  final Set<String> selecionados;
  final ValueChanged<String>? aoAlternarSelecao;
  final VoidCallback? aoVoltar;
  final VoidCallback? aoPai;
  final VoidCallback? aoInicio;
  final VoidCallback? aoAtualizar;
  final VoidCallback? aoNovaPasta;
  final VoidCallback? aoEnviarOuReceber;
  final VoidCallback? aoBuscar;

  const VdPainelArquivos({
    super.key,
    required this.lado,
    required this.trilha,
    required this.caminhoTexto,
    required this.entradas,
    this.selecionados = const <String>{},
    this.aoAlternarSelecao,
    this.aoVoltar,
    this.aoPai,
    this.aoInicio,
    this.aoAtualizar,
    this.aoNovaPasta,
    this.aoEnviarOuReceber,
    this.aoBuscar,
  });

  @override
  Widget build(BuildContext context) {
    final bool escuro = Theme.of(context).brightness == Brightness.dark;
    final Color fundo = escuro ? VdCores.superficieEscura : VdCores.superficie;
    final Color texto = escuro ? VdCores.textoSobreEscuro : VdCores.textoEscuro;
    final bool local = lado == VdLadoArquivos.local;
    return Container(
      decoration: BoxDecoration(
        color: fundo,
        borderRadius: VdRaios.cartaoBordas,
        border: Border.all(
          color: escuro ? VdCores.petroleoClaro : VdCores.borda,
        ),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: <Widget>[
          Padding(
            padding: const EdgeInsets.all(VdEspacamentos.p),
            child: Row(
              children: <Widget>[
                IconButton(
                  onPressed: aoVoltar,
                  icon: const Icon(Icons.arrow_back, size: 18),
                  tooltip: 'Voltar',
                ),
                IconButton(
                  onPressed: aoPai,
                  icon: const Icon(Icons.arrow_upward, size: 18),
                  tooltip: 'Pasta acima',
                ),
                IconButton(
                  onPressed: aoInicio,
                  icon: const Icon(Icons.home_outlined, size: 18),
                  tooltip: 'Início',
                ),
                IconButton(
                  onPressed: aoAtualizar,
                  icon: const Icon(Icons.refresh, size: 18),
                  tooltip: 'Atualizar',
                ),
                IconButton(
                  onPressed: aoNovaPasta,
                  icon: const Icon(Icons.create_new_folder_outlined, size: 18),
                  tooltip: 'Nova pasta',
                ),
                IconButton(
                  onPressed: aoEnviarOuReceber,
                  icon: Icon(
                    local ? Icons.upload_outlined : Icons.download_outlined,
                    size: 18,
                  ),
                  tooltip: local ? 'Enviar' : 'Receber',
                ),
                const Spacer(),
                IconButton(
                  onPressed: aoBuscar,
                  icon: const Icon(Icons.search, size: 18),
                  tooltip: 'Buscar',
                ),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: VdEspacamentos.m),
            child: Text(
              trilha.isEmpty ? caminhoTexto : trilha.join(' / '),
              style: TextStyle(color: texto, fontSize: 12),
              overflow: TextOverflow.ellipsis,
            ),
          ),
          const Divider(height: 1),
          Expanded(
            child: entradas.isEmpty
                ? Center(
                    child: Text(
                      'Pasta vazia',
                      style: TextStyle(
                        color: escuro
                            ? VdCores.textoSobreEscuro
                            : VdCores.textoSecundario,
                        fontSize: 13,
                      ),
                    ),
                  )
                : ListView.builder(
                    itemCount: entradas.length,
                    itemBuilder: (BuildContext context, int indice) {
                      final VdEntradaArquivo entrada = entradas[indice];
                      final bool marcado = selecionados.contains(entrada.nome);
                      return ListTile(
                        dense: true,
                        selected: marcado,
                        selectedTileColor: VdCores.lima.withOpacity(0.14),
                        leading: Icon(
                          entrada.pasta
                              ? Icons.folder_outlined
                              : Icons.insert_drive_file_outlined,
                          size: 18,
                          color: texto,
                        ),
                        title: Text(
                          entrada.nome,
                          style: TextStyle(color: texto, fontSize: 13),
                          overflow: TextOverflow.ellipsis,
                        ),
                        trailing: Text(
                          entrada.pasta
                              ? ''
                              : vdFormatarTamanho(entrada.tamanhoBytes),
                          style: TextStyle(
                            color: texto,
                            fontSize: 12,
                            fontFeatures: VdTipografia.algarismosTabulares,
                          ),
                        ),
                        onTap: aoAlternarSelecao == null
                            ? null
                            : () => aoAlternarSelecao!(entrada.nome),
                      );
                    },
                  ),
          ),
        ],
      ),
    );
  }
}

/// Janela de transferência: dois painéis e a fila embaixo.
class VdJanelaArquivos extends StatelessWidget {
  final Widget painelLocal;
  final Widget painelRemoto;
  final List<VdItemTransferencia> fila;
  final ValueChanged<String>? aoCancelarItem;
  final VoidCallback? aoLimparFila;

  const VdJanelaArquivos({
    super.key,
    required this.painelLocal,
    required this.painelRemoto,
    this.fila = const <VdItemTransferencia>[],
    this.aoCancelarItem,
    this.aoLimparFila,
  });

  @override
  Widget build(BuildContext context) {
    final bool escuro = Theme.of(context).brightness == Brightness.dark;
    final Color texto = escuro ? VdCores.textoSobreEscuro : VdCores.textoEscuro;
    return Column(
      children: <Widget>[
        Expanded(
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: <Widget>[
              Expanded(child: painelLocal),
              const SizedBox(width: VdEspacamentos.m),
              Expanded(child: painelRemoto),
            ],
          ),
        ),
        if (fila.isNotEmpty) ...<Widget>[
          const SizedBox(height: VdEspacamentos.m),
          Row(
            children: <Widget>[
              Text(
                'Transferências',
                style: TextStyle(
                  color: texto,
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                ),
              ),
              const Spacer(),
              TextButton(
                onPressed: aoLimparFila,
                child: const Text('Limpar concluídas'),
              ),
            ],
          ),
          for (final VdItemTransferencia item in fila)
            Padding(
              padding: const EdgeInsets.only(bottom: VdEspacamentos.pp),
              child: Row(
                children: <Widget>[
                  Icon(
                    item.origem == VdLadoArquivos.local
                        ? Icons.upload_outlined
                        : Icons.download_outlined,
                    size: 16,
                    color: texto,
                  ),
                  const SizedBox(width: VdEspacamentos.p),
                  Expanded(
                    child: Text(
                      item.erro == null ? item.nome : '${item.nome} — ${item.erro}',
                      style: TextStyle(
                        color: item.erro == null ? texto : VdCores.erro,
                        fontSize: 12,
                      ),
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                  SizedBox(
                    width: 140,
                    child: LinearProgressIndicator(
                      value: item.progresso,
                      color: VdCores.lima,
                      backgroundColor:
                          escuro ? VdCores.petroleoClaro : VdCores.borda,
                    ),
                  ),
                  if (item.ativa)
                    IconButton(
                      onPressed: aoCancelarItem == null
                          ? null
                          : () => aoCancelarItem!(item.id),
                      icon: const Icon(Icons.close, size: 16),
                      tooltip: 'Cancelar',
                    ),
                ],
              ),
            ),
        ],
      ],
    );
  }
}

// ---------------------------------------------------------------------------
// Câmera, terminal, tunelamento e atalhos
// ---------------------------------------------------------------------------

/// Janela da câmera do outro lado, com girar e qualidade.
class VdJanelaCamera extends StatelessWidget {
  final Widget video;
  final VoidCallback? aoGirar;
  final VoidCallback? aoTrocarQualidade;

  const VdJanelaCamera({
    super.key,
    required this.video,
    this.aoGirar,
    this.aoTrocarQualidade,
  });

  @override
  Widget build(BuildContext context) {
    return Column(
      children: <Widget>[
        Row(
          mainAxisAlignment: MainAxisAlignment.end,
          children: <Widget>[
            IconButton(
              onPressed: aoGirar,
              icon: const Icon(Icons.screen_rotation_outlined, size: 19),
              tooltip: 'Girar',
            ),
            IconButton(
              onPressed: aoTrocarQualidade,
              icon: const Icon(Icons.high_quality_outlined, size: 19),
              tooltip: 'Qualidade',
            ),
          ],
        ),
        Expanded(
          child: Container(color: VdCores.petroleoProfundo, child: video),
        ),
      ],
    );
  }
}

/// Uma aba de terminal de uma sessão.
class VdAbaTerminal {
  final String id;
  final String titulo;
  final bool administrativo;

  const VdAbaTerminal({
    required this.id,
    required this.titulo,
    this.administrativo = false,
  });
}

/// Índice ativo depois de fechar uma aba de terminal: fecha a da
/// direita quando existe, senão a da esquerda; lista vazia dá -1.
int vdIndiceAposFecharTerminal(int fechado, int totalDepois) {
  if (totalDepois <= 0) {
    return -1;
  }
  if (fechado < totalDepois) {
    return fechado;
  }
  return totalDepois - 1;
}

/// Área de terminal com abas.
class VdJanelaTerminal extends StatelessWidget {
  final List<VdAbaTerminal> abas;
  final int ativa;
  final Widget corpo;
  final ValueChanged<int>? aoTrocarAba;
  final ValueChanged<int>? aoFecharAba;
  final VoidCallback? aoNovaAba;

  const VdJanelaTerminal({
    super.key,
    required this.abas,
    required this.ativa,
    required this.corpo,
    this.aoTrocarAba,
    this.aoFecharAba,
    this.aoNovaAba,
  });

  @override
  Widget build(BuildContext context) {
    final bool escuro = Theme.of(context).brightness == Brightness.dark;
    final Color texto = escuro ? VdCores.textoSobreEscuro : VdCores.textoEscuro;
    return Column(
      children: <Widget>[
        Row(
          children: <Widget>[
            for (int i = 0; i < abas.length; i++)
              Padding(
                padding: const EdgeInsets.only(right: VdEspacamentos.pp),
                child: ChoiceChip(
                  label: Text(
                    abas[i].administrativo
                        ? '${abas[i].titulo} (admin)'
                        : abas[i].titulo,
                    style: TextStyle(color: texto, fontSize: 12),
                  ),
                  selected: i == ativa,
                  selectedColor: VdCores.lima.withOpacity(0.25),
                  onSelected: aoTrocarAba == null
                      ? null
                      : (bool _) => aoTrocarAba!(i),
                ),
              ),
            IconButton(
              onPressed: aoNovaAba,
              icon: const Icon(Icons.add, size: 18),
              tooltip: 'Novo terminal',
            ),
          ],
        ),
        Expanded(
          child: Container(color: VdCores.petroleoProfundo, child: corpo),
        ),
      ],
    );
  }
}

/// Um túnel TCP ativo.
class VdTunelAtivo {
  final String id;
  final int portaLocal;
  final String destino;
  final int portaRemota;

  const VdTunelAtivo({
    required this.id,
    required this.portaLocal,
    required this.destino,
    required this.portaRemota,
  });

  String get rotulo => '$portaLocal → $destino:$portaRemota';
}

/// Valida o formulário de túnel. Devolve o erro em linguagem
/// simples, ou null quando está tudo certo.
String? vdValidarTunel({
  required String portaLocalTexto,
  required String destino,
  required String portaRemotaTexto,
}) {
  final int? portaLocal = int.tryParse(portaLocalTexto.trim());
  if (portaLocal == null || portaLocal < 1 || portaLocal > 65535) {
    return 'Informe uma porta local entre 1 e 65535.';
  }
  if (destino.trim().isEmpty) {
    return 'Informe o destino do túnel.';
  }
  final int? portaRemota = int.tryParse(portaRemotaTexto.trim());
  if (portaRemota == null || portaRemota < 1 || portaRemota > 65535) {
    return 'Informe uma porta remota entre 1 e 65535.';
  }
  return null;
}

/// Janela de tunelamento: formulário e lista de túneis ativos.
class VdJanelaTunel extends StatelessWidget {
  final List<VdTunelAtivo> tuneis;
  final String? erroFormulario;
  final Widget formulario;
  final ValueChanged<String>? aoRemoverTunel;

  const VdJanelaTunel({
    super.key,
    required this.formulario,
    this.tuneis = const <VdTunelAtivo>[],
    this.erroFormulario,
    this.aoRemoverTunel,
  });

  @override
  Widget build(BuildContext context) {
    final bool escuro = Theme.of(context).brightness == Brightness.dark;
    final Color texto = escuro ? VdCores.textoSobreEscuro : VdCores.textoEscuro;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: <Widget>[
        formulario,
        if (erroFormulario != null)
          Padding(
            padding: const EdgeInsets.only(top: VdEspacamentos.p),
            child: Text(
              erroFormulario!,
              style: const TextStyle(color: VdCores.erro, fontSize: 12),
            ),
          ),
        const SizedBox(height: VdEspacamentos.g),
        Text(
          'Túneis ativos',
          style: TextStyle(
            color: texto,
            fontSize: 13,
            fontWeight: FontWeight.w700,
          ),
        ),
        if (tuneis.isEmpty)
          Padding(
            padding: const EdgeInsets.only(top: VdEspacamentos.p),
            child: Text(
              'Nenhum túnel ativo',
              style: TextStyle(
                color: escuro ? VdCores.textoSobreEscuro : VdCores.textoSecundario,
                fontSize: 12,
              ),
            ),
          ),
        for (final VdTunelAtivo tunel in tuneis)
          ListTile(
            dense: true,
            title: Text(
              tunel.rotulo,
              style: TextStyle(
                color: texto,
                fontSize: 13,
                fontFeatures: VdTipografia.algarismosTabulares,
              ),
            ),
            trailing: IconButton(
              onPressed: aoRemoverTunel == null
                  ? null
                  : () => aoRemoverTunel!(tunel.id),
              icon: const Icon(Icons.close, size: 16),
              tooltip: 'Encerrar túnel',
            ),
          ),
      ],
    );
  }
}

/// Um atalho mostrado na página de consulta.
class VdAtalho {
  final String teclas;
  final String descricao;
  final String contexto;

  const VdAtalho({
    required this.teclas,
    required this.descricao,
    required this.contexto,
  });
}

/// Página de consulta de atalhos do app e das sessões.
class VdPaginaAtalhos extends StatelessWidget {
  final List<VdAtalho> atalhos;

  const VdPaginaAtalhos({super.key, required this.atalhos});

  @override
  Widget build(BuildContext context) {
    final bool escuro = Theme.of(context).brightness == Brightness.dark;
    final Color texto = escuro ? VdCores.textoSobreEscuro : VdCores.textoEscuro;
    return ListView.builder(
      itemCount: atalhos.length,
      itemBuilder: (BuildContext context, int indice) {
        final VdAtalho atalho = atalhos[indice];
        return ListTile(
          dense: true,
          title: Text(
            atalho.descricao,
            style: TextStyle(color: texto, fontSize: 13),
          ),
          subtitle: Text(
            atalho.contexto,
            style: TextStyle(
              color: escuro ? VdCores.textoSobreEscuro : VdCores.textoSecundario,
              fontSize: 12,
            ),
          ),
          trailing: Text(
            atalho.teclas,
            style: TextStyle(
              color: texto,
              fontSize: 12,
              fontWeight: FontWeight.w700,
              fontFeatures: VdTipografia.algarismosTabulares,
            ),
          ),
        );
      },
    );
  }
}
