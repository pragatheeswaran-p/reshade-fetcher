import json
import os

CONFIG_DIR = os.path.join(os.path.expanduser("~"), ".config", "reshade-fetcher")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
CACHE_FILE = os.path.join(os.path.expanduser("~"), ".cache", "reshade_repo_cache.json")
CACHE_TTL_SECONDS = 86400

CODE_EXTS = (".fx", ".fxh")
TEXTURE_EXTS = (".png", ".jpg", ".jpeg", ".dds", ".bmp", ".tga")
ASSET_EXTS = CODE_EXTS + TEXTURE_EXTS

DEFAULT_REPOS = [
    ["crosire", "reshade-shaders", "slim"],
    ["crosire", "reshade-shaders", "legacy"],
    ["CeeJayDK", "SweetFX", "master"],
    ["martymcmodding", "qUINT", "master"],
    ["martymcmodding", "iMMERSE", "main"],
    ["martymcmodding", "METEOR", "main"],
    ["prod80", "prod80-ReShade-Repository", "master"],
    ["FransBouma", "OtisFX", "master"],
    ["BlueSkyDefender", "AstrayFX", "master"],
    ["BlueSkyDefender", "Depth3D", "master"],
    ["Fubaxiusz", "fubax-shaders", "master"],
    ["luluco250", "FXShaders", "master"],
    ["Daodan317081", "reshade-shaders", "master"],
    ["brussell1", "Shaders", "master"],
    ["originalnicodr", "CorgiFX", "master"],
    ["LordKobra", "CobraFX", "master"],
    ["LordOfLunacy", "Insane-Shaders", "master"],
    ["AlucardDH", "dh-reshade-shaders", "master"],
    ["vortigern11", "vort_Shaders", "main"],
    ["mj-ehsan", "NiceGuy-Shaders", "main"],
    ["rj200", "Glamarye_Fast_Effects_for_ReShade", "main"],
    ["Heathen", "Pirate-Shaders", "master"],
    ["IAmTreyM", "SHADERDECK", "main"],
    ["Zenteon", "ZN_FX", "main"],
    ["Zenteon", "QuarkFX", "main"],
    ["papadanku", "CShade", "main"],
    ["smolbbsoop", "smolbbsoopshaders", "main"],
    ["AlexTuduran", "FGFX", "main"],
    ["EndlesslyFlowering", "ReShade_HDR_shaders", "master"],
    ["Filoppi", "PumboAutoHDR", "master"],
    ["Matsilagi", "RSRetroArch", "main"],
    ["akgunter", "crt-royale-reshade", "master"],
    ["Mortalitas", "GShade-Shaders", "master"],
    ["BarbatosAWLS", "Reshade-Shaders", "main"],
]

SHADER_ALIASES = {
    "quint_mxao.fx": "immerse_mxao.fx",
    "quint_rtgi.fx": "immerse_rtgi.fx",
    "quint_ssr.fx": "immerse_ssr.fx",
    "quint_dof.fx": "immerse_dof.fx",
    "quint_bloom.fx": "meteor_bloom.fx",
    "quint_sharp.fx": "immerse_sharpen.fx",
    "shared.fxh": "reshade.fxh",
    "sweet.fxh": "reshade.fxh",
    "cineshader.fx": "cinematicdof.fx",
    "depthoffield.fx": "dof.fx",
    "ambientocclusion.fx": "mxao.fx",
    "gaussian.fx": "gaussianblur.fx",
    "hdr.fx": "fakehdr.fx",
    "lensflare.fx": "magicbloom.fx",
}

def load_settings():
    data = {"github_token": "", "theme": "auto", "repos": [list(r) for r in DEFAULT_REPOS]}
    if os.path.isfile(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                if isinstance(saved.get("github_token"), str):
                    data["github_token"] = saved["github_token"].strip()
                if saved.get("theme") in ("auto", "light", "dark"):
                    data["theme"] = saved["theme"]
                if isinstance(saved.get("repos"), list) and saved["repos"]:
                    data["repos"] = saved["repos"]
        except Exception:
            pass
    env_tok = os.environ.get("GITHUB_TOKEN", "").strip()
    if env_tok:
        data["github_token"] = env_tok
    return data

def save_settings(token=None, repos=None, theme=None):
    current = load_settings()
    if token is not None:
        current["github_token"] = token.strip()
    if repos is not None:
        current["repos"] = repos
    if theme in ("auto", "light", "dark"):
        current["theme"] = theme
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(current, f, indent=2)
    try:
        os.chmod(CONFIG_FILE, 0o600)
    except OSError:
        pass
