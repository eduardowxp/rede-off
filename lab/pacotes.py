"""Perfis fechados de instalação. O os-release seleciona o perfil, nunca o comando."""
import platform
import shutil
from pathlib import Path

NOMES = {"podman": "Podman", "compose": "Compose", "wg": "WireGuard", "gpg": "GnuPG"}
BASE = {"podman": "podman", "compose": "podman-compose", "wg": "wireguard-tools", "gpg": "gnupg"}
PACOTES = {"apt": BASE, "dnf": dict(BASE, gpg="gnupg2"), "pacman": BASE,
           "brew": {"compose": "podman-compose", "gpg": "gnupg"}}
COMANDOS = {"apt": ["apt-get", "install", "-y", "--no-remove"],
            "dnf": ["dnf", "install", "-y"], "pacman": ["pacman", "-S", "--needed", "--noconfirm"],
            "brew": ["brew", "install"]}


def sistema():
    try:
        info = platform.freedesktop_os_release()
    except (OSError, AttributeError):
        info = {}
    return info.get("PRETTY_NAME", "Linux não identificado"), detectar(
        info, Path("/run/ostree-booted").exists())


def detectar(info, imutavel=False):
    familia = {info.get("ID", ""), *info.get("ID_LIKE", "").split()}
    if imutavel or familia & {"bazzite", "silverblue", "kinoite", "bluefin", "aurora"}:
        return "brew" if shutil.which("brew") else None
    for grupo, perfil in (({"debian", "ubuntu", "linuxmint"}, "apt"),
                          ({"fedora"}, "dnf"), ({"arch", "manjaro"}, "pacman")):
        if grupo & familia and shutil.which(COMANDOS[perfil][0]):
            return perfil
    return None


def comando(perfil, ferramentas):
    mapa = PACOTES.get(perfil, {})
    if not ferramentas or not all(f in mapa for f in ferramentas):
        return []
    return COMANDOS[perfil] + [mapa[f] for f in ferramentas]
