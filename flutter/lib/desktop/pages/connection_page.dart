// main window right pane

import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_hbb/common/widgets/connection_page_title.dart';
import 'package:lucide_icons_flutter/lucide_icons.dart';
import 'package:flutter_hbb/consts.dart';
import 'package:flutter_hbb/desktop/widgets/popup_menu.dart';
import 'package:flutter_hbb/models/state_model.dart';
import 'package:get/get.dart';
import 'package:url_launcher/url_launcher_string.dart';
import 'package:window_manager/window_manager.dart';
import 'package:flutter_hbb/models/peer_model.dart';

import '../../common.dart';
import '../../common/formatter/id_formatter.dart';
import '../../common/widgets/peer_tab_page.dart';
import '../../common/widgets/autocomplete.dart';
import '../../models/platform_model.dart';
import '../../desktop/widgets/material_mod_popup_menu.dart' as mod_menu;

class OnlineStatusWidget extends StatefulWidget {
  const OnlineStatusWidget({Key? key, this.onSvcStatusChanged})
      : super(key: key);

  final VoidCallback? onSvcStatusChanged;

  @override
  State<OnlineStatusWidget> createState() => _OnlineStatusWidgetState();
}

/// State for the connection page.
class _OnlineStatusWidgetState extends State<OnlineStatusWidget> {
  final _svcStopped = Get.find<RxBool>(tag: 'stop-service');
  final _svcIsUsingPublicServer = true.obs;
  Timer? _updateTimer;

  double get em => 14.0;
  double? get height => bind.isIncomingOnly() ? null : em * 3;

  void onUsePublicServerGuide() {
    const url = "https://github.com/virtuxtech";
    canLaunchUrlString(url).then((can) {
      if (can) {
        launchUrlString(url);
      }
    });
  }

  @override
  void initState() {
    super.initState();
    _updateTimer = periodic_immediate(Duration(seconds: 1), () async {
      updateStatus();
    });
  }

  @override
  void dispose() {
    _updateTimer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final isIncomingOnly = bind.isIncomingOnly();
    startServiceWidget() => Offstage(
          offstage: !_svcStopped.value,
          child: InkWell(
                  onTap: () async {
                    await start_service(true);
                  },
                  child: Text(translate("Start service"),
                      style: TextStyle(
                          decoration: TextDecoration.underline, fontSize: em)))
              .marginOnly(left: em),
        );

    setupServerWidget() => Flexible(
          child: Offstage(
            offstage: !(!_svcStopped.value &&
                stateGlobal.svcStatus.value == SvcStatus.ready &&
                _svcIsUsingPublicServer.value),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.center,
              children: [
                Text(', ', style: TextStyle(fontSize: em)),
                Flexible(
                  child: InkWell(
                    onTap: onUsePublicServerGuide,
                    child: Row(
                      children: [
                        Flexible(
                          child: Text(
                            translate('setup_server_tip'),
                            style: TextStyle(
                                decoration: TextDecoration.underline,
                                fontSize: em),
                          ),
                        ),
                      ],
                    ),
                  ),
                )
              ],
            ),
          ),
        );

    basicWidget() => Row(
          crossAxisAlignment: CrossAxisAlignment.center,
          children: [
            Container(
              height: 8,
              width: 8,
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(4),
                color: _svcStopped.value ||
                        stateGlobal.svcStatus.value == SvcStatus.connecting
                    ? kColorWarn
                    : (stateGlobal.svcStatus.value == SvcStatus.ready
                        ? Color.fromARGB(255, 50, 190, 166)
                        : Color.fromARGB(255, 224, 79, 95)),
              ),
            ).marginSymmetric(horizontal: em),
            Container(
              width: isIncomingOnly ? 226 : null,
              child: _buildConnStatusMsg(),
            ),
            // stop
            if (!isIncomingOnly) startServiceWidget(),
            // ready && public
            // No need to show the guide if is custom client.
            if (!isIncomingOnly) setupServerWidget(),
          ],
        );

    return Container(
      height: height,
      child: Obx(() => isIncomingOnly
          ? Column(
              children: [
                basicWidget(),
                Align(
                        child: startServiceWidget(),
                        alignment: Alignment.centerLeft)
                    .marginOnly(top: 2.0, left: 22.0),
              ],
            )
          : basicWidget()),
    ).paddingOnly(right: isIncomingOnly ? 8 : 0);
  }

  _buildConnStatusMsg() {
    widget.onSvcStatusChanged?.call();
    return Text(
      _svcStopped.value
          ? translate("Service is not running")
          : stateGlobal.svcStatus.value == SvcStatus.connecting
              ? translate("connecting_status")
              : stateGlobal.svcStatus.value == SvcStatus.notReady
                  ? translate("not_ready_status")
                  : translate('Ready'),
      style: TextStyle(fontSize: em),
    );
  }

  updateStatus() async {
    final status =
        jsonDecode(await bind.mainGetConnectStatus()) as Map<String, dynamic>;
    final statusNum = status['status_num'] as int;
    if (statusNum == 0) {
      stateGlobal.svcStatus.value = SvcStatus.connecting;
    } else if (statusNum == -1) {
      stateGlobal.svcStatus.value = SvcStatus.notReady;
    } else if (statusNum == 1) {
      stateGlobal.svcStatus.value = SvcStatus.ready;
    } else {
      stateGlobal.svcStatus.value = SvcStatus.notReady;
    }
    _svcIsUsingPublicServer.value = await bind.mainIsUsingPublicServer();
    try {
      stateGlobal.videoConnCount.value = status['video_conn_count'] as int;
    } catch (_) {}
  }
}

