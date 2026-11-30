#!/usr/bin/env python3
"""Regenere kstuff-ng.json depuis la derniere release de EchoStretch/kstuff-ng."""
import hashlib, json, os, urllib.request

UPSTREAM = os.environ.get("UPSTREAM", "EchoStretch/kstuff-ng")
ASSET = os.environ.get("ASSET", "kstuff.elf")
INCLUDE_PRERELEASE = os.environ.get("INCLUDE_PRERELEASE", "true").lower() == "true"
OUT = os.environ.get("OUT", "kstuff-ng.json")
LOCAL_RELEASES = os.environ.get("RELEASES_FILE")  # pour les tests hors ligne


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "kstuff-source-updater"})
    tok = os.environ.get("GITHUB_TOKEN")
    if tok and "api.github.com" in url:
        req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main():
    if LOCAL_RELEASES:
        releases = json.load(open(LOCAL_RELEASES))
    else:
        releases = json.loads(get(f"https://api.github.com/repos/{UPSTREAM}/releases"))

    # ne pas se fier a l'ordre de l'API : on trie par date de publication
    releases = sorted(releases, key=lambda r: r.get("published_at") or r.get("created_at") or "", reverse=True)
    for rel in releases:
        if rel.get("draft"):
            continue
        if rel.get("prerelease") and not INCLUDE_PRERELEASE:
            continue
        asset = next((a for a in rel.get("assets", []) if a["name"] == ASSET), None)
        if asset:
            break
    else:
        raise SystemExit("Aucune release avec le fichier " + ASSET)

    url = asset["browser_download_url"]
    digest = (asset.get("digest") or "").removeprefix("sha256:")
    if len(digest) != 64:
        digest = hashlib.sha256(get(url)).hexdigest()

    tag = rel["tag_name"]
    desc = f"Kstuff-ng par EchoStretch ({tag}"
    desc += ", pre-version)" if rel.get("prerelease") else ")"
    data = {
        "name": "kstuff-ng",
        "payloads": [{
            "name": "kstuff-ng",
            "filename": ASSET,
            "url": url,
            "description": desc + ". Firmware 1.00-13.60.",
            "version": tag,
            "category": "Kernel Exploit",
            "checksum": digest,
        }],
    }
    new = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    old = open(OUT).read() if os.path.exists(OUT) else ""
    if new != old:
        open(OUT, "w").write(new)
        print("Mis a jour ->", tag)
    else:
        print("Deja a jour:", tag)


if __name__ == "__main__":
    main()
