import configparser
import os
import re
import sys
from .config import ASSET_EXTS, CODE_EXTS, SHADER_ALIASES, TEXTURE_EXTS

def strip_hlsl_comments(code):
    pattern = re.compile(r'("(?:\\.|[^"\\])*")|//[^\r\n]*|/\*[\s\S]*?\*/')
    return pattern.sub(lambda m: m.group(1) if m.group(1) else " ", code)

def parse_preset_ini(ini_path):
    if not os.path.isfile(ini_path):
        print(f"[ERROR] Preset file not found: {ini_path}")
        sys.exit(1)

    with open(ini_path, "r", encoding="utf-8-sig", errors="ignore") as f:
        raw_text = f.read()

    if not raw_text.lstrip().startswith("["):
        raw_text = "[DEFAULT]\n" + raw_text

    config = configparser.ConfigParser(strict=False, interpolation=None)
    config.optionxform = str
    config.read_string(raw_text)

    needed_files = set()
    shader_params = {}

    for section in ["DEFAULT"] + config.sections():
        if section not in config:
            continue
        sec_lower = section.lower()
        if sec_lower.endswith(".fx"):
            shader_params[sec_lower] = [k for k in config[section].keys() if k not in config["DEFAULT"]]

        for key, val in config[section].items():
            if key.lower() == "techniques":
                for item in val.split(","):
                    item = item.strip()
                    if "@" in item:
                        fx_file = item.split("@", 1)[1].strip()
                        if fx_file:
                            needed_files.add(os.path.basename(fx_file))
            for token in val.split(","):
                cleaned = token.strip().strip('"').strip("'")
                if cleaned.lower().endswith(TEXTURE_EXTS):
                    needed_files.add(os.path.basename(cleaned))

    return sorted(needed_files), shader_params

def extract_dependencies(file_content, current_rel_path=""):
    clean_code = strip_hlsl_comments(file_content)
    deps = set()
    current_dir = os.path.dirname(current_rel_path).replace("\\", "/")

    def add_candidate(raw_path):
        p = raw_path.replace("\\", "/").strip()
        if not p or "://" in p:
            return
        if current_dir and (p.startswith("./") or p.startswith("../")):
            resolved = os.path.normpath(os.path.join(current_dir, p)).replace("\\", "/")
            if not resolved.startswith(".."):
                deps.add(resolved)
        deps.add(p.lstrip("./"))
        deps.add(os.path.basename(p))

    for inc in re.findall(r'^\s*#\s*include\s*[<"]([^>"]+)[>"]', clean_code, re.MULTILINE):
        if inc.lower().endswith(CODE_EXTS):
            add_candidate(inc)

    macros = {}
    for name, val in re.findall(r'^\s*#\s*define\s+([A-Za-z_]\w*)\s+"([^"]+)"', clean_code, re.MULTILINE):
        macros[name] = val
        if val.lower().endswith(ASSET_EXTS):
            add_candidate(val)

    for src_expr in re.findall(r'\bsource\s*=\s*([^;>]+)', clean_code, re.IGNORECASE):
        expr = src_expr.strip()
        if expr.startswith('"') and expr.endswith('"'):
            val = expr[1:-1]
            if val.lower().endswith(TEXTURE_EXTS):
                add_candidate(val)
        elif expr in macros:
            val = macros[expr]
            if val.lower().endswith(TEXTURE_EXTS):
                add_candidate(val)

    for literal in re.findall(r'"([^"\r\n]+)"', clean_code):
        if literal.lower().endswith(ASSET_EXTS):
            add_candidate(literal)

    return deps

def check_shader_compatibility(ini_keys, fx_code):
    clean_code = strip_hlsl_comments(fx_code)
    fx_uniforms = set(re.findall(r'\buniform\s+\w+\s+([A-Za-z_]\w*)', clean_code))
    if not ini_keys:
        return 1.0, [], fx_uniforms
    missing_keys = [k for k in ini_keys if k not in fx_uniforms]
    matched = len(ini_keys) - len(missing_keys)
    return (matched / len(ini_keys)), missing_keys, fx_uniforms

def get_relative_save_path(repo_path, filename):
    # Always place .fx shaders directly in Shaders/ so ReShade loads them without recursive '**' paths
    if filename.lower().endswith(".fx"):
        return os.path.join("Shaders", filename)
    parts = repo_path.split("/")
    for idx, part in enumerate(parts):
        if part.lower() == "shaders":
            return os.path.join("Shaders", *parts[idx + 1:])
        if part.lower() == "textures":
            return os.path.join("Textures", *parts[idx + 1:])
    subfolder = "Textures" if filename.lower().endswith(TEXTURE_EXTS) else "Shaders"
    return os.path.join(subfolder, filename)

def normalize_shader_name(filename):
    stem, ext = os.path.splitext(filename.lower())
    stem = re.sub(r'[_\-\.]?v?\d+(\.\d+)*$', '', stem)
    stem = re.sub(r'[_\-\s]+', '', stem)
    return f"{stem}{ext}"

def find_candidates_in_index(file_index, target):
    norm = target.replace("\\", "/").lstrip("./").lower()
    base = os.path.basename(norm)
    candidates = []
    seen_urls = set()

    def add_entries(entries):
        for e in entries:
            if e[0] not in seen_urls:
                seen_urls.add(e[0])
                candidates.append(e)

    if norm in file_index:
        add_entries(file_index[norm])
    suffix = f"/{norm}"
    for key, val in file_index.items():
        if key.endswith(suffix):
            add_entries(val)
    if base in file_index:
        add_entries(file_index[base])
    if base in SHADER_ALIASES and SHADER_ALIASES[base] in file_index:
        add_entries(file_index[SHADER_ALIASES[base]])
    if not base.endswith(".fx"):
        fuzzy_target = normalize_shader_name(base)
        for key, val in file_index.items():
            if "/" not in key and normalize_shader_name(key) == fuzzy_target:
                add_entries(val)
    return candidates