/// Connection page for connecting to a remote peer.
class ConnectionPage extends StatefulWidget {
  const ConnectionPage({Key? key}) : super(key: key);

  @override
  State<ConnectionPage> createState() => _ConnectionPageState();
}

/// State for the connection page.
class _ConnectionPageState extends State<ConnectionPage>
    with SingleTickerProviderStateMixin, WindowListener {
  bool isWindowMinimized = false;

  @override
  void initState() {
    super.initState();
    windowManager.addListener(this);
  }

  @override
  void dispose() {
    windowManager.removeListener(this);
    super.dispose();
  }

  @override
  void onWindowEvent(String eventName) {
    super.onWindowEvent(eventName);
    if (eventName == 'minimize') {
      isWindowMinimized = true;
    } else if (eventName == 'maximize' || eventName == 'restore') {
      if (isWindowMinimized && isWindows) {
        // windows can't update when minimized.
        Get.forceAppUpdate();
      }
      isWindowMinimized = false;
    }
  }

  @override
  void onWindowEnterFullScreen() {
    // Remove edge border by setting the value to zero.
    stateGlobal.resizeEdgeSize.value = 0;
  }

  @override
  void onWindowLeaveFullScreen() {
    // Restore edge border to default edge size.
    stateGlobal.resizeEdgeSize.value = stateGlobal.isMaximized.isTrue
        ? kMaximizeEdgeSize
        : windowResizeEdgeSize;
  }

  @override
  void onWindowClose() {
    super.onWindowClose();
    bind.mainOnMainWindowClose();
  }

  @override
  Widget build(BuildContext context) {
    final isOutgoingOnly = bind.isOutgoingOnly();
    return Column(
      children: [
        Expanded(
            child: Column(
          children: [
            Row(
              children: [
                Flexible(child: RemoteIdConnectCard()),
              ],
            ).marginOnly(top: 22),
            SizedBox(height: 12),
            Divider().paddingOnly(right: 12),
            Expanded(child: PeerTabPage()),
          ],
        ).paddingOnly(left: 12.0)),
        if (!isOutgoingOnly) const Divider(height: 1),
        if (!isOutgoingOnly) OnlineStatusWidget()
      ],
    );
  }
}

/// Virtux Desk "New connection" card: remote ID input with history
/// (autocomplete), the Connect action and the split-button menu with the
/// other connection types (file transfer, view camera, terminal, TCP
/// tunneling, request approval). Used by the desktop home page.
class RemoteIdConnectCard extends StatefulWidget {
  const RemoteIdConnectCard({Key? key}) : super(key: key);

  @override
  State<RemoteIdConnectCard> createState() => _RemoteIdConnectCardState();
}

class _RemoteIdConnectCardState extends State<RemoteIdConnectCard> {
  /// Controller for the id input bar.
  final _idController = IDTextEditingController();

  final RxBool _idInputFocused = false.obs;
  final FocusNode _idFocusNode = FocusNode();
  final TextEditingController _idEditingController = TextEditingController();

  String selectedConnectionType = 'Connect';

  final AllPeersLoader _allPeersLoader = AllPeersLoader();

  // https://github.com/flutter/flutter/issues/157244
  Iterable<Peer> _autocompleteOpts = [];

