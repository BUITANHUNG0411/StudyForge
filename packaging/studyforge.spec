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
Requires:       python3-pyside6
Requires:       qt6-qtdeclarative
Requires:       qt6-qtpdf
Requires:       python3-markdown-it-py
Requires:       python3-pillow
Requires:       texlive-xetex
Requires:       latexmk
Requires:       tex(fontspec.sty)
Requires:       tex(polyglossia.sty)
Requires:       tex(geometry.sty)
Requires:       tex(xcolor.sty)
Requires:       tex(graphicx.sty)
Requires:       tex(longtable.sty)
Requires:       tex(array.sty)
Requires:       tex(ragged2e.sty)
Requires:       tex(fvextra.sty)
Requires:       tex(tcolorbox.sty)
Requires:       tex(tikz.sty)
Requires:       tex(float.sty)
Requires:       tex(caption.sty)
Requires:       tex(titletoc.sty)
Requires:       tex(titlesec.sty)
Requires:       tex(hyperref.sty)
Requires:       tex(xurl.sty)
Requires:       tex(preview.sty)
Requires:       tex(tabularx.sty)
Requires:       tex(colortbl.sty)
Requires:       tex(needspace.sty)
Requires:       google-noto-serif-fonts
Requires:       google-noto-sans-fonts
Requires:       google-noto-sans-mono-fonts
Requires:       dejavu-serif-fonts
Requires:       dejavu-sans-mono-fonts
Requires:       librsvg2-tools
Requires:       bubblewrap
Requires:       util-linux

%description
StudyForge is a local PySide6/QML desktop application that turns local
Markdown study lessons into printable PDF documents using XeLaTeX, and
displays the generated PDF in an integrated QtPdf reader. Package dependencies
provide Python 3.11+, PySide6 with QtQuick/QtQml/QtPdf, the TeX packages
checked by pipeline.doctor plus XeLaTeX and latexmk, Noto/DejaVu fonts,
librsvg2-tools, bubblewrap and util-linux prlimit. The OpenCode CLI is not
available in Fedora repositories and must be installed separately and
signed in; pipeline.doctor reports it when missing or signed out.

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
