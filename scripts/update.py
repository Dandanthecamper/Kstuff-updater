#!/usr/bin/env python3
"""Regenere kstuff-ng.json (note courte "nouveautes") et CHANGELOG.md (journal complet)
depuis les releases de EchoStretch/kstuff-ng."""
import hashlib, json, os, re, urllib.request

UPSTREAM = os.environ.get("UPSTREAM", "EchoStretch/kstuff-ng")
ASSET = os.environ.get("ASSET", "kstuff.elf")
INCLUDE_PRERELEASE = os.environ.get("INCLUDE_PRERELEASE", "true").lower() == "true"
OUT = os.environ.get("OUT", "kstuff-ng.json")
CHANGELOG = os.environ.get("CHANGELOG", "CHANGELOG.md")
README = os.environ.get("README", "README.md")
LOCAL_RELEASES = os.environ.get("RELEASES_FILE")  # pour les tests hors ligne
BRIEF_MAX = 150

SKIP = re.compile(r"github\.com|https?://|thanks|thank you|original source|contributors|full changelog|sha-?256|^#{1,6}\s", re.I)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "kstuff-source-updater"})
    tok = os.environ.get("GITHUB_TOKEN")
    if tok and "api.github.com" in url:
        req.add_header("Authorization", f"Bearer {tok}")
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def brief_items(body):
    """Points de la release, sans credits ni liens."""
    items = []
    lines = (body or "").replace("\r", "").splitlines()
    # s'il y a une section "Changelog", on ne garde que ce qui la suit
    idx = next((i for i, l in enumerate(lines) if re.search(r"changelog", l, re.I) and not re.search(r"full changelog", l, re.I)), None)
    if idx is not None:
        first = re.sub(r"^.*?changelog:?\s*", "", lines[idx], flags=re.I)
        lines = ([first] if first.strip() else []) + lines[idx + 1:]
    for line in lines:
        line = line.strip()
        if not line or SKIP.search(line):
            continue
        line = re.sub(r"^[\-\*•\U0001F539\s]+", "", line)          # puces / emoji
        line = re.sub(r"^changelog:?\s*", "", line, flags=re.I)
        line = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", line)            # [texte](url) -> texte
        line = re.sub(r"\s*(,|-)?\s*(by|thanks to|thanks)\s+@[\w-]+", "", line, flags=re.I)
        line = re.sub(r"@[\w-]+", "", line)
        line = re.sub(r"[*_`]", "", line).strip(" .;:-")
        if line and not re.match(r"(changes since|supports firmware|what.?s (changed|new)|kstuff-ng [\d.]+ ?(beta)?)", line, re.I):
            items.append(line)
    return items


def brief(body):
    """Note courte pour le payload."""
    text = "; ".join(brief_items(body))
    if len(text) > BRIEF_MAX:
        text = text[: BRIEF_MAX - 1].rsplit(" ", 1)[0].rstrip(";,. ") + "…"
    return text


def build_changelog(releases):
    out = ["# Changelog", "",
           f"Generated automatically from the releases of [{UPSTREAM}](https://github.com/{UPSTREAM}/releases).", ""]
    for rel in releases:
        date = (rel.get("published_at") or "")[:10]
        tag = rel["tag_name"]
        kind = " (pre-release)" if rel.get("prerelease") else ""
        out += [f"## {tag}{kind} — {date}", ""]
        body = re.sub(r"^#{1,6}\s", "### ", (rel.get("body") or "").strip(), flags=re.M)  # titres sous le ##
        out += [body if body else "_No release notes._", "",
                f"[Release page]({rel.get('html_url', f'https://github.com/{UPSTREAM}/releases/tag/{tag}')})", ""]
    return "\n".join(out).rstrip() + "\n"


def update_readme(rel, url, digest):
    """Remplace le bloc entre les marqueurs LATEST du README par la derniere version."""
    if not os.path.exists(README):
        return False
    text = open(README).read()
    m = re.search(r"<!-- LATEST:START -->.*?<!-- LATEST:END -->", text, re.S)
    if not m:
        return False
    tag = rel["tag_name"]
    date = (rel.get("published_at") or "")[:10]
    kind = " (pre-release)" if rel.get("prerelease") else ""
    lines = [f"**{tag}{kind}** · released {date} · [Download kstuff.elf]({url}) · [Release page]({rel.get('html_url', '')})", ""]
    for it in brief_items(rel.get("body")):
        lines.append(f"- {it}")
    lines += ["", f"SHA-256: `{digest}`", "", "_Updated automatically. Full history in [CHANGELOG.md](CHANGELOG.md)._"]
    block = "<!-- LATEST:START -->\n" + "\n".join(lines) + "\n<!-- LATEST:END -->"
    return write_if_changed(README, text[:m.start()] + block + text[m.end():])


def write_if_changed(path, new):
    old = open(path).read() if os.path.exists(path) else ""
    if new != old:
        open(path, "w").write(new)
        return True
    return False


def main():
    if LOCAL_RELEASES:
        releases = json.load(open(LOCAL_RELEASES))
    else:
        releases = json.loads(get(f"https://api.github.com/repos/{UPSTREAM}/releases"))

    # ne pas se fier a l'ordre de l'API : tri par date de publication
    releases = sorted(releases, key=lambda r: r.get("published_at") or r.get("created_at") or "", reverse=True)
    releases = [r for r in releases if not r.get("draft") and (INCLUDE_PRERELEASE or not r.get("prerelease"))]

    for rel in releases:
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
    desc = f"Kstuff-ng by EchoStretch ({tag}{', pre-release' if rel.get('prerelease') else ''}). Firmware 1.00-13.60."
    note = brief(rel.get("body"))
    if note:
        desc += f" New in {tag}: {note}"

    data = {
        "name": "kstuff-ng",
        "payloads": [{
            "name": "kstuff-ng",
            "filename": ASSET,
            "url": url,
            "description": desc,
            "version": tag,
            "category": "Kernel Exploit",
            "checksum": digest,
        }],
    }
    a = write_if_changed(OUT, json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    b = write_if_changed(CHANGELOG, build_changelog(releases))
    c = update_readme(rel, url, digest)
    print("Updated ->" if (a or b or c) else "Already up to date:", tag)


if __name__ == "__main__":
    main()
