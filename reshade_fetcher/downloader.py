import os
import re
import sys
import time
from .config import CODE_EXTS
from .github_api import (
    build_file_index, fetch_historical_version, get_headers,
    http_get, make_raw_url, search_github_fallback
)
from .parser import (
    check_shader_compatibility, extract_dependencies, find_candidates_in_index,
    get_relative_save_path, parse_preset_ini, strip_hlsl_comments
)

def migrate_preset_ini(ini_path, output_dir, resolved_map):
    if not resolved_map:
        return None
    with open(ini_path, "r", encoding="utf-8-sig", errors="ignore") as f:
        ini_text = f.read()

    shader_metadata = {}
    for old_fx, new_rel_path in resolved_map.items():
        fx_full_path = os.path.join(output_dir, new_rel_path)
        if not os.path.isfile(fx_full_path):
            continue
        with open(fx_full_path, "r", encoding="utf-8", errors="ignore") as f:
            code = strip_hlsl_comments(f.read())
        tech_match = re.search(r'^\s*technique\s+([A-Za-z0-9_]+)', code, re.MULTILINE)
        shader_metadata[old_fx.lower()] = {
            "new_fx": os.path.basename(new_rel_path),
            "new_tech": tech_match.group(1) if tech_match else None,
        }

    migrated_lines = []
    for line in ini_text.splitlines():
        if line.strip().lower().startswith("techniques"):
            prefix, val = line.split("=", 1)
            updated_items = []
            for item in val.split(","):
                item = item.strip()
                if "@" in item:
                    tech, fx = item.split("@", 1)
                    meta = shader_metadata.get(fx.strip().lower())
                    if meta:
                        updated_items.append(f"{meta['new_tech'] or tech.strip()}@{meta['new_fx']}")
                        continue
                updated_items.append(item)
            migrated_lines.append(f"{prefix}={','.join(updated_items)}")
        elif line.strip().startswith("[") and line.strip().endswith("]"):
            sec_name = line.strip()[1:-1]
            meta = shader_metadata.get(sec_name.lower())
            migrated_lines.append(f"[{meta['new_fx']}]" if meta else line)
        else:
            migrated_lines.append(line)

    out_ini = os.path.splitext(ini_path)[0] + "_migrated.ini"
    with open(out_ini, "w", encoding="utf-8") as f:
        f.write("\n".join(migrated_lines) + "\n")
    print(f"[MIGRATED] Updated preset saved to: {out_ini}")
    return out_ini

def _prioritize_candidates(candidates, preferred_source):
    if not preferred_source:
        return candidates
    p_owner, p_repo, p_ref = preferred_source
    same_repo = [c for c in candidates if c[2] == p_owner and c[3] == p_repo]
    other_repos = [c for c in candidates if not (c[2] == p_owner and c[3] == p_repo)]
    pinned = [
        (make_raw_url(p_owner, p_repo, p_ref, c[1]), c[1], p_owner, p_repo, p_ref)
        for c in same_repo if c[4] != p_ref
    ]
    return pinned + same_repo + other_repos

