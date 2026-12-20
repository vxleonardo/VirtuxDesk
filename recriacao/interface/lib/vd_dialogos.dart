import 'package:flutter/material.dart';

import 'vd_componentes.dart';
import 'vd_tokens.dart';

/// Diálogos de conexão recriados (ESPEC-05, passo 4 da interface,
/// §3.2, §3.3 e §3.6).
///
/// Um construtor visual único pros diálogos de autenticação: modal
/// de senha com as variantes reais (só senha, login do sistema,
/// usuário e senha combinados e código de dois fatores), aviso de
/// senha incorreta, login de conta com provedores OIDC e código de
/// verificação, e a confirmação simples de sair.
///
/// Código novo, escrito a partir da especificação. Nenhuma função,
/// opção ou chamada do produto atual é alterada por este arquivo:
/// ele é a camada de diálogos da recriação, ainda não ligada às
/// telas reais. Quem chama fornece os dados, o estado inicial e
/// recebe o resultado por callbacks; nenhuma credencial é guardada
/// aqui e o login de conta mostra o estado real quando o servidor
/// não tem backend de contas.

/// Variante do modal de autenticação da conexão.
enum VdVarianteAutenticacao { somenteSenha, loginSistema, usuarioSenha, codigoDoisFatores }

extension VdVarianteAutenticacaoTitulo on VdVarianteAutenticacao {
  String get titulo => switch (this) {
        VdVarianteAutenticacao.somenteSenha => 'Senha necessária',
        VdVarianteAutenticacao.loginSistema => 'Entrar no sistema remoto',
        VdVarianteAutenticacao.usuarioSenha => 'Usuário e senha',
        VdVarianteAutenticacao.codigoDoisFatores => 'Código de verificação',
      };

  bool get usaSenha => this != VdVarianteAutenticacao.codigoDoisFatores;
  bool get usaUsuario =>
      this == VdVarianteAutenticacao.loginSistema ||
      this == VdVarianteAutenticacao.usuarioSenha;
}

/// Código de dois fatores pronto: exatamente 6 dígitos, sem espaços.
bool vdCodigoDoisFatoresValido(String texto) {
  final String limpo = texto.replaceAll(RegExp(r'\s+'), '');
  return RegExp(r'^\d{6}$').hasMatch(limpo);
}

/// O botão Conectar pode acender? Depende só da variante e do que
/// já foi digitado; quem confere a credencial é o outro lado.
bool vdPodeConectar({
  required VdVarianteAutenticacao variante,
  String usuario = '',
  String senha = '',
  String codigo = '',
}) {
  return switch (variante) {
    VdVarianteAutenticacao.somenteSenha => senha.isNotEmpty,
    VdVarianteAutenticacao.loginSistema =>
      usuario.trim().isNotEmpty && senha.isNotEmpty,
    VdVarianteAutenticacao.usuarioSenha =>
      usuario.trim().isNotEmpty && senha.isNotEmpty,
    VdVarianteAutenticacao.codigoDoisFatores =>
      vdCodigoDoisFatoresValido(codigo),
  };
}

/// Erro de campo do login de conta, em linguagem simples.
/// Devolve null quando o campo está ok.
String? vdErroCampoLogin(String rotulo, String valor) {
  if (valor.trim().isEmpty) return '$rotulo não pode ficar vazio';
  return null;
}

/// Provedor OIDC configurado pra tela de login.
class VdProvedorOidc {
  final String id;
  final String nome;
  const VdProvedorOidc({required this.id, required this.nome});
  String get rotuloBotao => 'Continuar com $nome';
}

/// Resultado entregue pelo modal de autenticação.
class VdCredencialConexao {
  final String usuario;
  final String senha;
  final String codigo;
  final bool lembrarSenha;
  final bool confiarDispositivo;
  const VdCredencialConexao({
    this.usuario = '',
    this.senha = '',
    this.codigo = '',
    this.lembrarSenha = false,
    this.confiarDispositivo = false,
  });
}

/// Casca única dos diálogos vd: raio 18, fundo e borda por tema,
/// largura contida e respiro interno do sistema.
class VdDialogoCasca extends StatelessWidget {
  final Widget child;
  final double largura;
  const VdDialogoCasca({super.key, required this.child, this.largura = 420});