  final _menuOpen = false.obs;
  // Virtux Desk (lote 23/12/2026, item 5): hover do card (sombra
  // suave animada, igual ao card Seu Dispositivo).
  final RxBool _vdCardHover = false.obs;
  Offset _menuOffset = Offset.zero;

  @override
  void initState() {
    super.initState();
    _allPeersLoader.init(setState);
    _idFocusNode.addListener(onFocusChanged);
    if (_idController.text.isEmpty) {
      WidgetsBinding.instance.addPostFrameCallback((_) async {
        final lastRemoteId = await bind.mainGetLastRemoteId();
        if (lastRemoteId != _idController.id) {
          setState(() {
            _idController.id = lastRemoteId;
          });
        }
      });
    }
    Get.put<TextEditingController>(_idEditingController);
    Get.put<IDTextEditingController>(_idController);
  }

  @override
  void dispose() {
    _idController.dispose();
    _allPeersLoader.clear();
    _idFocusNode.removeListener(onFocusChanged);
    _idFocusNode.dispose();
    _idEditingController.dispose();
    if (Get.isRegistered<IDTextEditingController>()) {
      Get.delete<IDTextEditingController>();
    }
    if (Get.isRegistered<TextEditingController>()) {
      Get.delete<TextEditingController>();
    }
    super.dispose();
  }

  void onFocusChanged() {
    _idInputFocused.value = _idFocusNode.hasFocus;
    if (_idFocusNode.hasFocus) {
      if (_allPeersLoader.needLoad) {
        _allPeersLoader.getAllPeers();
      }

      final textLength = _idEditingController.value.text.length;
      // Select all to facilitate removing text, just following the behavior of address input of chrome.
      _idEditingController.selection =
          TextSelection(baseOffset: 0, extentOffset: textLength);
    }
  }

  /// Callback for the connect button.
  /// Connects to the selected peer.
  void onConnect(
      {bool isFileTransfer = false,
      bool isViewCamera = false,
      bool isTerminal = false,
      bool isTcpTunneling = false}) {
    var id = _idController.id;
    connect(context, id,
        isFileTransfer: isFileTransfer,
        isViewCamera: isViewCamera,
        isTerminal: isTerminal,
        isTcpTunneling: isTcpTunneling);
  }

  /// Pastes a remote ID from the clipboard into the ID field.
  /// The ID formatter drops the grouping spaces, so an ID copied
  /// from the home screen, the CM panel or a message pastes clean.
  Future<void> _pasteRemoteId() async {
    final data = await Clipboard.getData(Clipboard.kTextPlain);
    final text = data?.text?.trim() ?? '';
    if (text.isEmpty) {
      showToast(translate('Clipboard is empty'));
      return;
    }
    setState(() {
      _idController.id = text;
      _idEditingController.text = _idController.text;
    });
  }

  /// Clears the remote ID field in one tap, so a wrong or
  /// pasted ID can be replaced without selecting all first.
  void _clearRemoteId() {
    setState(() {
      _idController.id = '';
      _idEditingController.clear();
    });
  }

  MenuEntrySubMenu<String> _requestApprovalMenu(BuildContext context) {
    MenuEntryButton<String> action(String title,
            {bool isFileTransfer = false,
            bool isViewCamera = false,
            bool isTerminal = false,
            bool isTcpTunneling = false}) =>
        MenuEntryButton<String>(
          childBuilder: (style) => Text(translate(title), style: style),
          proc: () => connect(context, _idController.id,
              loginMethod: 'request-approval',
              isFileTransfer: isFileTransfer,
              isViewCamera: isViewCamera,
              isTerminal: isTerminal,
              isTcpTunneling: isTcpTunneling),
          padding: EdgeInsets.symmetric(horizontal: kDesktopMenuPadding.left),
          dismissOnClicked: true,
        );

    return MenuEntrySubMenu<String>(
      text: translate('Request approval'),
      dismissParentOnCanceled: true,
      padding: EdgeInsets.symmetric(horizontal: kDesktopMenuPadding.left),
      arrowScale: MenuConfig.iconScale,
      entries: [
        action('Connect'),
        action('Transfer file', isFileTransfer: true),
        if (!isViewCameraMenuHidden()) action('View camera', isViewCamera: true),
        if (!isTerminalMenuHidden())
          action('${translate('Terminal')} (beta)', isTerminal: true),
        if (isDesktop && !isTcpTunnelingMenuHidden())
          action('TCP tunneling', isTcpTunneling: true),
      ],
    );
  }