def download_preset_assets(ini_path, output_dir, force_refresh=False, token="", update_shaders=False):
    file_index = build_file_index(force_refresh=force_refresh, token=token)
    if not file_index:
        print("[ERROR] Could not build repository index. Check your internet connection or token.")
        sys.exit(1)

    initial_queue, shader_params = parse_preset_ini(ini_path)
    if not initial_queue:
        print("[WARNING] No active shaders found in the 'Techniques' line of this preset INI.")
        return

    queue = [(item, None) for item in initial_queue]
    downloaded_paths = set()
    saved_rel_list = []
    skipped_existing_list = []
    checked_targets = set()
    missing = set()
    resolved_renames = {}
    history_restored = []
    incompatibility_warnings = []
    headers = get_headers(token)
    while queue:
        target, preferred_source = queue.pop(0)
        target_key = target.lower()
        if target_key in checked_targets:
            continue
        checked_targets.add(target_key)

        candidates = _prioritize_candidates(find_candidates_in_index(file_index, target), preferred_source)
        if not candidates:
            base_name = os.path.basename(target)
            candidates = search_github_fallback(base_name, headers)

        if not candidates:
            base_name = os.path.basename(target)
            if base_name.lower() not in downloaded_paths:
                missing.add(base_name)
            continue

        requested_base = os.path.basename(target)
        ini_keys = shader_params.get(requested_base.lower(), [])

        if not update_shaders:
            local_match_path = None
            local_repo_entry = None
            for entry in candidates:
                _, cand_repo_path, _, _, _ = entry
                cand_actual = os.path.basename(cand_repo_path)
                cand_rel = get_relative_save_path(cand_repo_path, cand_actual)
                cand_full = os.path.join(output_dir, cand_rel)
                if os.path.isfile(cand_full) and os.path.getsize(cand_full) > 0:
                    if cand_actual.lower().endswith(".fx") and ini_keys:
                        with open(cand_full, "r", encoding="utf-8", errors="ignore") as lf:
                            score, _, _ = check_shader_compatibility(ini_keys, lf.read())
                        if score >= 0.7:
                            local_match_path, local_repo_entry = cand_full, entry
                            break
                    else:
                        local_match_path, local_repo_entry = cand_full, entry
                        break

            if local_match_path and local_repo_entry:
                _, local_repo_path, l_owner, l_repo, l_ref = local_repo_entry
                actual_filename = os.path.basename(local_repo_path)
                rel_path = get_relative_save_path(local_repo_path, actual_filename)
                if requested_base.lower() != actual_filename.lower() and requested_base.lower().endswith(".fx"):
                    resolved_renames[requested_base] = rel_path
                downloaded_paths.add(actual_filename.lower())
                if rel_path.lower() not in downloaded_paths:
                    downloaded_paths.add(rel_path.lower())
                    skipped_existing_list.append(rel_path)
                    print(f"[SKIP EXISTING] {rel_path} (already present & valid)")
                if actual_filename.lower().endswith(CODE_EXTS):
                    with open(local_match_path, "r", encoding="utf-8", errors="ignore") as lf:
                        for dep in extract_dependencies(lf.read(), local_repo_path):
                            if dep.lower() not in checked_targets:
                                queue.append((dep, (l_owner, l_repo, l_ref)))
                continue

        best_bytes, best_entry, best_score, best_missing_keys = None, None, -1.0, []
        for entry in candidates:
            raw_url, repo_path, owner, repo, branch = entry
            try:
                status, raw_bytes = http_get(raw_url, headers=headers, timeout=15)
                if status != 200:
                    continue
                if requested_base.lower().endswith(".fx") and ini_keys:
                    score, missing_keys, _ = check_shader_compatibility(ini_keys, raw_bytes.decode("utf-8", errors="ignore"))
                    if score > best_score:
                        best_score, best_bytes, best_entry, best_missing_keys = score, raw_bytes, entry, missing_keys
                    if score >= 0.7:
                        break
                else:
                    best_bytes, best_entry, best_score = raw_bytes, entry, 1.0
                    break
            except Exception:
                continue

        if not best_entry or best_bytes is None:
            missing.add(requested_base)
            continue

        raw_url, repo_path, owner, repo, branch = best_entry
        actual_filename = os.path.basename(repo_path)
        resolved_ref = branch

        if requested_base.lower().endswith(".fx") and ini_keys and best_score < 0.7:
            hist_bytes, hist_sha = fetch_historical_version(owner, repo, repo_path, ini_keys, headers, check_shader_compatibility)
            if hist_bytes:
                best_bytes, best_score, resolved_ref = hist_bytes, 1.0, hist_sha
                history_restored.append(f"{requested_base} ({owner}/{repo}@{hist_sha[:7]})")
            else:
                incompatibility_warnings.append((requested_base, actual_filename, best_score, best_missing_keys))

        rel_path = get_relative_save_path(repo_path, actual_filename)
        save_path = os.path.join(output_dir, rel_path)
        if requested_base.lower() != actual_filename.lower() and requested_base.lower().endswith(".fx"):
            resolved_renames[requested_base] = rel_path

        downloaded_paths.add(actual_filename.lower())
        if rel_path.lower() in downloaded_paths:
            continue
        downloaded_paths.add(rel_path.lower())
        saved_rel_list.append(rel_path)

        print(f"[DOWNLOADING] {rel_path}")
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        with open(save_path, "wb") as f:
            f.write(best_bytes)

        if actual_filename.lower().endswith(CODE_EXTS):
            for dep in extract_dependencies(best_bytes.decode("utf-8", errors="ignore"), repo_path):
                if dep.lower() not in checked_targets:
                    queue.append((dep, (owner, repo, resolved_ref)))

    final_missing = sorted(m for m in missing if m.lower() not in downloaded_paths)
    migrated_ini_path = migrate_preset_ini(ini_path, output_dir, resolved_renames)

    ini_dir = os.path.dirname(os.path.abspath(ini_path))
    preset_stem = os.path.splitext(os.path.basename(ini_path))[0]
    log_path = os.path.join(ini_dir, f"{preset_stem}_fetcher.log")

    report = [
        f"Reshade Fetcher Report - {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"Preset File : {os.path.abspath(ini_path)}",
        f"Output Dir  : {os.path.abspath(output_dir)}",
        "-" * 64,
        f"Newly Downloaded Files ({len(saved_rel_list)}):",
    ]
    report.extend(f"  [OK] {p}" for p in sorted(saved_rel_list))
    if skipped_existing_list:
        report.append(f"\nVerified & Skipped Existing Files ({len(skipped_existing_list)}):")
        report.extend(f"  [SKIP] {p}" for p in sorted(skipped_existing_list))
    if history_restored:
        report.append("\nRestored Historical Commit Versions:")
        report.extend(f"  [HISTORY] {h}" for h in history_restored)
    if resolved_renames:
        report.append(f"\nRenamed / Migrated Shaders (saved to {os.path.basename(migrated_ini_path)}):")
        for old_fx, new_rel in sorted(resolved_renames.items()):
            report.append(f"  [MIGRATED] {old_fx} -> {new_rel}")
    if incompatibility_warnings:
        report.append("\n[COMPATIBILITY WARNING] Major shader rewrites (no older commit matched >=70%):")
        for old_name, new_name, score, dropped_keys in incompatibility_warnings:
            report.append(f"  - {old_name} -> {new_name} ({int(score * 100)}% parameter match)")
            report.append(f"    Unmapped INI sliders: {', '.join(dropped_keys)}")
    if final_missing:
        report.append("\nMissing / Unlisted Files (Manual Download Required):")
        report.extend(f"  [MISSING] {m}" for m in final_missing)
    else:
        report.append("\nMissing Files: None (all dependencies resolved).")

    with open(log_path, "w", encoding="utf-8") as lf:
        lf.write("\n".join(report) + "\n")

    print(f"\nDone! Downloaded {len(saved_rel_list)} new file(s), verified {len(skipped_existing_list)} existing file(s).")
    print(f"Report saved to: {log_path}")
    if final_missing:
        print("\nMissing / Unlisted files (likely paid Patreon shaders like RTGI or custom LUTs):")
        for m in final_missing:
            print(f" - {m}")