  @override
  Widget build(BuildContext context) {
    final bool escuro = Theme.of(context).brightness == Brightness.dark;
    return Dialog(
      backgroundColor: escuro ? VdCores.superficieEscura : VdCores.superficie,
      shape: const RoundedRectangleBorder(borderRadius: VdRaios.dialogoBordas),
      child: Container(
        width: largura,
        padding: const EdgeInsets.all(VdEspacamentos.gg),
        decoration: BoxDecoration(
          borderRadius: VdRaios.dialogoBordas,
          border: Border.all(
            color: escuro ? VdCores.petroleoClaro : VdCores.borda,
          ),
        ),
        child: child,
      ),
    );
  }
}

Widget _cabecalho(BuildContext context, IconData icone, String titulo,
    String? nomeAparelho, String? idAparelho) {
  final ThemeData tema = Theme.of(context);
  return Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: <Widget>[
      Row(
        children: <Widget>[
          Icon(icone, size: 20, color: VdCores.lima),
          const SizedBox(width: VdEspacamentos.p),
          Expanded(child: Text(titulo, style: tema.textTheme.titleMedium)),
        ],
      ),
      if (nomeAparelho != null || idAparelho != null) ...<Widget>[
        const SizedBox(height: VdEspacamentos.p),
        Text(
          <String>[if (nomeAparelho != null) nomeAparelho, if (idAparelho != null) idAparelho].join(' · '),
          style: tema.textTheme.bodySmall,
        ),
      ],
    ],
  );
}

Widget _campoTexto({
  required TextEditingController controller,
  required String rotulo,
  String? erro,
  bool senha = false,
  bool visivel = false,
  VoidCallback? aoAlternarVisivel,
  TextInputType? teclado,
  VoidCallback? aoEnviar,
}) {
  return Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: <Widget>[
      TextField(
        controller: controller,
        obscureText: senha && !visivel,
        keyboardType: teclado,
        onSubmitted: (_) => aoEnviar?.call(),
        decoration: InputDecoration(
          labelText: rotulo,
          errorText: erro,
          border: const OutlineInputBorder(borderRadius: VdRaios.campoBordas),
          suffixIcon: senha
              ? IconButton(
                  tooltip: visivel ? 'Ocultar senha' : 'Mostrar senha',
                  icon: Icon(visivel ? Icons.visibility_off : Icons.visibility),
                  onPressed: aoAlternarVisivel,
                )
              : null,
        ),
      ),
    ],
  );
}

Widget _linhaAlternar({
  required bool valor,
  required String rotulo,
  required ValueChanged<bool> aoMudar,
}) {
  return InkWell(
    onTap: () => aoMudar(!valor),
    borderRadius: VdRaios.campoBordas,
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: <Widget>[
        Checkbox(
          value: valor,
          onChanged: (bool? v) => aoMudar(v ?? false),
          activeColor: VdCores.lima,
          checkColor: VdCores.petroleoProfundo,
        ),
        Flexible(child: Text(rotulo)),
      ],
    ),
  );
}

Widget _linhaBotoes({
  required VoidCallback aoCancelar,
  required String rotuloConfirmar,
  required VoidCallback? aoConfirmar,
  IconData? iconeConfirmar,
}) {
  return Row(
    mainAxisAlignment: MainAxisAlignment.end,
    children: <Widget>[
      VdBotaoSecundario(label: 'Cancelar', onPressed: aoCancelar),
      const SizedBox(width: VdEspacamentos.p),
      VdBotaoPrimario(
        label: rotuloConfirmar,
        icon: iconeConfirmar,
        onPressed: aoConfirmar,
      ),
    ],
  );
}

/// Modal de senha e variantes (§3.3). Enter confirma quando pode,
/// Esc e Cancelar fecham sem entregar nada.
class VdDialogoAutenticacao extends StatefulWidget {
  final VdVarianteAutenticacao variante;
  final String? nomeAparelho;
  final String? idAparelho;
  final String? dicaVerificacao;
  final String? erro;
  final bool lembrarInicial;
  final bool confiarDisponivel;
  final ValueChanged<VdCredencialConexao> aoConectar;
  final VoidCallback aoCancelar;

