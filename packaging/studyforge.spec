%global debug_package %{nil}
%global _build_id_links none

Name:           studyforge
Version:        0.1.0
Release:        1%{?dist}
Summary:        Turn study lessons into printable PDF documents
License:        Unspecified
URL:            https://localhost/studyforge
Source0:        %{name}-%{version}.tar.gz
BuildArch:      noarch
Requires:       python3

%description
StudyForge is a local PySide6/QML desktop application that turns local
Markdown study lessons into printable PDF documents using XeLaTeX, and
displays the generated PDF in an integrated QtPdf reader. Runtime requires
Python 3.11+, PySide6 (QtPdf/QtQml), a TeX distribution with XeLaTeX and
latexmk, Noto/DejaVu fonts, rsvg-convert or Inkscape, bubblewrap, prlimit,
and the OpenCode CLI with the configured model authenticated. Required TeX
packages include fontspec, polyglossia, geometry, preview, tabularx, graphicx,
xcolor/colortbl, longtable, array, ragged2e, fvextra, tcolorbox, float,
caption, titletoc, titlesec, hyperref, xurl and TikZ/PGF;
pipeline.doctor checks them.

%prep
%setup -q

%build
# Pure Python/QML application; nothing to compile.

%install
install -d %{buildroot}%{_bindir}
install -d %{buildroot}%{_datadir}/studyforge
install -d %{buildroot}%{_datadir}/applications
install -d %{buildroot}%{_datadir}/icons/hicolor/scalable/apps

for item in desktop pipeline backends render profiles samples; do
    cp -R "%{_builddir}/%{name}-%{version}/$item" %{buildroot}%{_datadir}/studyforge/
done
for file in config.toml CLAUDE.md requirements.txt; do
    cp "%{_builddir}/%{name}-%{version}/$file" %{buildroot}%{_datadir}/studyforge/
done
find %{buildroot}%{_datadir}/studyforge -name '__pycache__' -type d -prune -exec rm -rf {} +
find %{buildroot}%{_datadir}/studyforge -name '*.pyc' -delete

install -m 755 "%{_builddir}/%{name}-%{version}/packaging/studyforge-launcher.sh" %{buildroot}%{_bindir}/studyforge
install -m 644 "%{_builddir}/%{name}-%{version}/packaging/studyforge.desktop" %{buildroot}%{_datadir}/applications/studyforge.desktop
install -m 644 "%{_builddir}/%{name}-%{version}/desktop/assets/studyforge.svg" %{buildroot}%{_datadir}/icons/hicolor/scalable/apps/studyforge.svg

%files
%{_bindir}/studyforge
%{_datadir}/applications/studyforge.desktop
%{_datadir}/icons/hicolor/scalable/apps/studyforge.svg
%{_datadir}/studyforge
%doc README.md

%changelog
* Thu Dec 17 2026 StudyForge <studyforge@localhost> - 0.1.0-1
- Initial v0.1.0 release candidate
