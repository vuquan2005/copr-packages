%define _fortify_level 2

%define         pkgname             scrcpy
%global         forgeurl            https://github.com/Genymobile/%{pkgname}
Version:        5.2

%forgemeta

Name:           %{pkgname}
Release:        1%{?dist}
Summary:        Display and control your Android device
License:        ASL 2.0

URL:            %{forgeurl}
Source0:        %{forgesource}
Source1:        https://github.com/Genymobile/%{pkgname}/releases/download/v%{version}/%{pkgname}-server-v%{version}

BuildRequires:  meson gcc
BuildRequires:  desktop-file-utils

BuildRequires:  pkgconfig(sdl3)
BuildRequires:  pkgconfig(libusb-1.0)
BuildRequires:  pkgconfig(libavdevice)
BuildRequires:  pkgconfig(libdrm)
BuildRequires:  vulkan-loader

Requires:       android-tools

# https://github.com/Genymobile/scrcpy/blob/master/FAQ.md#issue-with-wayland
Recommends:     libdecor

%description
This application provides display and control of Android devices
connected on USB (or over TCP/IP).

%prep
echo "c920f5d70b2eec242cf8f227e68ad01a8e75e2e7328ee579940d937986f2ff34  %{SOURCE0}" | sha256sum -c -
echo "24c077cb675b72adfa759e9d46a561585201a999fba172e196de85c71aae7e56  %{SOURCE1}" | sha256sum -c -
%forgeautosetup -p1

%build
%meson -Db_lto=true -Dprebuilt_server='%{S:1}'
%meson_build

%install
%meson_install

%check
desktop-file-validate %{buildroot}/%{_datadir}/applications/%{pkgname}{,-console}.desktop

%files
%license LICENSE
%doc README.md FAQ.md
%{_bindir}/%{pkgname}
%{_datadir}/%{pkgname}
%{_mandir}/man1/%{pkgname}.1*
%{_datadir}/icons/hicolor/*/apps/*.png
%{_datadir}/applications/*.desktop
%{_datadir}/bash-completion/completions/%{pkgname}
%{_datadir}/zsh/site-functions/_%{pkgname}

%changelog
* Wed Dec 23 2026 VuQuan - 5.2-1
- Update to upstream 5.2.

* Mon Dec 21 2026 VuQuan - 5.1-3
- Drop unused Java and FFMS2 build dependencies for the prebuilt server configuration.

* Mon Dec 21 2026 VuQuan - 5.1-2
- Verify source checksums and build on Fedora 45.