  const VdDialogoAutenticacao({
    super.key,
    required this.variante,
    required this.aoConectar,
    required this.aoCancelar,
    this.nomeAparelho,
    this.idAparelho,
    this.dicaVerificacao,
    this.erro,
    this.lembrarInicial = false,
    this.confiarDisponivel = false,
  });

  @override
  State<VdDialogoAutenticacao> createState() => _VdDialogoAutenticacaoState();
}

class _VdDialogoAutenticacaoState extends State<VdDialogoAutenticacao> {
  final TextEditingController _usuario = TextEditingController();
  final TextEditingController _senha = TextEditingController();
  final TextEditingController _codigo = TextEditingController();
  bool _visivel = false;
  late bool _lembrar = widget.lembrarInicial;
  bool _confiar = false;

  @override
  void initState() {
    super.initState();
    _usuario.addListener(_aoDigitar);
    _senha.addListener(_aoDigitar);
    _codigo.addListener(_aoDigitar);
  }

  void _aoDigitar() => setState(() {});

  @override
  void dispose() {
    _usuario.dispose();
    _senha.dispose();
    _codigo.dispose();
    super.dispose();
  }

  bool get _pode => vdPodeConectar(
        variante: widget.variante,
        usuario: _usuario.text,
        senha: _senha.text,
        codigo: _codigo.text,
      );

  void _conectar() {
    if (!_pode) return;
    widget.aoConectar(VdCredencialConexao(
      usuario: _usuario.text.trim(),
      senha: _senha.text,
      codigo: _codigo.text.replaceAll(RegExp(r'\s+'), ''),
      lembrarSenha: _lembrar,
      confiarDispositivo: _confiar,
    ));
  }

  @override
  Widget build(BuildContext context) {
    final VdVarianteAutenticacao v = widget.variante;
    return VdDialogoCasca(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          _cabecalho(context, Icons.lock_outline, v.titulo,
              widget.nomeAparelho, widget.idAparelho),
          const SizedBox(height: VdEspacamentos.g),
          if (v.usaUsuario) ...<Widget>[
            _campoTexto(
              controller: _usuario,
              rotulo: 'Usuário',
              aoEnviar: _conectar,
            ),
            const SizedBox(height: VdEspacamentos.m),
          ],
          if (v.usaSenha)
            _campoTexto(
              controller: _senha,
              rotulo: 'Senha',
              senha: true,
              visivel: _visivel,
              aoAlternarVisivel: () => setState(() => _visivel = !_visivel),
              aoEnviar: _conectar,
            ),
          if (v == VdVarianteAutenticacao.codigoDoisFatores)
            _campoTexto(
              controller: _codigo,
              rotulo: 'Código de 6 dígitos',
              teclado: TextInputType.number,
              aoEnviar: _conectar,
            ),
          if (widget.dicaVerificacao != null) ...<Widget>[
            const SizedBox(height: VdEspacamentos.p),
            Text(widget.dicaVerificacao!,
                style: Theme.of(context).textTheme.bodySmall),
          ],
          if (widget.erro != null) ...<Widget>[
            const SizedBox(height: VdEspacamentos.p),
            Text(widget.erro!,
                style: const TextStyle(color: VdCores.erro, fontSize: 13)),
          ],
          if (v.usaSenha)
            _linhaAlternar(
              valor: _lembrar,
              rotulo: 'Lembrar senha',
              aoMudar: (bool b) => setState(() => _lembrar = b),
            ),
          if (v == VdVarianteAutenticacao.codigoDoisFatores &&
              widget.confiarDisponivel)
            _linhaAlternar(
              valor: _confiar,
              rotulo: 'Confiar neste dispositivo',
              aoMudar: (bool b) => setState(() => _confiar = b),
            ),
          const SizedBox(height: VdEspacamentos.g),
          _linhaBotoes(
            aoCancelar: widget.aoCancelar,
            rotuloConfirmar: 'Conectar',
            iconeConfirmar: Icons.arrow_forward,
            aoConfirmar: _pode ? _conectar : null,
          ),
        ],
      ),
    );
  }
}

