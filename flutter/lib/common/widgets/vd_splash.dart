import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_hbb/common.dart';
import 'package:flutter_hbb/models/state_model.dart';

/// Virtux Desk startup splash for the main desktop window
/// (owner spec 22/12/2026, shared by the REA design system).
///
/// A compact, centered brand splash over the real home page,
/// which is built underneath from the first frame: petrol
/// background with a subtle tonal gradient, the brand mark
/// (monitor with cursor and the "V") traced by a 2 px lime
/// line in 700 ms clockwise revealing the V, two luminous
/// dots travelling 32 px between two nodes (420 ms, at most
/// one repetition) as the indeterminate indicator. As the
/// trace completes, the drawn scene crossfades into the
/// official raster mark (assets/icon.png, the same file as
/// branding/01-icone-app.png): the resting brand frame of
/// the splash is the official file, never the drawing. And
/// the
/// REAL boot status below the name ("Iniciando",
/// "Verificando componentes", "Pronto") with a 120 ms
/// crossfade. There is no percentage anywhere: nothing here
/// has a measurable progress, so the dots are the indicator.
///
/// "Pronto" means the interface is ready: the gate checked
/// that the home rendered its first frame and that the
/// service status feed ([stateGlobal.svcStatus], the same
/// source the home sidebar shows) answered. The gate also
/// enforces a minimum visible time (owner ask, 22/12/2026:
/// the boot is so fast that the brand animation was never
/// seen, so the loading is simulated for ~1.8 s - the trace
/// and the dots play in full; no percentage is invented,
/// because there is still nothing measurable to show). If
/// the service stays off, the gate still finishes after a
/// ceiling, and the ceiling is absolute: at 3.2 s the gate
/// leaves even if the first-frame flag or the service feed
/// never answered - the app works without the service, the
/// home shows the real service state, and the splash never
/// traps the user.
/// A failure while checking stops all motion and shows a
/// readable message with actions (retry / continue anyway).
///
/// Reduced motion (system setting): only quick opacity
/// changes, no travelling dots, no contour trace, no scale;
/// the states and texts are the same.
class VdSplashGate extends StatefulWidget {
  final Widget child;

  const VdSplashGate({Key? key, required this.child}) : super(key: key);

  @override
  State<VdSplashGate> createState() => _VdSplashGateState();
}

enum _VdSplashStatus { iniciando, verificando, pronto, erro }

