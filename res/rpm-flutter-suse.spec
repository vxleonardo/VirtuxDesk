Name:       virtuxdesk
Version:    1.5.5
Release:    0
Summary:    RPM package
License:    GPL-3.0
URL:        https://github.com/virtuxtech
Vendor:     VirtuxDesk
Requires:   gtk3 libxcb1 libXfixes3 alsa-utils libXtst6 libva2 gstreamer-plugins-base gstreamer-plugin-pipewire
Recommends: libayatana-appindicator3-1 xdotool libdrm.so.2()(64bit) libEGL.so.1()(64bit) libGLESv2.so.2()(64bit)
Provides:   libdesktop_drop_plugin.so()(64bit), libdesktop_multi_window_plugin.so()(64bit), libfile_selector_linux_plugin.so()(64bit), libflutter_custom_cursor_plugin.so()(64bit), libflutter_linux_gtk.so()(64bit), libscreen_retriever_plugin.so()(64bit), libtray_manager_plugin.so()(64bit), liburl_launcher_linux_plugin.so()(64bit), libwindow_manager_plugin.so()(64bit), libwindow_size_plugin.so()(64bit), libtexture_rgba_renderer_plugin.so()(64bit)
# libdrmtap is dlopen-ed by the root service only when DRM capture is on, and falls back if it cannot
# load, so its own dependencies (newer glibc, EGL, libdrm) must not become requirements of the package.
%global __requires_exclude_from ^/usr/lib/virtuxdesk/.*$
%global __provides_exclude_from ^/usr/lib/virtuxdesk/.*$

# https://docs.fedoraproject.org/en-US/packaging-guidelines/Scriptlets/

%description
The best open-source remote desktop client software, written in Rust.

%prep
# we have no source, so nothing here

%build
# we have no source, so nothing here

# %global __python %{__python3}

%install

mkdir -p "%{buildroot}/usr/share/virtuxdesk" && cp -r ${HBB}/flutter/build/linux/x64/release/bundle/* -t "%{buildroot}/usr/share/virtuxdesk"
mkdir -p "%{buildroot}/usr/bin"
install -Dm 644 $HBB/res/virtuxdesk.service -t "%{buildroot}/usr/share/virtuxdesk/files"
install -Dm 644 $HBB/res/virtuxdesk.desktop -t "%{buildroot}/usr/share/virtuxdesk/files"
install -Dm 644 $HBB/res/virtuxdesk-link.desktop -t "%{buildroot}/usr/share/virtuxdesk/files"
install -Dm 644 $HBB/res/virtuxdesk-link-legacy.desktop -t "%{buildroot}/usr/share/virtuxdesk/files"
install -Dm 644 $HBB/res/128x128@2x.png "%{buildroot}/usr/share/icons/hicolor/256x256/apps/virtuxdesk.png"
install -Dm 644 $HBB/res/scalable.svg "%{buildroot}/usr/share/icons/hicolor/scalable/apps/virtuxdesk.svg"
mkdir -p "%{buildroot}/usr/lib/virtuxdesk"
so=$(find "${DRMTAP_PREBUILT_DIR:-${HBB}/third_party/libdrmtap/build-pkg}" -maxdepth 1 -type f -name 'libdrmtap.so.0.*' 2>/dev/null || true)
if [ -n "$so" ]; then install -Dm 755 "$so" -t "%{buildroot}/usr/lib/virtuxdesk"; ln -s "$(basename "$so")" "%{buildroot}/usr/lib/virtuxdesk/libdrmtap.so.0"; fi

%files
/usr/share/virtuxdesk/*
/usr/lib/virtuxdesk
/usr/share/virtuxdesk/files/virtuxdesk.service
/usr/share/icons/hicolor/256x256/apps/virtuxdesk.png
/usr/share/icons/hicolor/scalable/apps/virtuxdesk.svg
/usr/share/virtuxdesk/files/virtuxdesk.desktop
/usr/share/virtuxdesk/files/virtuxdesk-link.desktop
/usr/share/virtuxdesk/files/virtuxdesk-link-legacy.desktop

%changelog
# let's skip this for now

%pre
# can do something for centos7
case "$1" in
  1)
    # for install
  ;;
  2)
    # for upgrade
    systemctl stop virtuxdesk || true
  ;;
esac

%post
cp /usr/share/virtuxdesk/files/virtuxdesk.service /etc/systemd/system/virtuxdesk.service
cp /usr/share/virtuxdesk/files/virtuxdesk.desktop /usr/share/applications/
cp /usr/share/virtuxdesk/files/virtuxdesk-link.desktop /usr/share/applications/
cp /usr/share/virtuxdesk/files/virtuxdesk-link-legacy.desktop /usr/share/applications/
ln -sf /usr/share/virtuxdesk/virtuxdesk /usr/bin/virtuxdesk
systemctl daemon-reload
systemctl enable virtuxdesk
systemctl start virtuxdesk
update-desktop-database

%preun
case "$1" in
  0)
    # for uninstall
    systemctl stop virtuxdesk || true
    systemctl disable virtuxdesk || true
    rm /etc/systemd/system/virtuxdesk.service || true
  ;;
  1)
    # for upgrade
  ;;
esac

%postun
case "$1" in
  0)
    # for uninstall
    rm /usr/bin/virtuxdesk || true
    rmdir /usr/lib/virtuxdesk || true
    rmdir /usr/local/rustdesk || true
    rmdir /usr/share/virtuxdesk || true
    rm /usr/share/applications/virtuxdesk.desktop || true
    rm /usr/share/applications/virtuxdesk-link.desktop || true
    rm /usr/share/applications/virtuxdesk-link-legacy.desktop || true
    update-desktop-database
  ;;
  1)
    # for upgrade
    rmdir /usr/lib/virtuxdesk || true
    rmdir /usr/local/rustdesk || true
  ;;
esac
