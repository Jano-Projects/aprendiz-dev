#!/usr/bin/env python3
"""
Gera a receita (.wxs) do instalador .msi do Windows a partir da pasta do programa, para o WiX Toolset 3.

É o mesmo padrão do instalador do JasperLivre (jpackage + WiX), que o Windows Installer executa pelo
msiexec, o formato que ambientes corporativos costumam liberar:
  - instala em Arquivos de Programas, para todos os usuários (pede administrador);
  - assistente em português, com a licença e a escolha da pasta;
  - atalhos no Menu Iniciar e na Área de Trabalho; "Abrir agora" no fim;
  - instala por cima da versão anterior (mesmo UpgradeCode) e aparece em "Aplicativos instalados";
  - ao desinstalar: encerra o programa aberto e, só na desinstalação de verdade (não numa atualização),
    apaga os dados que ele baixou para a pasta do usuário, se for pedido.

Uso (o workflow de lançamento faz isso):
    python gerar_msi.py --config instalador.json --versao 1.9.1 --pasta build/windows/app --saida build/windows/produto.wxs
    candle -nologo -arch x64 -ext WixUtilExtension -ext WixUIExtension -out build/windows/ build/windows/produto.wxs
    light -nologo -ext WixUtilExtension -ext WixUIExtension -cultures:pt-BR -out saida/<nome>.msi build/windows/produto.wixobj

O instalador.json de cada projeto diz nome, fabricante, UpgradeCode (nunca muda), executável, ícone,
atalhos e o que limpar. Só biblioteca padrão do Python.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from xml.sax.saxutils import quoteattr


def ident(prefixo: str, texto: str) -> str:
    """Id curto e estável para o WiX (até 72 caracteres, só letras, números, _ e .)."""
    return f"{prefixo}_{hashlib.sha1(texto.encode('utf-8')).hexdigest()[:20]}"


def rtf(texto: str) -> str:
    """A licença em RTF (o assistente do WiX só mostra RTF), com acentos em \\uN."""
    corpo = []
    for c in texto:
        if c in "\\{}":
            corpo.append("\\" + c)
        elif c == "\n":
            corpo.append("\\par\n")
        elif ord(c) > 127:
            corpo.append(f"\\u{ord(c) if ord(c) < 32768 else ord(c) - 65536}?")
        else:
            corpo.append(c)
    return "{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Segoe UI;}}\\fs18 " + "".join(corpo) + "}"


def gerar(cfg: dict, versao: str, pasta: Path, saida: Path) -> None:
    arquivos = sorted(p for p in pasta.rglob("*") if p.is_file())
    exe = cfg["executavel"]
    if not (pasta / exe).is_file():
        raise SystemExit(f"o executável {exe} não está em {pasta}")
    saida.parent.mkdir(parents=True, exist_ok=True)
    licenca = saida.with_name("licenca.rtf")
    licenca.write_text(rtf(Path(cfg["licenca"]).read_text(encoding="utf-8")), encoding="ascii")
    icone = Path(cfg["icone"]).resolve()

    # árvore de pastas
    pastas: dict[str, list[Path]] = {}
    for a in arquivos:
        pastas.setdefault(a.parent.relative_to(pasta).as_posix(), []).append(a)
    todas = set()
    for rel in pastas:
        partes = [] if rel == "." else rel.split("/")
        for i in range(len(partes) + 1):
            todas.add("/".join(partes[:i]) or ".")
    filhos: dict[str, list[str]] = {}
    for rel in sorted(todas):
        if rel != ".":
            pai = rel.rsplit("/", 1)[0] if "/" in rel else "."
            filhos.setdefault(pai, []).append(rel)

    id_exe = ident("f", exe)
    acoes, sequencia = [], []
    componentes: list[str] = []
    linhas: list[str] = []

    def escrever_pasta(rel: str, recuo: str) -> None:
        for a in pastas.get(rel, []):
            relativo = a.relative_to(pasta).as_posix()
            cid, fid = ident("c", relativo), ident("f", relativo)
            componentes.append(cid)
            linhas.append(f'{recuo}<Component Id="{cid}" Guid="*" Win64="yes">')
            linhas.append(f'{recuo}  <File Id="{fid}" Source={quoteattr(str(a.resolve()))} KeyPath="yes">')
            linhas.append(f"{recuo}  </File>")
            linhas.append(f"{recuo}</Component>")
        for sub in filhos.get(rel, []):
            nome = sub.rsplit("/", 1)[-1]
            linhas.append(f'{recuo}<Directory Id="{ident("d", sub)}" Name={quoteattr(nome)}>')
            escrever_pasta(sub, recuo + "  ")
            linhas.append(f"{recuo}</Directory>")

    escrever_pasta(".", "          ")

    # Atalhos: o Windows Installer exige um componente próprio para eles, marcado por uma chave de registro
    # em HKCU (regras ICE43 e ICE57), e não preso ao arquivo do programa. Um componente por pasta.
    atalhos_por_pasta: dict[str, list[str]] = {"ProgramMenuFolder": [], "DesktopFolder": []}
    for at in cfg.get("atalhos", []):
        pasta_atalho = "DesktopFolder" if at.get("area_de_trabalho") else "ProgramMenuFolder"
        args = f' Arguments={quoteattr(at["argumentos"])}' if at.get("argumentos") else ""
        atalhos_por_pasta[pasta_atalho].append(
            f'<Shortcut Id="{ident("s", at["nome"] + pasta_atalho)}" Name={quoteattr(at["nome"])} '
            f'Description={quoteattr(at.get("descricao", ""))} Target="[#{id_exe}]"{args} '
            f'WorkingDirectory="INSTALLFOLDER" Icon="icone.ico" />')
    chave = f'Software\\Projeto Jano\\{cfg["pasta"]}'
    blocos_atalhos = []
    for pasta_atalho, lista in atalhos_por_pasta.items():
        if not lista:
            continue
        cid = ident("c", "atalhos-" + pasta_atalho)
        componentes.append(cid)
        blocos_atalhos.append(
            f'    <DirectoryRef Id="{pasta_atalho}">\n'
            f'      <Component Id="{cid}" Guid="*">\n'
            + "".join(f"        {x}\n" for x in lista)
            + f'        <RegistryValue Root="HKCU" Key={quoteattr(chave)} Name="atalhos-{pasta_atalho}" Type="integer" Value="1" KeyPath="yes" />\n'
            f'      </Component>\n'
            f'    </DirectoryRef>')

    # comandos do próprio programa rodados COM administrador (Impersonate="no"), por exemplo para avisar a
    # máquina inteira que ele está instalado: "ao_instalar" depois de copiar os arquivos, "antes_de_remover"
    # antes de apagá-los (também numa atualização: a versão nova roda "ao_instalar" em seguida)
    for chave, momento, condicao in (("ao_instalar", 'After="InstallFiles"', 'NOT REMOVE~="ALL"'),
                                     ("antes_de_remover", 'Before="RemoveFiles"', 'REMOVE~="ALL"')):
        if cfg.get(chave):
            nome_acao = "AoInstalar" if chave == "ao_instalar" else "AntesDeRemover"
            cmd = cfg[chave].replace("{exe}", f"[#{id_exe}]")
            acoes.append(f'<SetProperty Id="{nome_acao}" Value={quoteattr(cmd)} Before="{nome_acao}" Sequence="execute" />')
            acoes.append(f'<CustomAction Id="{nome_acao}" BinaryKey="WixCA" DllEntry="WixQuietExec64" Execute="deferred" Return="ignore" Impersonate="no" />')
            sequencia.append(f'<Custom Action="{nome_acao}" {momento}>{condicao}</Custom>')

    encerrar = cfg.get("encerrar")            # comando que fecha o programa aberto (com {exe})
    apagar = cfg.get("apagar_ao_desinstalar", [])   # caminhos dentro de %LOCALAPPDATA%
    if encerrar:
        cmd = encerrar.replace("{exe}", f"[#{id_exe}]")
        acoes.append(f'<SetProperty Id="Encerrar" Value={quoteattr(cmd)} Before="Encerrar" Sequence="execute" />')
        acoes.append('<CustomAction Id="Encerrar" BinaryKey="WixCA" DllEntry="WixQuietExec64" Execute="deferred" Return="ignore" Impersonate="yes" />')
        sequencia.append('<Custom Action="Encerrar" Before="RemoveFiles">REMOVE~="ALL"</Custom>')
    for i, caminho in enumerate(apagar):
        destino = "[LocalAppDataFolder]" + caminho.replace("/", "\\")
        cmd = f'"[System64Folder]cmd.exe" /c if exist "{destino}" (rmdir /s /q "{destino}" 2>nul || del /f /q "{destino}")'
        acoes.append(f'<SetProperty Id="Apagar{i}" Value={quoteattr(cmd)} Before="Apagar{i}" Sequence="execute" />')
        acoes.append(f'<CustomAction Id="Apagar{i}" BinaryKey="WixCA" DllEntry="WixQuietExec64" Execute="deferred" Return="ignore" Impersonate="yes" />')
        # só na desinstalação de verdade: numa atualização, os dados baixados continuam
        sequencia.append(f'<Custom Action="Apagar{i}" After="RemoveFiles">REMOVE~="ALL" AND NOT UPGRADINGPRODUCTCODE</Custom>')

    nome, fabricante = cfg["nome"], cfg["fabricante"]
    arp = "\n".join(f'    <Property Id="{k}" Value={quoteattr(cfg[c])} />'
                     for k, c in (("ARPURLINFOABOUT", "site"), ("ARPHELPLINK", "suporte")) if cfg.get(c))
    wxs = f'''<?xml version="1.0" encoding="utf-8"?>
<!-- Gerado por gerar_msi.py a partir de {cfg.get("origem", "instalador.json")}. Não edite à mão. -->
<Wix xmlns="http://schemas.microsoft.com/wix/2006/wi" xmlns:util="http://schemas.microsoft.com/wix/UtilExtension">
  <Product Id="*" Name={quoteattr(nome)} Language="1046" Codepage="1252" Version="{versao}"
           Manufacturer={quoteattr(fabricante)} UpgradeCode="{cfg["upgrade_code"]}">
    <Package InstallerVersion="500" Compressed="yes" InstallScope="perMachine" Platform="x64"
             Description={quoteattr(nome)} Comments={quoteattr(cfg.get("descricao", nome))} SummaryCodepage="1252" />
    <MajorUpgrade DowngradeErrorMessage="Já existe uma versão mais nova de {nome} instalada." AllowSameVersionUpgrades="yes" />
    <MediaTemplate EmbedCab="yes" CompressionLevel="high" />

    <Icon Id="icone.ico" SourceFile={quoteattr(str(icone))} />
    <Property Id="ARPPRODUCTICON" Value="icone.ico" />
{arp}

    <Directory Id="TARGETDIR" Name="SourceDir">
      <Directory Id="ProgramFiles64Folder">
        <Directory Id="INSTALLFOLDER" Name={quoteattr(cfg["pasta"])}>
{chr(10).join(linhas)}
        </Directory>
      </Directory>
      <Directory Id="ProgramMenuFolder" />
      <Directory Id="DesktopFolder" />
    </Directory>

{chr(10).join(blocos_atalhos)}

    <Feature Id="Programa" Title={quoteattr(nome)} Level="1">
{chr(10).join(f'      <ComponentRef Id="{c}" />' for c in componentes)}
    </Feature>

    {chr(10).join("    " + a for a in acoes).strip()}
    <InstallExecuteSequence>
      {chr(10).join("      " + s for s in sequencia).strip()}
    </InstallExecuteSequence>

    <!-- assistente: boas-vindas, licença, pasta, instalar, concluir (com "Abrir agora") -->
    <Property Id="WIXUI_INSTALLDIR" Value="INSTALLFOLDER" />
    <WixVariable Id="WixUILicenseRtf" Value={quoteattr(str(licenca.resolve()))} />
    <Property Id="WIXUI_EXITDIALOGOPTIONALCHECKBOXTEXT" Value={quoteattr(cfg.get("abrir_agora", f"Abrir {nome} agora"))} />
    <Property Id="WIXUI_EXITDIALOGOPTIONALCHECKBOX" Value="1" />
    <Property Id="WixShellExecTarget" Value="[#{id_exe}]" />
    <CustomAction Id="AbrirAgora" BinaryKey="WixCA" DllEntry="WixShellExec" Impersonate="yes" />
    <UI>
      <UIRef Id="WixUI_InstallDir" />
      <Publish Dialog="ExitDialog" Control="Finish" Event="DoAction" Value="AbrirAgora">WIXUI_EXITDIALOGOPTIONALCHECKBOX = 1 and NOT Installed</Publish>
    </UI>
  </Product>
</Wix>
'''
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(wxs, encoding="utf-8")
    print(f"{saida}: {len(componentes)} arquivos, {len(todas)} pastas")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--config", type=Path, required=True)
    p.add_argument("--versao", required=True)
    p.add_argument("--pasta", type=Path, required=True)
    p.add_argument("--saida", type=Path, required=True)
    a = p.parse_args()
    cfg = json.loads(a.config.read_text(encoding="utf-8"))
    cfg["origem"] = a.config.as_posix()
    gerar(cfg, a.versao, a.pasta, a.saida)


if __name__ == "__main__":
    main()