class _VdSplashGateState extends State<VdSplashGate>
    with TickerProviderStateMixin {
  // Spec timings.
  static const Duration _entradaDur = Duration(milliseconds: 180);
  static const Duration _iconeDur = Duration(milliseconds: 240);
  static const Duration _tracoDur = Duration(milliseconds: 700);
  static const Duration _pontosDur = Duration(milliseconds: 420);
  static const Duration _crossfadeDur = Duration(milliseconds: 120);
  static const Duration _prontoCheckDur = Duration(milliseconds: 180);
  static const Duration _saidaDur = Duration(milliseconds: 140);
  static const Duration _tetoDur = Duration(milliseconds: 3200);
  // Minimum visible time (owner ask, 22/12/2026): below this
  // the gate does not leave even when everything is already
  // ready, so the brand animation is actually seen.
  static const Duration _minVisivelDur =
      Duration(milliseconds: 1800);

  // REA error text color on dark surfaces (vd tokens have no
  // equivalent in MyTheme yet).
  static const Color _erroSobreEscuro = Color(0xFFF28B82);

  late final AnimationController _entrada;
  late final AnimationController _icone;
  late final AnimationController _traco;
  late final AnimationController _pontos;
  late final AnimationController _saida;

  _VdSplashStatus _status = _VdSplashStatus.iniciando;
  bool _reduced = false;
  bool _primeiraFrame = false;
  bool _pontosLancados = false;
  bool _concluido = false;
  DateTime _inicio = DateTime.now();
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _entrada = AnimationController(vsync: this, duration: _entradaDur);
    _icone = AnimationController(vsync: this, duration: _iconeDur);
    _traco = AnimationController(vsync: this, duration: _tracoDur);
    _pontos = AnimationController(vsync: this, duration: _pontosDur);
    _saida = AnimationController(vsync: this, duration: _saidaDur);
    _traco.addStatusListener((st) {
      if (st == AnimationStatus.completed &&
          !_reduced &&
          !_pontosLancados &&
          _status != _VdSplashStatus.erro) {
        _pontosLancados = true;
        _pontos.forward();
      }
    });
    _pontos.addStatusListener((st) {
      // One pass plus at most one repetition (the way back),
      // then the dots rest on the nodes.
      if (st == AnimationStatus.completed) {
        _pontos.reverse();
      }
    });
    _saida.addStatusListener((st) {
      if (st == AnimationStatus.completed && mounted) {
        setState(() => _concluido = true);
      }
    });
    _entrada.forward();
    _icone.forward();
    _traco.forward();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      _primeiraFrame = true;
    });
    _timer = Timer.periodic(
        const Duration(milliseconds: 100), (_) => _avaliar());
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final reduced = MediaQuery.of(context).disableAnimations;
    if (reduced != _reduced) {
      _reduced = reduced;
      if (reduced) {
        // No travel and no trace: the mark appears complete,
        // only the opacity animations remain.
        _traco.value = 1.0;
        _pontos.stop();
      }
    }
  }

  void _avaliar() {
    if (!mounted || _concluido || _status == _VdSplashStatus.erro) {
      return;
    }
    final elapsed = DateTime.now().difference(_inicio);
    SvcStatus svc;
    try {
      svc = stateGlobal.svcStatus.value;
    } catch (e) {
      _falhar();
      return;
    }
    if (_status == _VdSplashStatus.iniciando &&
        elapsed >= _tracoDur) {
      setState(() => _status = _VdSplashStatus.verificando);
    }
    final respondeu =
        svc == SvcStatus.ready || svc == SvcStatus.connecting;
    // Ready path: first frame rendered, trace done, the
    // minimum visible time elapsed and the service feed
    // answered. Ceiling path: absolute - at the ceiling the
    // gate leaves no matter what is still missing, so the
    // splash can never block the app.
    final pronto = elapsed >= _tetoDur ||
        (_primeiraFrame &&
            elapsed >= _tracoDur &&
            elapsed >= _minVisivelDur &&
            respondeu);
    if (pronto && _status != _VdSplashStatus.pronto) {
      setState(() => _status = _VdSplashStatus.pronto);
      Timer(_prontoCheckDur, _sair);
    }
  }

  void _falhar() {
    _timer?.cancel();
    _traco.stop();
    _pontos.stop();
    _icone.stop();
    if (mounted) {
      setState(() => _status = _VdSplashStatus.erro);
    }
  }

  void _tentarDeNovo() {
    _inicio = DateTime.now();
    _pontosLancados = false;
    setState(() => _status = _VdSplashStatus.iniciando);
    _traco.forward(from: 0);
    _timer = Timer.periodic(
        const Duration(milliseconds: 100), (_) => _avaliar());
  }

  void _sair() {
    if (!mounted || _concluido) {
      return;
    }
    _timer?.cancel();
    if (_saida.status == AnimationStatus.dismissed) {
      _saida.forward();
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    _entrada.dispose();
    _icone.dispose();
    _traco.dispose();
    _pontos.dispose();
    _saida.dispose();
    super.dispose();
  }

  Widget _statusWidget() {
    final estilo = TextStyle(
      fontFamily: MyTheme.vdFontFamily,
      fontSize: 13,
      fontWeight: FontWeight.w500,
      color: MyTheme.vdTextOnDark.withOpacity(0.75),
    );
    switch (_status) {
      case _VdSplashStatus.iniciando:
        return Text('Iniciando',
            key: const ValueKey('iniciando'), style: estilo);
      case _VdSplashStatus.verificando:
        return Text('Verificando componentes',
            key: const ValueKey('verificando'), style: estilo);
      case _VdSplashStatus.pronto:
        return Row(
          key: const ValueKey('pronto'),
          mainAxisSize: MainAxisSize.min,
          children: [
            const Icon(Icons.check, size: 15, color: MyTheme.vdLime),
            const SizedBox(width: 6),
            Text('Pronto', style: estilo),
          ],
        );
      case _VdSplashStatus.erro:
        return Column(
          key: const ValueKey('erro'),
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.error_outline,
                    size: 15, color: _erroSobreEscuro),
                const SizedBox(width: 6),
                Flexible(
                  child: Text(
                    'Não foi possível verificar os componentes.',
                    style: estilo.copyWith(color: MyTheme.vdTextOnDark),
                    textAlign: TextAlign.center,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextButton(
                  onPressed: _tentarDeNovo,
                  child: const Text('Tentar de novo',
                      style: TextStyle(
                          fontFamily: MyTheme.vdFontFamily,
                          fontSize: 13,
                          fontWeight: FontWeight.w700,
                          color: MyTheme.vdLime)),
                ),
                TextButton(
                  onPressed: _sair,
                  child: Text('Continuar mesmo assim',
                      style: estilo.copyWith(
                          fontWeight: FontWeight.w700)),
                ),
              ],
            ),
          ],
        );
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_concluido) {
      // Virtux Desk (reinvestigacao 22/12/2026): keep the
      // SAME tree shape as during the splash - the child
      // stays at slot 0 of this Stack for the gate's whole
      // life. Returning widget.child directly here swapped
      // the tree root (Stack -> child) at splash exit: the
      // first DesktopTabPage was unmounted and a new one was
      // inflated in the same frame, and the OLD state's
      // dispose() ran Get.delete<DesktopTabController>()
      // AFTER the new state's constructor had registered
      // its controller, deleting the live registration.
      // From then on, every Settings entry (sidebar item,
      // tab-bar gear, popup menu) died silently in
      // Get.find<DesktopTabController>() inside
      // DesktopTabPage.onAddSetting - Settings never opened
      // and no error was ever shown. With the Stack kept,
      // the child element is never unmounted at gate exit,
      // so the registration (and the home state the user
      // saw under the splash) survives.
      return Stack(children: [widget.child]);
    }
    return Stack(
      children: [
        widget.child,
        Positioned.fill(
          child: AnimatedBuilder(
            animation: Listenable.merge([_entrada, _saida]),
            builder: (context, _) {
              final opacidade =
                  _entrada.value * (1.0 - _saida.value);
              final escalaEntrada = 0.97 + 0.03 * _entrada.value;
              final escalaSaida = 1.0 - 0.01 * _saida.value;
              final conteudo = Container(
                decoration: const BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topCenter,
                    end: Alignment.bottomCenter,
                    colors: [MyTheme.vdPetrol, MyTheme.vdPetrolDeep],
                  ),
                ),
                child: Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      AnimatedBuilder(
                        animation: Listenable.merge([_icone, _traco]),
                        builder: (context, _) {
                          final revelado =
                              ((_traco.value - 0.55) / 0.45)
                                  .clamp(0.0, 1.0);
                          // In the last stretch of the trace the
                          // drawn scene crossfades into the
                          // official raster mark: at rest, the
                          // brand frame of the splash is
                          // assets/icon.png (the official file),
                          // not the drawing.
                          final logoFade =
                              ((_traco.value - 0.8) / 0.2)
                                  .clamp(0.0, 1.0);
                          return Opacity(
                            opacity: _icone.value,
                            child: Transform.translate(
                              offset: Offset(
                                  0,
                                  _reduced
                                      ? 0
                                      : 8 * (1.0 - _icone.value)),
                              child: SizedBox(
                                width: 132,
                                height: 104,
                                child: Stack(
                                  children: [
                                    Opacity(
                                      opacity: 1.0 - logoFade,
                                      child: CustomPaint(
                                        size:
                                            const Size(132, 104),
                                        painter: _VdMarcaPainter(
                                            _traco.value, revelado),
                                      ),
                                    ),
                                    if (logoFade > 0)
                                      Center(
                                        child: Opacity(
                                          opacity: logoFade,
                                          child: Image.asset(
                                            'assets/icon.png',
                                            width: 104,
                                            height: 104,
                                          ),
                                        ),
                                      ),
                                  ],
                                ),
                              ),
                            ),
                          );
                        },
                      ),
                      const SizedBox(height: 18),
                      const Text(
                        'Virtux Desk',
                        style: TextStyle(
                          fontFamily: MyTheme.vdFontFamily,
                          fontSize: 22,
                          fontWeight: FontWeight.w800,
                          color: MyTheme.vdTextOnDark,
                          letterSpacing: 0.2,
                        ),
                      ),
                      const SizedBox(height: 14),
                      AnimatedBuilder(
                        animation: _pontos,
                        builder: (context, _) => CustomPaint(
                          size: const Size(44, 12),
                          painter: _VdPontosPainter(
                              _pontos.value, _traco.value >= 1.0),
                        ),
                      ),
                      const SizedBox(height: 16),
                      SizedBox(
                        height:
                            _status == _VdSplashStatus.erro ? 84 : 24,
                        child: Center(
                          child: AnimatedSwitcher(
                            duration: _crossfadeDur,
                            transitionBuilder: (child, anim) =>
                                FadeTransition(
                                    opacity: anim, child: child),
                            child: _statusWidget(),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              );
              return Opacity(
                opacity: opacidade.clamp(0.0, 1.0),
                child: Transform.scale(
                  scale:
                      _reduced ? 1.0 : escalaEntrada * escalaSaida,
                  child: conteudo,
                ),
              );
            },
          ),
        ),
      ],
    );
  }
}

