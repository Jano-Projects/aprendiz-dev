# Aprendiz — receita do pacote .rpm (Fedora, openSUSE, RHEL...). Use montar-rpm.sh.
# O executável do PyInstaller não pode ser "stripado" nem ter as bibliotecas embutidas
# viradas em dependências: por isso sem debuginfo, sem pós-processamento e sem AutoReqProv.
%global debug_package %{nil}
%global __os_install_post %{nil}
%global __brp_check_rpaths %{nil}

Name:           aprendiz
Version:        %{versao}
Release:        1%{?dist}
Summary:        Assistente pessoal local e offline, que aprende com o que voce ensina
License:        MIT
URL:            https://github.com/Jano-Projects/aprendiz-dev
ExclusiveArch:  x86_64
AutoReqProv:    no
Recommends:     xdg-utils

%description
Assistente pessoal que roda no proprio computador, sem internet, e responde
com o que o dono ensina. Interface de chat, addons de linguagem da loja
oficial e integracao com as ferramentas do Projeto Jano (Ponte Jano).
O programa ja traz o proprio Python: nao precisa instalar nada a parte.

%install
sh %{raiz}/distribuicao/linux/preparar-arvore.sh %{buildroot}

%post
update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || :
gtk-update-icon-cache -q -t /usr/share/icons/hicolor >/dev/null 2>&1 || :
# Ponte Jano: avisa a máquina inteira que o Aprendiz está instalado (todos os usuários)
/usr/lib/aprendiz/Aprendiz --registrar-ponte >/dev/null 2>&1 || :

%preun
# só na desinstalação ($1 = 0): numa atualização o %%preun da versão antiga roda DEPOIS do %%post da nova
if [ "$1" -eq 0 ]; then /usr/lib/aprendiz/Aprendiz --remover-ponte >/dev/null 2>&1 || :; fi

%postun
update-desktop-database -q /usr/share/applications >/dev/null 2>&1 || :
gtk-update-icon-cache -q -t /usr/share/icons/hicolor >/dev/null 2>&1 || :

%files
/usr/bin/aprendiz
/usr/lib/aprendiz
/usr/share/applications/aprendiz.desktop
/usr/share/icons/hicolor/*/apps/aprendiz.*
%doc /usr/share/doc/aprendiz
