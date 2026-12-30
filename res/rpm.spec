Name:       virtuxdesk
Version:    1.5.5
Release:    0
Summary:    RPM package
License:    GPL-3.0
URL:        https://github.com/virtuxtech
Vendor:     VirtuxDesk
Requires:   gtk3 libxcb libXfixes alsa-lib libva2 gstreamer1-plugins-base
Recommends: libayatana-appindicator-gtk3 libxdo

# https://docs.fedoraproject.org/en-US/packaging-guidelines/Scriptlets/

%description
The best open-source remote desktop client software, written in Rust.

%prep
# we have no source, so nothing here

%build
# we have no source, so nothing here

%global __python %{__python3}

%install
mkdir -p %{buildroot}/usr/bin/
mkdir -p %{buildroot}/usr/share/virtuxdesk/
mkdir -p %{buildroot}/usr/share/virtuxdesk/files/
mkdir -p %{buildroot}/usr/share/icons/hicolor/256x256/apps/
mkdir -p %{buildroot}/usr/share/icons/hicolor/scalable/apps/
install -m 755 $HBB/target/release/virtuxdesk %{buildroot}/usr/bin/virtuxdesk
install $HBB/libsciter-gtk.so %{buildroot}/usr/share/virtuxdesk/libsciter-gtk.so
install $HBB/res/virtuxdesk.service %{buildroot}/usr/share/virtuxdesk/files/
install $HBB/res/128x128@2x.png %{buildroot}/usr/share/icons/hicolor/256x256/apps/virtuxdesk.png
install $HBB/res/scalable.svg %{buildroot}/usr/share/icons/hicolor/scalable/apps/virtuxdesk.svg
install $HBB/res/virtuxdesk.desktop %{buildroot}/usr/share/virtuxdesk/files/
install $HBB/res/virtuxdesk-link.desktop %{buildroot}/usr/share/virtuxdesk/files/
install $HBB/res/virtuxdesk-link-legacy.desktop %{buildroot}/usr/share/virtuxdesk/files/

%files
/usr/bin/virtuxdesk
/usr/share/virtuxdesk/libsciter-gtk.so
/usr/share/virtuxdesk/files/virtuxdesk.service
/usr/share/icons/hicolor/256x256/apps/virtuxdesk.png
/usr/share/icons/hicolor/scalable/apps/virtuxdesk.svg
/usr/share/virtuxdesk/files/virtuxdesk.desktop
/usr/share/virtuxdesk/files/virtuxdesk-link.desktop
/usr/share/virtuxdesk/files/virtuxdesk-link-legacy.desktop
/usr/share/virtuxdesk/files/__pycache__/*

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
    rm /usr/share/applications/virtuxdesk.desktop || true
    rm /usr/share/applications/virtuxdesk-link.desktop || true
    rm /usr/share/applications/virtuxdesk-link-legacy.desktop || true
    update-desktop-database
  ;;
  1)
    # for upgrade
  ;;
esac