/// The brand mark as a vector scene: a monitor whose contour
/// is traced by the lime line (clockwise, [progresso]), with
/// the "V" revealed as the trace completes and a small cursor
/// at the lower right of the screen. This scene exists only
/// so the splash can animate the contour, which a raster
/// cannot do: as the trace completes, the scene crossfades
/// into the official raster mark (assets/icon.png), which
/// is the resting brand frame of the splash.
class _VdMarcaPainter extends CustomPainter {
  final double progresso;
  final double revelado;

  _VdMarcaPainter(this.progresso, this.revelado);

  @override
  void paint(Canvas canvas, Size size) {
    final monitor = RRect.fromRectAndRadius(
      const Rect.fromLTWH(14, 8, 104, 72),
      const Radius.circular(10),
    );
    // Screen fill and the base contour.
    canvas.drawRRect(
      monitor,
      Paint()..color = MyTheme.vdPetrolDeep.withOpacity(0.6),
    );
    canvas.drawRRect(
      monitor,
      Paint()
        ..color = MyTheme.vdPetrolLight.withOpacity(0.45)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2,
    );
    // Stand: neck and base.
    final apoio = Paint()
      ..color = MyTheme.vdPetrolLight.withOpacity(0.45)
      ..strokeWidth = 2
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(const Offset(66, 84), const Offset(66, 92), apoio);
    canvas.drawLine(const Offset(48, 95), const Offset(84, 95), apoio);
    // The "V", revealed by the trace.
    if (revelado > 0) {
      final v = Path()
        ..moveTo(46, 28)
        ..lineTo(66, 58)
        ..lineTo(86, 28)
        ..lineTo(76, 28)
        ..lineTo(66, 45)
        ..lineTo(56, 28)
        ..close();
      canvas.drawPath(
        v,
        Paint()..color = MyTheme.vdLime.withOpacity(revelado),
      );
      // Cursor at the lower right of the screen.
      final cursor = Path()
        ..moveTo(90, 54)
        ..lineTo(90, 69)
        ..lineTo(94.5, 65)
        ..lineTo(97.5, 71)
        ..lineTo(100.5, 69.2)
        ..lineTo(97.8, 63.2)
        ..lineTo(103, 63.2)
        ..close();
      canvas.drawPath(
        cursor,
        Paint()
          ..color = MyTheme.vdTextOnDark.withOpacity(revelado),
      );
    }
    // The lime trace over the monitor contour, clockwise.
    if (progresso > 0) {
      final contorno = Path()..addRRect(monitor);
      final traco = Paint()
        ..color = MyTheme.vdLime
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2
        ..strokeCap = StrokeCap.round;
      for (final metric in contorno.computeMetrics()) {
        canvas.drawPath(
          metric.extractPath(0, metric.length * progresso),
          traco,
        );
      }
    }
  }