/// Senha incorreta (§3.3): aviso curto, Tentar novamente volta pro
/// modal de senha e Cancelar encerra a tentativa.
class VdDialogoSenhaIncorreta extends StatelessWidget {
  final VoidCallback aoTentarNovamente;
  final VoidCallback aoCancelar;
  const VdDialogoSenhaIncorreta({
    super.key,
    required this.aoTentarNovamente,
    required this.aoCancelar,
  });

  @override
  Widget build(BuildContext context) {
    return VdDialogoCasca(
      largura: 380,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          _cabecalho(context, Icons.error_outline, 'Senha incorreta', null, null),
          const SizedBox(height: VdEspacamentos.m),
          const Text('A senha não confere. Confira e tente de novo.'),
          const SizedBox(height: VdEspacamentos.g),
          _linhaBotoes(
            aoCancelar: aoCancelar,
            rotuloConfirmar: 'Tentar novamente',
            aoConfirmar: aoTentarNovamente,
          ),
        ],
      ),
    );
  }
}

/// Login de conta (§3.6): usuário e senha com erro de campo vazio,
/// erro vindo do servidor, provedores OIDC quando configurados e o
/// aviso real de que o servidor aberto não tem contas.
class VdDialogoLoginConta extends StatefulWidget {
  final List<VdProvedorOidc> provedores;
  final String? erroServidor;
  final bool servidorSemContas;
  final ValueChanged<VdCredencialConexao> aoEntrar;
  final ValueChanged<VdProvedorOidc> aoProvedor;
  final VoidCallback aoCancelar;
  final VoidCallback? aoCopiarLinkProvedor;

  const VdDialogoLoginConta({
    super.key,
    required this.aoEntrar,
    required this.aoProvedor,
    required this.aoCancelar,
    this.provedores = const <VdProvedorOidc>[],
    this.erroServidor,
    this.servidorSemContas = false,
    this.aoCopiarLinkProvedor,
  });

  @override
  State<VdDialogoLoginConta> createState() => _VdDialogoLoginContaState();
}

class _VdDialogoLoginContaState extends State<VdDialogoLoginConta> {
  final TextEditingController _usuario = TextEditingController();
  final TextEditingController _senha = TextEditingController();
  bool _visivel = false;
  bool _tentou = false;

  @override
  void dispose() {
    _usuario.dispose();
    _senha.dispose();
    super.dispose();
  }

  void _entrar() {
    setState(() => _tentou = true);
    if (vdErroCampoLogin('Usuário', _usuario.text) != null ||
        vdErroCampoLogin('Senha', _senha.text) != null) {
      return;
    }
    widget.aoEntrar(VdCredencialConexao(
      usuario: _usuario.text.trim(),
      senha: _senha.text,
    ));
  }

