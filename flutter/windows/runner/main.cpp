#include <flutter/dart_project.h>
#include <flutter/flutter_view_controller.h>
#include <tchar.h>
#include <uni_links_desktop/uni_links_desktop_plugin.h>
#include <windows.h>

#include <algorithm>
#include <iostream>

#include "win32_desktop.h"
#include "flutter_window.h"
#include "utils.h"
#include "service_control.h"

typedef char** (*FUNC_VIRTUXDESK_CORE_MAIN)(int*);
typedef void (*FUNC_VIRTUXDESK_FREE_ARGS)( char**, int);
typedef int (*FUNC_VIRTUXDESK_GET_APP_NAME)(wchar_t*, int);
typedef int (*FUNC_VIRTUXDESK_IS_DISABLE_INSTALLATION)();
/// Note: `--server`, `--service` are already handled in [core_main.rs].
const std::vector<std::string> parameters_white_list = {"--install", "--cm"};

const wchar_t* getWindowClassName();

int APIENTRY wWinMain(_In_ HINSTANCE instance, _In_opt_ HINSTANCE prev,
                      _In_ wchar_t *command_line, _In_ int show_command)
{
  if (auto result = service_control::HandleCommand(command_line)) {
    return static_cast<int>(*result);
  }
  HINSTANCE hInstance = LoadLibraryA("libvirtuxdesk.dll");
  if (!hInstance)
  {
    std::cout << "Failed to load libvirtuxdesk.dll." << std::endl;
    return EXIT_FAILURE;
  }
  FUNC_VIRTUXDESK_CORE_MAIN virtuxdesk_core_main =
      (FUNC_VIRTUXDESK_CORE_MAIN)GetProcAddress(hInstance, "virtuxdesk_core_main_args");
  if (!virtuxdesk_core_main)
  {
    std::cout << "Failed to get virtuxdesk_core_main." << std::endl;
    return EXIT_FAILURE;
  }
  FUNC_VIRTUXDESK_FREE_ARGS free_c_args =
      (FUNC_VIRTUXDESK_FREE_ARGS)GetProcAddress(hInstance, "free_c_args");
  if (!free_c_args)
  {
    std::cout << "Failed to get free_c_args." << std::endl;
    return EXIT_FAILURE;
  }
  std::vector<std::string> command_line_arguments =
      GetCommandLineArguments();
  // Remove possible trailing whitespace from command line arguments
  for (auto& argument : command_line_arguments) {
    argument.erase(argument.find_last_not_of(" \n\r\t"));
  }

  int args_len = 0;
  char** c_args = virtuxdesk_core_main(&args_len);
  if (!c_args)
  {
    std::string args_str = "";
    for (const auto& argument : command_line_arguments) {
      args_str += (argument + " ");
    }
    // std::cout << "Virtux Desk [" << args_str << "], core returns false, exiting without launching Flutter app." << std::endl;
    return EXIT_SUCCESS;
  }
  std::vector<std::string> rust_args(c_args, c_args + args_len);
  free_c_args(c_args, args_len);
  FUNC_VIRTUXDESK_IS_DISABLE_INSTALLATION virtuxdesk_is_disable_installation =
      (FUNC_VIRTUXDESK_IS_DISABLE_INSTALLATION)GetProcAddress(hInstance, "virtuxdesk_is_disable_installation");
  bool is_disable_installation =
      virtuxdesk_is_disable_installation && virtuxdesk_is_disable_installation() != 0;
  const auto installParam = std::string("--install");
  // Flutter reads the original process command line, not only rust_args, so
  // remove the `--install` injected by the portable wrapper here as well. This
  // also lets `no-install.exe` continue as a portable app when installation is
  // disabled. See: https://github.com/rustdesk/rustdesk-server-pro/issues/991#issuecomment-4978376890
  if (is_disable_installation) {
    command_line_arguments.erase(
        std::remove(command_line_arguments.begin(),
                    command_line_arguments.end(),
                    installParam),
        command_line_arguments.end());
  }

  // Virtux Desk: fallback display name for the window titles. The
  // running name comes from the core (get_virtuxdesk_app_name) below;
  // this literal only applies if that call is unavailable.
  std::wstring app_name = L"Virtux Desk";
  FUNC_VIRTUXDESK_GET_APP_NAME get_virtuxdesk_app_name = (FUNC_VIRTUXDESK_GET_APP_NAME)GetProcAddress(hInstance, "get_virtuxdesk_app_name");
  if (get_virtuxdesk_app_name) {
    wchar_t app_name_buffer[512] = {0};
    if (get_virtuxdesk_app_name(app_name_buffer, 512) == 0) {
      app_name = std::wstring(app_name_buffer);
    }
  }

  // Uri links dispatch
  HWND hwnd = ::FindWindowW(getWindowClassName(), app_name.c_str());
  if (hwnd != NULL) {
    // Allow multiple flutter instances when being executed by parameters
    // contained in whitelists.
    bool allow_multiple_instances = false;
    for (auto& whitelist_param : parameters_white_list) {
      allow_multiple_instances =
          allow_multiple_instances ||
          std::find(command_line_arguments.begin(),
                    command_line_arguments.end(),
                    whitelist_param) != command_line_arguments.end();
    }
    if (!allow_multiple_instances) {
      if (!command_line_arguments.empty()) {
        // The process launched by the browser owns the foreground permission.
        // Transfer it to the existing Virtux Desk process before dispatching the
        // URI so that it can bring an existing session to the foreground.
        DWORD pid = 0;
        ::GetWindowThreadProcessId(hwnd, &pid);
        if (pid != 0) {
          ::AllowSetForegroundWindow(pid);
        }
        // Dispatch command line arguments
        DispatchToUniLinksDesktop(hwnd);
      } else {
        // Not called with arguments, or just open the app shortcut on desktop.
        // So we just show the main window instead.
        ::ShowWindow(hwnd, SW_NORMAL);
        ::SetForegroundWindow(hwnd);
      }
      return EXIT_FAILURE;
    }
  }

  // Attach to console when present (e.g., 'flutter run') or create a
  // new console when running with a debugger.
  if (!::AttachConsole(ATTACH_PARENT_PROCESS) && ::IsDebuggerPresent())
  {
    CreateAndAttachConsole();
  }

  // Initialize COM, so that it is available for use in the library and/or
  // plugins.
  ::CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);

  flutter::DartProject project(L"data");
  // connection manager hide icon from taskbar
  bool is_cm_page = false;
  auto cmParam = std::string("--cm");
  if (!command_line_arguments.empty() && command_line_arguments.front().compare(0, cmParam.size(), cmParam.c_str()) == 0) {
    is_cm_page = true;
  }
  bool is_install_page = false;
  if (!command_line_arguments.empty() && command_line_arguments.front().compare(0, installParam.size(), installParam.c_str()) == 0) {
    is_install_page = true;
  }

  command_line_arguments.insert(command_line_arguments.end(), rust_args.begin(), rust_args.end());
  project.set_dart_entrypoint_arguments(std::move(command_line_arguments));

  FlutterWindow window(project);

  // Get primary monitor's work area.
  Win32Window::Point workarea_origin(0, 0);
  Win32Window::Size workarea_size(0, 0);

  Win32Desktop::GetWorkArea(workarea_origin, workarea_size);

  // Compute window bounds for default main window position: (10, 10) x(800, 600)
  Win32Window::Point relative_origin(10, 10);

  Win32Window::Point origin(workarea_origin.x + relative_origin.x, workarea_origin.y + relative_origin.y);
  // Virtux Desk: the main window opens wide by default (1280x800) so the
  // full sidebar and the side-by-side cards show on first run. This is
  // only the creation size used when no window geometry was saved;
  // saved geometry is restored by the Dart side and always wins.
  // FitToWorkArea below clamps the size on smaller screens. The
  // connection manager and install windows keep the compact 800x600
  // creation size (their Dart sides manage their own sizes).
  Win32Window::Size size =
      (is_cm_page || is_install_page) ? Win32Window::Size(800u, 600u)
                                      : Win32Window::Size(1280u, 800u);

  if (!is_cm_page && !is_install_page) {
    // Virtux Desk (centralizacao na abertura, 22/12/2026):
    // the main window is CREATED centered on the primary
    // monitor's work area, so the very first frame (the
    // splash) already appears in the middle of the screen -
    // the old (10, 10) origin made the app open glued to the
    // top-left corner. This is only the default placement: a
    // saved position is restored afterwards by the Dart side
    // (restoreWindowPosition), and only when it still lies
    // on a connected screen.
    const unsigned int dx = workarea_size.width > size.width
                                ? (workarea_size.width - size.width) / 2
                                : 0;
    const unsigned int dy = workarea_size.height > size.height
                                ? (workarea_size.height - size.height) / 2
                                : 0;
    origin.x = workarea_origin.x + dx;
    origin.y = workarea_origin.y + dy;
  }

  // Fit the window to the monitor's work area.
  Win32Desktop::FitToWorkArea(origin, size);

  std::wstring window_title;
  if (is_cm_page) {
    window_title = app_name + L" - Connection Manager";
  } else if (is_install_page) {
    window_title = app_name + L" - Install";
  } else {
    window_title = app_name;
  }
  if (!window.CreateAndShow(window_title, origin, size, !is_cm_page)) {
      return EXIT_FAILURE;
  }
  window.SetQuitOnClose(true);

  ::MSG msg;
  while (::GetMessage(&msg, nullptr, 0, 0))
  {
    ::TranslateMessage(&msg);
    ::DispatchMessage(&msg);
  }

  ::CoUninitialize();
  return EXIT_SUCCESS;
}