  @override
  bool shouldRepaint(_VdMarcaPainter oldDelegate) =>
      oldDelegate.progresso != progresso ||
      oldDelegate.revelado != revelado;
}

/// Two fixed nodes 32 px apart and two luminous dots
/// travelling between them: the indeterminate indicator of
/// the splash (no measurable progress, no percentage).
class _VdPontosPainter extends CustomPainter {
  final double t;
  final bool ativo;

  _VdPontosPainter(this.t, this.ativo);

  @override
  void paint(Canvas canvas, Size size) {
    const y = 6.0;
    const x0 = 6.0;
    const x1 = 38.0; // 32 px of travel between the nodes.
    final no = Paint()..color = MyTheme.vdPetrolLight;
    canvas.drawCircle(const Offset(x0, y), 3, no);
    canvas.drawCircle(const Offset(x1, y), 3, no);
    if (!ativo) {
      return;
    }
    final brilho = Paint()..color = MyTheme.vdLime.withOpacity(0.25);
    final ponto = Paint()..color = MyTheme.vdLime;
    final xa = x0 + (x1 - x0) * t;
    final xb = x1 - (x1 - x0) * t;
    canvas.drawCircle(Offset(xa, y), 5, brilho);
    canvas.drawCircle(Offset(xb, y), 5, brilho);
    canvas.drawCircle(Offset(xa, y), 2.5, ponto);
    canvas.drawCircle(Offset(xb, y), 2.5, ponto);
  }

  @override
  bool shouldRepaint(_VdPontosPainter oldDelegate) =>
      oldDelegate.t != t || oldDelegate.ativo != ativo;
}