  @override
  Widget build(BuildContext context) {
    return VdDialogoCasca(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          _cabecalho(context, Icons.person_outline, 'Entrar na conta', null, null),
          const SizedBox(height: VdEspacamentos.g),
          if (widget.servidorSemContas) ...<Widget>[
            const Text(
              'Este servidor não tem contas. O acesso continua pelo ID e pela senha do aparelho.',
              style: TextStyle(color: VdCores.aviso, fontSize: 13),
            ),
            const SizedBox(height: VdEspacamentos.m),
          ],
          _campoTexto(
            controller: _usuario,
            rotulo: 'Usuário',
            erro: _tentou ? vdErroCampoLogin('Usuário', _usuario.text) : null,
            aoEnviar: _entrar,
          ),
          const SizedBox(height: VdEspacamentos.m),
          _campoTexto(
            controller: _senha,
            rotulo: 'Senha',
            senha: true,
            visivel: _visivel,
            erro: _tentou ? vdErroCampoLogin('Senha', _senha.text) : null,
            aoAlternarVisivel: () => setState(() => _visivel = !_visivel),
            aoEnviar: _entrar,
          ),
          if (widget.erroServidor != null) ...<Widget>[
            const SizedBox(height: VdEspacamentos.p),
            Text(widget.erroServidor!,
                style: const TextStyle(color: VdCores.erro, fontSize: 13)),
          ],
          const SizedBox(height: VdEspacamentos.g),
          _linhaBotoes(
            aoCancelar: widget.aoCancelar,
            rotuloConfirmar: 'Entrar',
            aoConfirmar: _entrar,
          ),
          if (widget.provedores.isNotEmpty) ...<Widget>[
            const SizedBox(height: VdEspacamentos.g),
            const Divider(),
            for (final VdProvedorOidc p in widget.provedores)
              Padding(
                padding: const EdgeInsets.only(top: VdEspacamentos.p),
                child: Row(
                  children: <Widget>[
                    Expanded(
                      child: VdBotaoSecundario(
                        label: p.rotuloBotao,
                        onPressed: () => widget.aoProvedor(p),
                      ),
                    ),
                    if (widget.aoCopiarLinkProvedor != null)
                      IconButton(
                        tooltip: 'Copiar link',
                        icon: const Icon(Icons.link),
                        onPressed: widget.aoCopiarLinkProvedor,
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

/// Código de verificação da conta (§3.6): campo de código, erro
/// inline e Confiar neste dispositivo quando o recurso está ativo.
class VdDialogoCodigoVerificacao extends StatefulWidget {
  final String? erro;
  final bool confiarDisponivel;
  final ValueChanged<VdCredencialConexao> aoConfirmar;
  final VoidCallback aoCancelar;
  const VdDialogoCodigoVerificacao({
    super.key,
    required this.aoConfirmar,
    required this.aoCancelar,
    this.erro,
    this.confiarDisponivel = false,
  });

  @override
  State<VdDialogoCodigoVerificacao> createState() =>
      _VdDialogoCodigoVerificacaoState();
}

class _VdDialogoCodigoVerificacaoState
    extends State<VdDialogoCodigoVerificacao> {
  final TextEditingController _codigo = TextEditingController();
  bool _confiar = false;

  @override
  void initState() {
    super.initState();
    _codigo.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _codigo.dispose();
    super.dispose();
  }

  void _confirmar() {
    if (!vdCodigoDoisFatoresValido(_codigo.text)) return;
    widget.aoConfirmar(VdCredencialConexao(
      codigo: _codigo.text.replaceAll(RegExp(r'\s+'), ''),
      confiarDispositivo: _confiar,
    ));
  }

  @override
  Widget build(BuildContext context) {
    return VdDialogoCasca(
      largura: 380,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          _cabecalho(context, Icons.verified_user_outlined,
              'Código de verificação', null, null),
          const SizedBox(height: VdEspacamentos.g),
          _campoTexto(
            controller: _codigo,
            rotulo: 'Código',
            erro: widget.erro,
            teclado: TextInputType.number,
            aoEnviar: _confirmar,
          ),
          if (widget.confiarDisponivel)
            _linhaAlternar(
              valor: _confiar,
              rotulo: 'Confiar neste dispositivo',
              aoMudar: (bool b) => setState(() => _confiar = b),
            ),
          const SizedBox(height: VdEspacamentos.g),
          _linhaBotoes(
            aoCancelar: widget.aoCancelar,
            rotuloConfirmar: 'Confirmar',
            aoConfirmar:
                vdCodigoDoisFatoresValido(_codigo.text) ? _confirmar : null,
          ),
        ],
      ),
    );
  }
}

/// Sair da conta (§3.6): confirmação simples, sem texto extra.
class VdDialogoSair extends StatelessWidget {
  final VoidCallback aoSair;
  final VoidCallback aoCancelar;
  const VdDialogoSair({super.key, required this.aoSair, required this.aoCancelar});

  @override
  Widget build(BuildContext context) {
    return VdDialogoCasca(
      largura: 360,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: <Widget>[
          _cabecalho(context, Icons.logout, 'Sair da conta?', null, null),
          const SizedBox(height: VdEspacamentos.g),
          _linhaBotoes(
            aoCancelar: aoCancelar,
            rotuloConfirmar: 'Sair',
            aoConfirmar: aoSair,
          ),
        ],
      ),
    );
  }
}

/// Abre um diálogo vd com a duração de modal do sistema.
Future<T?> vdMostrarDialogo<T>(BuildContext context, Widget dialogo) {
  return showDialog<T>(
    context: context,
    barrierDismissible: false,
    builder: (BuildContext _) => dialogo,
  );
}
