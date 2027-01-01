import json
import os
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from .config import ASSET_EXTS, CACHE_FILE, CACHE_TTL_SECONDS, load_settings

API_HOST = "api." + "github.com"
API_BASE = urllib.parse.urlunsplit(("https", API_HOST, "/repos", "", ""))
RAW_BASE = urllib.parse.urlunsplit(("https", "raw." + "githubusercontent.com", "", "", ""))

def make_raw_url(owner, repo, ref, repo_path):
    return f"{RAW_BASE}/{owner}/{repo}/{ref}/{urllib.parse.quote(repo_path)}"

def _get_ssl_context():
    for ca_file in (
        "/etc/ssl/certs/ca-certificates.crt",
        "/etc/pki/tls/certs/ca-bundle.crt",
        "/etc/ssl/ca-bundle.pem",
        "/etc/ssl/cert.pem",
    ):
        if os.path.isfile(ca_file):
            return ssl.create_default_context(cafile=ca_file)
    return ssl.create_default_context()

_SSL_CTX = _get_ssl_context()

def get_headers(token=""):
    tok = token or load_settings().get("github_token", "")
    headers = {"User-Agent": "Reshade-Fetcher/1.0"}
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    return headers

def http_get(url, headers=None, timeout=20):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX) as resp:
        return resp.status, resp.read()

def build_file_index(force_refresh=False, token=""):
    repos = load_settings().get("repos", [])
    repo_sig = [f"{o}/{r}@{b}" for o, r, b in repos]

    if not force_refresh and os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                cached = json.load(f)
            if cached.get("repos") == repo_sig and (time.time() - cached.get("timestamp", 0) < CACHE_TTL_SECONDS):
                index = {k: [tuple(e) for e in v] for k, v in cached["index"].items()}
                print(f"Using cached repository index ({len(index)} entries indexed).")
                return index
        except Exception:
            pass

    print(f"Indexing {len(repos)} shader repositories via GitHub Trees API (cached for 24h)...")
    headers = get_headers(token)
    index = {}
    successful_repos = 0

    for owner, repo, branch in repos:
        tree_url = f"{API_BASE}/{owner}/{repo}/git/trees/{branch}?recursive=1"
        try:
            _, raw = http_get(tree_url, headers=headers, timeout=20)
            data = json.loads(raw.decode("utf-8"))
            successful_repos += 1
            for item in data.get("tree", []):
                if item.get("type") != "blob":
                    continue
                path = item["path"]
                filename = os.path.basename(path)
                lower_name = filename.lower()
                if lower_name.endswith(ASSET_EXTS):
                    raw_url = make_raw_url(owner, repo, branch, path)
                    entry = (raw_url, path, owner, repo, branch)
                    index.setdefault(lower_name, []).append(entry)
                    norm_path = path.replace("\\", "/").lower()
                    if norm_path != lower_name:
                        index.setdefault(norm_path, []).append(entry)
        except urllib.error.HTTPError as e:
            if e.code == 403:
                print(f"\n[ERROR] GitHub API rate limit reached on {owner}/{repo}.")
                print("Tip: Save a free GitHub Personal Access Token in the Settings tab or pass --token.")
                break
            print(f"[SKIP] {owner}/{repo}@{branch} returned HTTP {e.code}")
        except Exception as e:
            print(f"[SKIP] Network error on {owner}/{repo}: {e}")

    if successful_repos == 0:
        return {}

    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump({"timestamp": time.time(), "repos": repo_sig, "index": index}, f)
    print(f"Indexed {len(index)} unique shader/texture paths across {successful_repos} repos.\n")
    return index

def fetch_historical_version(owner, repo, repo_path, ini_keys, headers, compat_fn):
    commits_url = (
        f"{API_BASE}/{owner}/{repo}/commits"
        f"?path={urllib.parse.quote(repo_path)}&per_page=15"
    )
    try:
        _, raw = http_get(commits_url, headers=headers, timeout=15)
        commits = json.loads(raw.decode("utf-8"))
    except Exception:
        return None, None

    for c in commits[1:]:
        sha = c.get("sha")
        if not sha:
            continue
        raw_url = make_raw_url(owner, repo, sha, repo_path)
        try:
            status, raw_bytes = http_get(raw_url, headers=headers, timeout=15)
            if status == 200:
                score, _, _ = compat_fn(ini_keys, raw_bytes.decode("utf-8", errors="ignore"))
                if score >= 0.7:
                    print(f"[HISTORY MATCH] Restored compatible commit {sha[:7]} for {os.path.basename(repo_path)}")
                    return raw_bytes, sha
        except Exception:
            continue
    return None, None

def search_github_fallback(filename, headers):
    """Searches GitHub code API (when token is set) and recent commits for unlisted/renamed shaders."""
    results = []
    seen = set()
    lower_target = filename.lower()

    # 1. Global GitHub Code Search (works when Authorization token is present)
    if "Authorization" in headers:
        q = urllib.parse.quote(f"filename:{filename} path:Shaders")
        search_url = urllib.parse.urlunsplit(("https", API_HOST, "/search/code", f"q={q}&per_page=8", ""))
        try:
            _, raw = http_get(search_url, headers=headers, timeout=15)
            for it in json.loads(raw.decode("utf-8")).get("items", []):
                repo_info = it.get("repository", {})
                full_name = repo_info.get("full_name", "")
                path = it.get("path", "")
                if "/" in full_name and os.path.basename(path).lower() == lower_target:
                    owner, repo = full_name.split("/", 1)
                    branch = repo_info.get("default_branch", "main")
                    raw_url = make_raw_url(owner, repo, branch, path)
                    if raw_url not in seen:
                        seen.add(raw_url)
                        results.append((raw_url, path, owner, repo, branch))
        except Exception:
            pass

    if results:
        print(f"[GITHUB SEARCH] Found {filename} in {results[0][2]}/{results[0][3]}")
        return results

    # 2. Case-insensitive commit history check on configured repos (catches deleted/renamed shaders like uFakeHDR.fx)
    if lower_target.endswith(".fx"):
        for owner, repo, _ in load_settings().get("repos", []):
            commits_url = f"{API_BASE}/{owner}/{repo}/commits?per_page=15"
            try:
                _, raw = http_get(commits_url, headers=headers, timeout=10)
                commits = json.loads(raw.decode("utf-8"))
                for c in commits[:10]:
                    sha = c.get("sha")
                    if not sha:
                        continue
                    tree_url = f"{API_BASE}/{owner}/{repo}/git/trees/{sha}?recursive=1"
                    _, traw = http_get(tree_url, headers=headers, timeout=10)
                    for item in json.loads(traw.decode("utf-8")).get("tree", []):
                        p = item.get("path", "")
                        if item.get("type") == "blob" and os.path.basename(p).lower() == lower_target:
                            raw_url = make_raw_url(owner, repo, sha, p)
                            if raw_url not in seen:
                                seen.add(raw_url)
                                print(f"[HISTORY SEARCH] Found {os.path.basename(p)} in {owner}/{repo}@{sha[:7]}")
                                return [(raw_url, p, owner, repo, sha)]
            except Exception:
                continue

    return results
