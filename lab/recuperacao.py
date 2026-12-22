"""Perfil do HD. Só guarda diretórios conhecidos e os IDs dos serviços ativos."""
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import tempfile

# (pasta no projeto, variáveis permitidas). Nunca copie um .env inteiro para o perfil.
CAMPOS = {
    "pirata": ("pirata", ("MUSIC_PATH", "MUSIC_EXTRA_PATH")),
    "tubee": ("tubee", ("TUBEE_VIDEOS", "TUBEE_VIDEOS_EXTRA")),
    "downloads": ("tubee-downloads", ("DL_VIDEOS", "DL_MUSIC")),
    "legal": ("legal", ("LIVREX_BOOKS",)),
    "salvos": ("salvos", ("SALVOS_DATA",)),
    "teletransporte": ("teletransporte", ("TELETRANSPORTE_DIR",)),
    "wiki": ("wiki", ("WIKI_DIR",)),
    "ferramentas": ("ferramentas", ()),
}
OPCIONAIS = {"MUSIC_EXTRA_PATH", "TUBEE_VIDEOS_EXTRA"}
PADROES = {"WIKI_DIR": "./acervo", "LIVREX_BOOKS": "./livros",
           "DL_VIDEOS": "./downloads/videos", "DL_MUSIC": "./downloads/musicas"}


def gravar(arquivo, texto):
    if arquivo.is_symlink() or arquivo.parent.is_symlink():
        raise ValueError(f"Confira o link simbólico em {arquivo}.")
    arquivo.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=arquivo.parent, mode="w", encoding="utf-8", delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(texto)
            f.flush()
            os.fsync(f.fileno())
            os.replace(tmp, arquivo)
        finally:
            tmp.unlink(missing_ok=True)


def ler_env(pasta):
    arquivo = pasta / ".env"
    if arquivo.is_symlink() or pasta.is_symlink():
        raise ValueError(f"Confira o link simbólico em {arquivo}.")
    texto = arquivo.read_text(encoding="utf-8") if arquivo.exists() else ""
    valores = {}
    for linha in texto.splitlines():
        k, sep, v = linha.partition("=")
        if sep:
            valores[k.strip()] = v.strip().strip("'\"")
    return texto, valores


def salvar(arquivo, raiz, ativos):
    if not ativos:
        raise ValueError("Ligue pelo menos um serviço antes de guardar o perfil.")
    pastas = {}
    for sid, (nome, campos) in CAMPOS.items():
        if sid not in ativos or not campos or not (raiz / nome).is_dir():
            continue
        _, env = ler_env(raiz / nome)
        pastas[sid] = {k: env[k] for k in campos if env.get(k)}
    perfil = dict(versao=1, data=datetime.now().isoformat(timespec="minutes"),
                  ativos=ativos, pastas=pastas)
    gravar(arquivo, json.dumps(perfil, ensure_ascii=False, indent=2) + "\n")


def ler(arquivo):
    if not arquivo.exists():
        return None
    if arquivo.is_symlink() or arquivo.stat().st_size > 131072:
        raise ValueError("Perfil inválido.")
    d = json.loads(arquivo.read_text(encoding="utf-8"))
    if not (isinstance(d, dict) and d.get("versao") == 1 and isinstance(d.get("data"), str)
            and isinstance(d.get("ativos"), list) and all(isinstance(x, str) for x in d["ativos"])
            and isinstance(d.get("pastas"), dict)):
        raise ValueError("Formato do perfil desconhecido.")
    for sid, valores in d["pastas"].items():
        if sid not in CAMPOS or not isinstance(valores, dict):
            raise ValueError("Serviço desconhecido no perfil.")
        for k, v in valores.items():
            if k not in CAMPOS[sid][1] or not isinstance(v, str) or not v.isprintable():
                raise ValueError("Campo inválido no perfil.")
    return d


def plano(raiz, perfil, servicos, ativos, gateway=True):
    resultado = dict(data=perfil["data"], salvos=perfil["ativos"], ligar=[], restaurar={},
                     pendencias=[], manter=[])
    for sid in dict.fromkeys(perfil["ativos"]):
        if sid not in CAMPOS or servicos.get(sid) != raiz / CAMPOS[sid][0]:
            resultado["pendencias"].append(f"{sid} · Confira a instalação do serviço.")
            continue
        pasta = servicos[sid]
        if sid in ativos:
            resultado["manter"].append(sid)
            continue
        try:
            _, env = ler_env(pasta)
        except (ValueError, OSError) as e:
            resultado["pendencias"].append(f"{sid} · {e}")
            continue
        novos = {}
        pronto = True
        for chave in CAMPOS[sid][1]:
            atual = env.get(chave, "")
            salvo = perfil["pastas"].get(sid, {}).get(chave, "")
            valor = atual or salvo or PADROES.get(chave, "")
            if not valor and chave in OPCIONAIS:
                continue
            caminho = pasta / valor
            valido = (valor and caminho.is_dir() and os.access(caminho, os.R_OK | os.X_OK)
                      and caminho.resolve() != Path("/"))
            if not atual and salvo and (any(c in salvo for c in "$:#'\"\\") or ".." in Path(salvo).parts):
                valido = False
            if valido and chave == "WIKI_DIR":
                valido = any(p.is_file() for p in caminho.glob("*.zim"))
            if not valido:
                resultado["pendencias"].append(f"{sid} · Confira {chave} em Pastas ({valor or 'sem caminho'}).")
                if chave not in OPCIONAIS:
                    pronto = False
            elif not atual and salvo:
                novos[chave] = salvo
        if pronto:
            if novos:
                resultado["restaurar"][sid] = novos
            resultado["ligar"].append(sid)
    resultado["pagina"] = bool(resultado["manter"] and not gateway and not resultado["ligar"])
    resultado["revisao"] = hashlib.sha256(json.dumps(resultado, sort_keys=True).encode()).hexdigest()
    return resultado


def aplicar(plano, servicos, revisao):
    if plano["revisao"] != revisao or not (plano["ligar"] or plano["pagina"]):
        raise ValueError("O plano mudou. Confira a lista novamente.")
    for sid, novos in plano["restaurar"].items():
        pasta = servicos[sid]
        texto, env = ler_env(pasta)
        if any(env.get(k) for k in novos):
            raise ValueError("Uma pasta mudou. Confira a lista novamente.")
        linhas = [l for l in texto.splitlines() if l.partition("=")[0].strip() not in novos]
        linhas.extend(f"{k}={v}" for k, v in novos.items())
        if sid == "downloads" and "DL_MUSIC" in novos and "DL_MUSIC_ENABLED" not in env:
            linhas.append("DL_MUSIC_ENABLED=" + ("0" if novos["DL_MUSIC"] == "./data/sem-musica" else "1"))
        gravar(pasta / ".env", "\n".join(linhas) + "\n")
