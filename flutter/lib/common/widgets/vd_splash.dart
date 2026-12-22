import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_hbb/common.dart';
import 'package:flutter_hbb/models/state_model.dart';

/// Virtux Desk startup splash for the main desktop window
/// (owner spec 22/12/2026, shared by the REA design system;
/// visual reformulation 22/12/2026, see DESIGN-APLICADO.md).
///
/// The splash is a curtain over the real home page, which is
/// built underneath from the first frame: it never reads as a
/// separate "loading screen", it reads as the interface
/// arriving. The reformulation follows the launch behaviour
/// of the reference apps studied for it (AnyDesk/TeamViewer:
/// straight into the functional window, the brand lives in
/// the window itself; Linear: restraint, every motion on the
/// signature easeOutExpo cubic-bezier(0.16, 1, 0.3, 1),
/// motion only where it communicates; premium desktop
/// utilities: ease-out entrances, ease-in exits, 100-300 ms
/// micro-transitions, depth from layered backgrounds rather
/// than decoration):
///
/// - Background: the petrol gradient gains a soft radial
///   glow behind the mark (layered depth, no new colors),
///   fading in first, in 140 ms.
/// - Mark: rises 10 px and fades in on the expo curve
///   (380 ms), then the lime trace draws the monitor contour
///   in 900 ms on an easeInOut curve (drawn, not a progress
///   bar: it accelerates gently and settles into the
///   reveal). The "V" fades in with a slight settle scale as
///   the trace passes. In the last stretch the drawn scene
///   crossfades (with a counter-scale settle) into the
///   official raster mark (assets/icon.png, the same file as
///   branding/01-icone-app.png): the resting brand frame of
///   the splash is the official file, never the drawing.
/// - Indicator: one thin track with a lime segment sweeping
///   through it (easeInOut, indeterminate). No percentage
///   anywhere: nothing here has a measurable progress.
/// - Status: the REAL boot status below the name
///   ("Iniciando", "Verificando componentes", "Pronto") with
///   a 160 ms fade and a 3 px drift. The status slot has a
///   fixed height, so the error state (message + actions)
///   never shifts the layout.
/// - Exit: the whole layer fades on an ease-in curve while
///   drifting up 14 px (300 ms), revealing the home that is
///   already rendered beneath.
///
/// "Pronto" means the interface is ready: the gate checked
/// that the home rendered its first frame and that the
/// service status feed ([stateGlobal.svcStatus], the same
/// source the home sidebar shows) answered. The gate also
/// enforces a minimum visible time (owner ask, 22/12/2026:
/// the boot is so fast that the brand animation was never
/// seen, so the loading is simulated for ~1.8 s - the trace
/// and the sweep play in full; no percentage is invented,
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
/// changes, no trace travel, no sweep, no rise or drift;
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
  // Reformulated timings (22/12/2026): entrances on the expo
  // curve, the trace eased in-out, exit ease-in. The owner's
  // floor and ceiling did not change.
  static const Duration _entradaDur = Duration(milliseconds: 520);
  static const Duration _tracoDur = Duration(milliseconds: 900);
  static const Duration _tracoAtraso = Duration(milliseconds: 150);
  static const Duration _indicadorDur = Duration(milliseconds: 1150);
  static const Duration _crossfadeDur = Duration(milliseconds: 160);
  static const Duration _prontoCheckDur = Duration(milliseconds: 180);
  static const Duration _saidaDur = Duration(milliseconds: 300);
  static const Duration _tetoDur = Duration(milliseconds: 3200);
  // Minimum visible time (owner ask, 22/12/2026): below this
  // the gate does not leave even when everything is already
  // ready, so the brand animation is actually seen.
  static const Duration _minVisivelDur =
      Duration(milliseconds: 1800);

  // The signature curve of the reference design systems
  // (Linear): cubic-bezier(0.16, 1, 0.3, 1), an easeOutExpo.
  static const Curve _expo = Cubic(0.16, 1, 0.3, 1);

  // REA error text color on dark surfaces (vd tokens have no
  // equivalent in MyTheme yet; mirrors vdErrorOnDark).
  static const Color _erroSobreEscuro = Color(0xFFF28B82);

  late final AnimationController _entrada;
  late final AnimationController _traco;
  late final AnimationController _indicador;
  late final AnimationController _saida;
  late final Animation<double> _tracoCurved;
  late final Animation<double> _indicadorCurved;
  late final Animation<double> _saidaCurved;

  _VdSplashStatus _status = _VdSplashStatus.iniciando;
  bool _reduced = false;
  bool _primeiraFrame = false;
  bool _concluido = false;
  DateTime _inicio = DateTime.now();
  Timer? _timer;
  Timer? _tracoTimer;

  // Value of [v] mapped through the [begin]-[end] interval of
  // the entrance timeline, shaped by [curve]: the stagger of
  // the entrance beats (background, mark, title, status).
  double _beat(double v, double begin, double end, Curve curve) {
    final t = ((v - begin) / (end - begin)).clamp(0.0, 1.0);
    return curve.transform(t);
  }

  @override
  void initState() {
    super.initState();
    _entrada = AnimationController(vsync: this, duration: _entradaDur);
    _traco = AnimationController(vsync: this, duration: _tracoDur);
    _tracoCurved = CurvedAnimation(parent: _traco, curve: Curves.easeInOutCubic);
    _indicador =
        AnimationController(vsync: this, duration: _indicadorDur);
    _indicadorCurved =
        CurvedAnimation(parent: _indicador, curve: Curves.easeInOut);
    _saida = AnimationController(vsync: this, duration: _saidaDur);
    _saidaCurved = CurvedAnimation(parent: _saida, curve: Curves.easeIn);
    _saida.addStatusListener((st) {
      if (st == AnimationStatus.completed && mounted) {
        setState(() => _concluido = true);
      }
    });
    _entrada.forward();
    _indicador.repeat(reverse: true);
    _tracoTimer = Timer(_tracoAtraso, () {
      if (!mounted) {
        return;
      }
      if (_reduced) {
        _traco.value = 1.0;
      } else {
        _traco.forward();
      }
    });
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
        // the sweep rests centered, only opacity remains.
        _traco.value = 1.0;
        _indicador.stop();
        _indicador.value = 0.5;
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
    _indicador.stop();
    if (mounted) {
      setState(() => _status = _VdSplashStatus.erro);
    }
  }

  void _tentarDeNovo() {
    _inicio = DateTime.now();
    setState(() => _status = _VdSplashStatus.iniciando);
    if (_reduced) {
      _traco.value = 1.0;
    } else {
      _traco.forward(from: 0);
      _indicador.repeat(reverse: true);
    }
    _timer = Timer.periodic(
        const Duration(milliseconds: 100), (_) => _avaliar());
  }

  void _sair() {
    if (!mounted || _concluido) {
      return;
    }
    _timer?.cancel();
    _indicador.stop();
    if (_saida.status == AnimationStatus.dismissed) {
      _saida.forward();
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    _tracoTimer?.cancel();
    _entrada.dispose();
    _traco.dispose();
    _indicador.dispose();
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
            animation:
                Listenable.merge([_entrada, _tracoCurved, _saida]),
            builder: (context, _) {
              final e = _entrada.value;
              // Entrance beats (stagger): background first,
              // then the mark rising, the title, and finally
              // the indicator and the status.
              final fundo = _beat(e, 0.0, 0.27, Curves.easeOut);
              final marca = _beat(e, 0.04, 0.77, _expo);
              final titulo = _beat(e, 0.35, 0.92, _expo);
              final rodape = _beat(e, 0.55, 1.0, Curves.easeOut);
              final tracoV = _tracoCurved.value;
              final revelado =
                  ((tracoV - 0.55) / 0.45).clamp(0.0, 1.0);
              // In the last stretch of the trace the drawn
              // scene crossfades into the official raster
              // mark, with a counter-scale settle on both
              // sides: at rest, the brand frame of the splash
              // is assets/icon.png (the official file), not
              // the drawing.
              final logoFade =
                  ((tracoV - 0.72) / 0.28).clamp(0.0, 1.0);
              final s = _saidaCurved.value;
              final camada = Opacity(
                opacity: fundo.clamp(0.0, 1.0),
                child: Container(
                  decoration: const BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topCenter,
                      end: Alignment.bottomCenter,
                      colors: [MyTheme.vdPetrol, MyTheme.vdPetrolDeep],
                    ),
                  ),
                  child: Stack(
                    children: [
                      // Layered depth: a soft petrol glow
                      // behind the mark, instead of decoration
                      // on the mark itself.
                      Center(
                        child: Opacity(
                          opacity: marca,
                          child: Container(
                            width: 380,
                            height: 380,
                            decoration: BoxDecoration(
                              shape: BoxShape.circle,
                              gradient: RadialGradient(
                                colors: [
                                  MyTheme.vdPetrolLight
                                      .withOpacity(0.30),
                                  MyTheme.vdPetrolLight
                                      .withOpacity(0.0),
                                ],
                              ),
                            ),
                          ),
                        ),
                      ),
                      Center(
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Opacity(
                              opacity: marca,
                              child: Transform.translate(
                                offset: Offset(
                                    0,
                                    _reduced
                                        ? 0
                                        : 10 * (1.0 - marca)),
                                child: SizedBox(
                                  width: 132,
                                  height: 104,
                                  child: Stack(
                                    alignment: Alignment.center,
                                    children: [
                                      Opacity(
                                        opacity: 1.0 - logoFade,
                                        child: Transform.scale(
                                          scale: 1.0 - 0.03 * logoFade,
                                          child: CustomPaint(
                                            size:
                                                const Size(132, 104),
                                            painter: _VdMarcaPainter(
                                                tracoV, revelado),
                                          ),
                                        ),
                                      ),
                                      if (logoFade > 0)
                                        Opacity(
                                          opacity: logoFade,
                                          child: Transform.scale(
                                            scale:
                                                1.04 - 0.04 * logoFade,
                                            child: Image.asset(
                                              'assets/icon.png',
                                              width: 100,
                                              height: 100,
                                            ),
                                          ),
                                        ),
                                    ],
                                  ),
                                ),
                              ),
                            ),
                            const SizedBox(height: 18),
                            Opacity(
                              opacity: titulo,
                              child: Transform.translate(
                                offset: Offset(
                                    0,
                                    _reduced
                                        ? 0
                                        : 4 * (1.0 - titulo)),
                                child: const Text(
                                  'Virtux Desk',
                                  style: TextStyle(
                                    fontFamily: MyTheme.vdFontFamily,
                                    fontSize: 22,
                                    fontWeight: FontWeight.w800,
                                    color: MyTheme.vdTextOnDark,
                                    letterSpacing: 0.2,
                                  ),
                                ),
                              ),
                            ),
                            const SizedBox(height: 16),
                            Opacity(
                              opacity: rodape,
                              child: AnimatedBuilder(
                                animation: _indicadorCurved,
                                builder: (context, _) => CustomPaint(
                                  size: const Size(56, 12),
                                  painter: _VdIndicadorPainter(
                                      _indicadorCurved.value,
                                      _status != _VdSplashStatus.erro),
                                ),
                              ),
                            ),
                            const SizedBox(height: 14),
                            Opacity(
                              opacity: rodape,
                              // Fixed-height slot: the error
                              // state never shifts the layout.
                              child: SizedBox(
                                height: 96,
                                child: Align(
                                  alignment: Alignment.topCenter,
                                  child: AnimatedSwitcher(
                                    duration: _crossfadeDur,
                                    transitionBuilder:
                                        (child, anim) =>
                                            FadeTransition(
                                      opacity: anim,
                                      child: Transform.translate(
                                        offset: Offset(
                                            0,
                                            _reduced
                                                ? 0
                                                : 3 *
                                                    (1.0 -
                                                        anim.value)),
                                        child: child,
                                      ),
                                    ),
                                    child: _statusWidget(),
                                  ),
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              );
              // Exit: the curtain lifts - the whole layer
              // fades on the ease-in curve and drifts up,
              // revealing the home already rendered beneath.
              return Opacity(
                opacity: (1.0 - s).clamp(0.0, 1.0),
                child: Transform.translate(
                  offset: Offset(0, _reduced ? 0 : -14 * s),
                  child: Transform.scale(
                    scale: _reduced ? 1.0 : 1.0 - 0.006 * s,
                    child: camada,
                  ),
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
/// is traced by the lime line (clockwise, [progresso] on the
/// eased trace), with the "V" revealed as the trace completes
/// and a small cursor at the lower right of the screen. This
/// scene exists only so the splash can animate the contour,
/// which a raster cannot do: as the trace completes, the
/// scene crossfades into the official raster mark
/// (assets/icon.png), which is the resting brand frame of
/// the splash.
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
    // Screen fill and the base contour, kept faint so the
    // travelling lime line reads as light on the contour.
    canvas.drawRRect(
      monitor,
      Paint()..color = MyTheme.vdPetrolDeep.withOpacity(0.45),
    );
    canvas.drawRRect(
      monitor,
      Paint()
        ..color = MyTheme.vdPetrolLight.withOpacity(0.32)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2,
    );
    // Stand: neck and base.
    final apoio = Paint()
      ..color = MyTheme.vdPetrolLight.withOpacity(0.32)
      ..strokeWidth = 2
      ..strokeCap = StrokeCap.round;
    canvas.drawLine(const Offset(66, 84), const Offset(66, 92), apoio);
    canvas.drawLine(const Offset(48, 95), const Offset(84, 95), apoio);
    // The "V", revealed by the trace with a slight settle
    // scale around the center of the screen.
    if (revelado > 0) {
      canvas.save();
      canvas.translate(66, 44);
      final esc = 0.96 + 0.04 * revelado;
      canvas.scale(esc, esc);
      canvas.translate(-66, -44);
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
      canvas.restore();
    }
    // The lime trace over the monitor contour, clockwise.
    if (progresso > 0) {
      final contorno = Path()..addRRect(monitor);
      final traco = Paint()
        ..color = MyTheme.vdLime
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.5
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

/// One thin track with a lime segment sweeping through it:
/// the indeterminate indicator of the splash (no measurable
/// progress, no percentage). The segment eases in and out
/// across the track and back, in the restrained language of
/// the reference utilities - no bouncing dots, no glow.
class _VdIndicadorPainter extends CustomPainter {
  final double t;
  final bool ativo;

  _VdIndicadorPainter(this.t, this.ativo);

  @override
  void paint(Canvas canvas, Size size) {
    const y = 6.0;
    const x0 = 2.0;
    const largura = 52.0;
    const seg = 20.0;
    final trilho = RRect.fromRectAndRadius(
      Rect.fromLTWH(x0, y - 1.5, largura, 3),
      const Radius.circular(1.5),
    );
    canvas.drawRRect(
      trilho,
      Paint()..color = MyTheme.vdPetrolLight.withOpacity(0.85),
    );
    if (!ativo) {
      return;
    }
    final x = x0 - seg + (largura + seg) * t;
    final segmento = RRect.fromRectAndRadius(
      Rect.fromLTWH(x, y - 1.5, seg, 3),
      const Radius.circular(1.5),
    );
    canvas.save();
    canvas.clipRRect(trilho);
    canvas.drawRRect(
      segmento,
      Paint()..color = MyTheme.vdLime,
    );
    canvas.restore();
  }

  @override
  bool shouldRepaint(_VdIndicadorPainter oldDelegate) =>
      oldDelegate.t != t || oldDelegate.ativo != ativo;
}
