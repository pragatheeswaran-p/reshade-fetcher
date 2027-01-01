import json
import os
import sys
import time
import urllib.error
import urllib.request
from .config import ASSET_EXTS, CACHE_FILE, CACHE_TTL_SECONDS, load_settings

API_HOST = "api." + "github.com"
RAW_HOST = "raw." + "githubusercontent.com"

def get_headers(token=""):
    headers = {"User-Agent": "ReShade-Preset-Downloader"}
    resolved = (token or load_settings().get("github_token", "")).strip()
    if resolved:
        headers["Authorization"] = f"Bearer {resolved}"
    return headers

def http_get(url, headers=None, timeout=15):
    req = urllib.request.Request(url, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.getcode(), resp.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception as e:
        raise RuntimeError(str(e))

def build_file_index(force_refresh=False, token=""):
    if not force_refresh and os.path.exists(CACHE_FILE):
        if (time.time() - os.path.getmtime(CACHE_FILE)) < CACHE_TTL_SECONDS:
            try:
                with open(CACHE_FILE, "r", encoding="utf-8") as f:
                    cached = json.load(f)
                    if isinstance(cached, dict) and cached:
                        sample = next(iter(cached.values()))
                        if isinstance(sample, list) and sample and isinstance(sample[0], list):
                            return cached
            except (json.JSONDecodeError, OSError):
                pass

    repos = load_settings().get("repos", [])
    print(f"Indexing {len(repos)} shader repositories via GitHub Trees API (cached for 24h)...")
    index = {}
    headers = get_headers(token)

    for owner, repo, branch in repos:
        api_url = f"https://{API_HOST}/repos/{owner}/{repo}/git/trees/{branch}?recursive=1"
        try:
            status, raw_data = http_get(api_url, headers=headers, timeout=12)
            if status == 403:
                print("[ERROR] GitHub API rate limit reached (HTTP 403). Add a token in Settings or wait 1 hour.")
                break
            if status == 401:
                print("[ERROR] Invalid GitHub Token (HTTP 401). Please update your token in Settings.")
                sys.exit(1)
            if status != 200:
                print(f"[SKIP] {owner}/{repo} ({branch}) -> HTTP {status}")
                continue

            tree_data = json.loads(raw_data.decode("utf-8", errors="ignore"))
            for item in tree_data.get("tree", []):
                if item.get("type") != "blob":
                    continue
                repo_path = item["path"]
                filename = os.path.basename(repo_path)
                key = filename.lower()
                if key.endswith(ASSET_EXTS):
                    raw_url = f"https://{RAW_HOST}/{owner}/{repo}/{branch}/{repo_path}"
                    entry = [raw_url, repo_path, owner, repo, branch]
                    index.setdefault(key, []).append(entry)
                    norm_subpath = repo_path.lower()
                    if norm_subpath != key:
                        index.setdefault(norm_subpath, []).append(entry)
        except Exception as e:
            print(f"[SKIP] Network error on {owner}/{repo}: {e}")

    if index:
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(index, f, indent=2)
    return index

def fetch_historical_version(owner, repo, repo_path, ini_keys, headers, compat_fn):
    commits_url = f"https://{API_HOST}/repos/{owner}/{repo}/commits?path={repo_path}&per_page=10"
    try:
        status, raw_commits = http_get(commits_url, headers=headers, timeout=12)
        if status != 200:
            return None
        for commit in json.loads(raw_commits.decode("utf-8", errors="ignore")):
            sha = commit.get("sha")
            if not sha:
                continue
            hist_url = f"https://{RAW_HOST}/{owner}/{repo}/{sha}/{repo_path}"
            f_status, f_bytes = http_get(hist_url, headers=headers, timeout=12)
            if f_status == 200:
                score, _, _ = compat_fn(ini_keys, f_bytes.decode("utf-8", errors="ignore"))
                if score >= 0.7:
                    print(f"[HISTORY MATCH] Restored compatible {repo_path} from commit {sha[:7]} ({int(score * 100)}% match)")
                    return f_bytes
    except Exception:
        pass
    return None
