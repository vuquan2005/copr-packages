%global debug_package %{nil}

Name: keyd
Version: 2.6.0
Release: 5%{?dist}
Summary: A powerful key remapper for the Linux desktop

License: MIT
URL: https://github.com/rvaiya/%{name}
Source0: %{url}/archive/refs/tags/v%{version}.tar.gz

BuildRequires: gcc-c++
BuildRequires: kernel-headers
BuildRequires: make
BuildRequires: systemd-rpm-macros

%description
%{summary}

%prep
echo "697089681915b89d9e98caf93d870dbd4abce768af8a647d54650a6a90744e26  %{SOURCE0}" | sha256sum -c -
%autosetup

%build
%make_build PREFIX=%{_prefix}

%install
%make_install PREFIX=%{_prefix} FORCE_SYSTEMD=1
install -Dm644 LICENSE -t "%{buildroot}/usr/share/licenses/keyd"
install -Dm644 README.md -t "%{buildroot}/usr/share/doc/keyd/"

%post
%systemd_post keyd.service

%preun
%systemd_preun keyd.service

%postun
%systemd_postun keyd.service

%files
%{_bindir}/%{name}
%{_bindir}/%{name}-application-mapper
%{_docdir}/%{name}
%{_datadir}/%{name}
%exclude %{_datadir}/%{name}/gnome-extension
%exclude %{_datadir}/%{name}/gnome-extension-45

%{_unitdir}/%{name}.service
%{_sysusersdir}/%{name}.conf

%{_mandir}/man1/%{name}.1.gz
%{_mandir}/man1/%{name}-application-mapper.1.gz
%dir %{_sysconfdir}/%{name}
%license LICENSE

%changelog
* Mon Dec 21 2026 VuQuan - 2.6.0-5
- Drop the GNOME Shell extension from the package.
- Declare make as a build dependency and manage keyd.service with systemd scriptlets.

* Mon Dec 21 2026 VuQuan - 2.6.0-4
- Verify source checksums and build on Fedora 45.