  /// The split-button menu with the other connection types.
  void _showConnectOptionsMenu(BuildContext context) async {
    _menuOpen.value = true;
    final x = _menuOffset.dx;
    final y = _menuOffset.dy;
    await mod_menu
        .showMenu(
      context: context,
      position: RelativeRect.fromLTRB(x, y, x, y),
      items: [
        (
          'Transfer file',
          () => onConnect(isFileTransfer: true)
        ),
        if (!isViewCameraMenuHidden())
          (
            'View camera',
            () => onConnect(isViewCamera: true)
          ),
        if (!isTerminalMenuHidden())
          (
            '${translate('Terminal')} (beta)',
            () => onConnect(isTerminal: true)
          ),
        // `connect` routes this through the
        // desktop path only; the peer card gates
        // it the same way.
        if (isDesktop && !isTcpTunnelingMenuHidden())
          (
            'TCP tunneling',
            () => onConnect(isTcpTunneling: true)
          ),
      ]
          .map<MenuEntryBase<String>>(
              (e) => MenuEntryButton<String>(
                childBuilder: (TextStyle? style) =>
                    Text(
                  translate(e.$1),
                  style: style,
                ),
                proc: () => e.$2(),
                padding: EdgeInsets.symmetric(
                    horizontal:
                        kDesktopMenuPadding.left),
                dismissOnClicked: true,
              ))
          .followedBy([
            MenuEntryDivider<String>(),
            _requestApprovalMenu(context),
          ])
          .map((e) => e.build(
              context,
              const MenuConfig(
                  commonColor: CustomPopupMenuTheme
                      .commonColor,
                  height:
                      CustomPopupMenuTheme.height,
                  dividerHeight:
                      CustomPopupMenuTheme
                          .dividerHeight)))
          .expand((i) => i)
          .toList(),
      elevation: 8,
    )
        .then((_) {
      _menuOpen.value = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    // Virtux Desk (redesign da Home, 22/12/2026): o card de
    // conexao sai do gradiente petroleo e vira superficie do
    // tema (elevada no escuro, branca no claro) com borda no
    // token, igual ao card Seu Dispositivo.
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final titleColor = isDark ? MyTheme.vdTextOnDark : MyTheme.vdTextDark;
    final secondaryColor =
        isDark ? MyTheme.vdTextSecondaryOnDark : MyTheme.vdTextSecondary;
    return MouseRegion(
      onEnter: (_) => _vdCardHover.value = true,
      onExit: (_) => _vdCardHover.value = false,
      child: Obx(() => AnimatedContainer(
            duration: const Duration(milliseconds: 220),
            curve: const Cubic(0.16, 1, 0.3, 1),
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              color: isDark ? MyTheme.vdSurfaceElevated : MyTheme.vdSurface,
              borderRadius: const BorderRadius.all(Radius.circular(16)),
              border: Border.all(
                color: isDark ? MyTheme.vdBorderDark : MyTheme.vdBorder,
              ),
              boxShadow: _vdCardHover.value
                  ? [
                      BoxShadow(
                        color:
                            Colors.black.withOpacity(isDark ? 0.35 : 0.10),
                        blurRadius: 20,
                        offset: const Offset(0, 8),
                      ),
                    ]
                  : null,
            ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  translate('New Connection'),
                  style: TextStyle(
                    color: titleColor,
                    fontSize: 17,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ),
              Tooltip(
                waitDuration: const Duration(milliseconds: 350),
                message: translate("id_input_tip"),
                child: Icon(
                  LucideIcons.circleHelp,
                  size: 16,
                  color: secondaryColor,
                ),
              ),
            ],
          ).marginOnly(bottom: 14),
          // Campo unico de conexao: busca por ID, nome e
          // dispositivos conhecidos (o autocomplete sobre
          // AllPeersLoader que ja existia) e conecta. Sem o
          // rotulo separado de antes: o icone de busca e o
          // placeholder dizem o que o campo faz.
          Obx(() => Container(
            decoration: BoxDecoration(
              color: isDark ? MyTheme.vdDarkSurface : MyTheme.vdContentBg,
              borderRadius: BorderRadius.circular(12),
              border: Border.all(
                color: _idInputFocused.value
                    ? (isDark ? MyTheme.vdLime : MyTheme.vdPetrol)
                    : (isDark ? MyTheme.vdBorderDark : MyTheme.vdBorder),
                width: _idInputFocused.value ? 1.5 : 1,
              ),
            ),
            child: RawAutocomplete<Peer>(
              optionsBuilder: (TextEditingValue textEditingValue) {
                if (textEditingValue.text == '') {
                  _autocompleteOpts = const Iterable<Peer>.empty();
                } else if (_allPeersLoader.peers.isEmpty &&
                    !_allPeersLoader.isPeersLoaded) {
                  Peer emptyPeer = Peer(
                    id: '',
                    username: '',
                    hostname: '',
                    alias: '',
                    platform: '',
                    tags: [],
                    hash: '',
                    password: '',
                    forceAlwaysRelay: false,
                    rdpPort: '',
                    rdpUsername: '',
                    loginName: '',
                    device_group_name: '',
                    note: '',
                  );
                  _autocompleteOpts = [emptyPeer];
                } else {
                  String textWithoutSpaces =
                      textEditingValue.text.replaceAll(" ", "");
                  if (int.tryParse(textWithoutSpaces) != null) {
                    textEditingValue = TextEditingValue(
                      text: textWithoutSpaces,
                      selection: textEditingValue.selection,
                    );
                  }
                  String textToFind = textEditingValue.text.toLowerCase();
                  _autocompleteOpts = _allPeersLoader.peers
                      .where((peer) =>
                          peer.id.toLowerCase().contains(textToFind) ||
                          peer.username
                              .toLowerCase()
                              .contains(textToFind) ||
                          peer.hostname
                              .toLowerCase()
                              .contains(textToFind) ||
                          peer.alias.toLowerCase().contains(textToFind))
                      .toList();
                  _allPeersLoader.queryOnlines(_autocompleteOpts);
                }
                return _autocompleteOpts;
              },
              focusNode: _idFocusNode,
              textEditingController: _idEditingController,
              fieldViewBuilder: (
                BuildContext context,
                TextEditingController fieldTextEditingController,
                FocusNode fieldFocusNode,
                VoidCallback onFieldSubmitted,
              ) {
                updateTextAndPreserveSelection(
                    fieldTextEditingController, _idController.text);
                return Obx(() => TextField(
                      autocorrect: false,
                      enableSuggestions: false,
                      keyboardType: TextInputType.visiblePassword,
                      focusNode: fieldFocusNode,
                      style: TextStyle(
                        fontFamily: MyTheme.vdFontFamily,
                        fontFeatures: const [FontFeature('tnum')],
                        fontSize: 18,
                        height: 1.4,
                        color: titleColor,
                      ),
                      maxLines: 1,
                      cursorColor: titleColor,
                      decoration: InputDecoration(
                          filled: false,
                          counterText: '',
                          prefixIcon: Icon(
                            LucideIcons.search,
                            size: 20,
                            color: secondaryColor,
                          ),
                          border: InputBorder.none,
                          enabledBorder: InputBorder.none,
                          focusedBorder: InputBorder.none,
                          suffixIcon: ValueListenableBuilder<
                              TextEditingValue>(
                            valueListenable: fieldTextEditingController,
                            builder: (context, value, child) => Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                if (value.text.isNotEmpty)
                                  IconButton(
                                    icon: Icon(LucideIcons.x,
                                        size: 20, color: secondaryColor),
                                    tooltip: translate('Clear'),
                                    onPressed: _clearRemoteId,
                                  ),
                                IconButton(
                                  icon: Icon(LucideIcons.clipboardPaste,
                                      size: 20, color: secondaryColor),
                                  tooltip: translate('Paste'),
                                  onPressed: _pasteRemoteId,
                                ),
                              ],
                            ),
                          ),
                          hintText: _idInputFocused.value
                              ? null
                              : translate(
                                  'Connect by ID, name or known device'),
                          hintStyle: TextStyle(
                            color: secondaryColor,
                            fontSize: 15,
                          ),
                          contentPadding: const EdgeInsets.symmetric(
                              horizontal: 16, vertical: 12)),
                      controller: fieldTextEditingController,
                      inputFormatters: [IDTextInputFormatter()],
                      onChanged: (v) {
                        _idController.id = v;
                      },
                      onSubmitted: (_) {
                        onConnect();
                      },
                    ).workaroundFreezeLinuxMint());
              },
              onSelected: (option) {
                setState(() {
                  _idController.id = option.id;
                  FocusScope.of(context).unfocus();
                });
              },
              optionsViewBuilder: (BuildContext context,
                  AutocompleteOnSelected<Peer> onSelected,
                  Iterable<Peer> options) {
                options = _autocompleteOpts;
                double maxHeight = options.length * 50;
                if (options.length == 1) {
                  maxHeight = 52;
                } else if (options.length == 3) {
                  maxHeight = 146;
                } else if (options.length == 4) {
                  maxHeight = 193;
                }
                maxHeight = maxHeight.clamp(0, 200);

                return Align(
                  alignment: Alignment.topLeft,
                  child: Container(
                      decoration: BoxDecoration(
                        boxShadow: [
                          BoxShadow(
                            color: Colors.black.withOpacity(0.3),
                            blurRadius: 5,
                            spreadRadius: 1,
                          ),
                        ],
                      ),
                      child: ClipRRect(
                          borderRadius: BorderRadius.circular(12),
                          child: Material(
                            elevation: 4,
                            child: ConstrainedBox(
                              constraints: BoxConstraints(
                                maxHeight: maxHeight,
                                maxWidth: 319,
                              ),
                              child: _allPeersLoader.peers.isEmpty &&
                                      !_allPeersLoader.isPeersLoaded
                                  ? Container(
                                      height: 80,
                                      child: Center(
                                        child: CircularProgressIndicator(
                                          strokeWidth: 2,
                                        ),
                                      ))
                                  : Padding(
                                      padding:
                                          const EdgeInsets.only(top: 5),
                                      child: ListView(
                                        children: options
                                            .map((peer) =>
                                                AutocompletePeerTile(
                                                    onSelect: () =>
                                                        onSelected(peer),
                                                    peer: peer))
                                            .toList(),
                                      ),
                                    ),
                            ),
                          ))),
                );
              },
            ),
          )),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(
                child: SizedBox(
                  height: 48,
                  child: ElevatedButton(
                    // Virtux Desk premium: subtle hover/press feedback
                    // on the lime; the button animates the color change
                    // itself. Same shape, colors and behavior.
                    style: ButtonStyle(
                      backgroundColor:
                          MaterialStateProperty.resolveWith((states) {
                        if (states.contains(MaterialState.pressed)) {
                          return MyTheme.vdLime.withOpacity(0.8);
                        }
                        if (states.contains(MaterialState.hovered)) {
                          return MyTheme.vdLime.withOpacity(0.9);
                        }
                        return MyTheme.vdLime;
                      }),
                      foregroundColor: const MaterialStatePropertyAll(
                          MyTheme.vdPetrolDeep),
                      elevation: const MaterialStatePropertyAll(0),
                      shape: const MaterialStatePropertyAll(
                        RoundedRectangleBorder(
                          borderRadius: BorderRadius.only(
                            topLeft: Radius.circular(12),
                            bottomLeft: Radius.circular(12),
                          ),
                        ),
                      ),
                    ),
                    onPressed: () {
                      onConnect();
                    },
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        const Icon(LucideIcons.arrowRight, size: 20),
                        const SizedBox(width: 8),
                        Text(
                          translate("Connect"),
                          style: const TextStyle(
                            fontSize: 16,
                            fontWeight: FontWeight.w600,
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
              Container(
                height: 48,
                width: 44,
                decoration: BoxDecoration(
                  color: MyTheme.vdLime,
                  border: Border(
                    left: BorderSide(
                      color: MyTheme.vdPetrolDeep.withOpacity(0.3),
                      width: 1,
                    ),
                  ),
                  borderRadius: const BorderRadius.only(
                    topRight: Radius.circular(12),
                    bottomRight: Radius.circular(12),
                  ),
                ),
                child: InkWell(
                  borderRadius: const BorderRadius.only(
                    topRight: Radius.circular(12),
                    bottomRight: Radius.circular(12),
                  ),
                  onTapDown: (e) {
                    _menuOffset = e.globalPosition;
                  },
                  onTap: () => _showConnectOptionsMenu(context),
                  child: Obx(() => _menuOpen.value
                      ? Transform.rotate(
                          angle: pi,
                          child: const Icon(LucideIcons.chevronDown,
                              size: 22, color: MyTheme.vdPetrolDeep),
                        )
                      : const Icon(LucideIcons.chevronDown,
                          size: 22, color: MyTheme.vdPetrolDeep)),
                ),
              ),
            ],
          ),
        ],
          ))),
    );
  }
}
