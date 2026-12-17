"""Download the CC0 art a project's Showcase map uses, verify every file, and write CREDITS.md.

The art is not committed to git (it is several GB). This script rebuilds it exactly:

    python -I Tools/fetch_assets.py            # download what is missing, verify everything
    python -I Tools/fetch_assets.py --credits  # only rewrite CREDITS.md

Inputs (next to this script):
    assets_manifest.json   what to download, written by hand:
        {"dest": "../<UEProject>/ArtSource",
         "assets": [
           {"source": "polyhaven", "id": "hidden_alley_wall_01", "kind": "model",   "res": "2k", "format": "gltf"},
           {"source": "polyhaven", "id": "rocky_trail",          "kind": "texture", "res": "2k", "format": "gltf"},
           {"source": "polyhaven", "id": "kloppenheim_06_puresky","kind": "hdri",   "res": "4k", "format": "hdr"},
           {"source": "ambientcg", "id": "Concrete034", "variant": "2K-JPG"},
           {"source": "url", "id": "wind_loop", "url": "https://...", "license": "CC0 1.0",
            "page": "https://...", "author": "...", "file": "wind_loop.ogg"}]}
Outputs:
    assets_lock.json       size + sha256 of every downloaded file, pinned on first download and checked afterwards
    <dest>/<source>/<id>/  the files
    ../CREDITS.md          one row per asset: name, author, licence, link

Only CC0 sources are accepted: Poly Haven and ambientCG publish everything as CC0; a "url" entry must state
"CC0 1.0" or "Public Domain" in its "license" field, checked by hand on its page before it is added.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import time
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "ue-portfolio-asset-fetch/1.0"}
CC0_LICENSES = {"CC0 1.0", "Public Domain"}


def http_json(url: str):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def file_hash(path: str, algo: str) -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, path: str, size=None, md5=None, retries=3) -> None:
    """Download url to path unless a file with the expected size (and md5) is already there."""
    if os.path.exists(path) and (size is None or os.path.getsize(path) == size):
        if md5 is None or file_hash(path, "md5") == md5:
            return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".part"
    for attempt in range(1, retries + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(tmp, "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            if size is not None and os.path.getsize(tmp) != size:
                raise IOError(f"size {os.path.getsize(tmp)} != {size}")
            if md5 is not None and file_hash(tmp, "md5") != md5:
                raise IOError("md5 mismatch")
            os.replace(tmp, path)
            return
        except Exception as e:  # network errors and bad files are retried, then reported
            print(f"  retry {attempt}/{retries} {os.path.basename(path)}: {e}", flush=True)
            time.sleep(3 * attempt)
    raise SystemExit(f"FAILED: {url}")


def polyhaven_files(a: dict):
    """Yield (url, relative path, size, md5) for one Poly Haven asset at the requested resolution."""
    files = http_json(f"https://api.polyhaven.com/files/{a['id']}")
    res, fmt = a["res"], a["format"]
    if a["kind"] == "hdri":
        e = files["hdri"][res][fmt]
        yield e["url"], os.path.basename(e["url"]), e["size"], e["md5"]
        return
    e = files[fmt][res][fmt]  # "gltf" or "fbx" bundle: main file plus its textures in "include"
    yield e["url"], os.path.basename(e["url"]), e["size"], e["md5"]
    for rel, inc in e.get("include", {}).items():
        yield inc["url"], rel, inc["size"], inc["md5"]


def ambientcg_files(a: dict):
    info = http_json(f"https://ambientcg.com/api/v2/full_json?id={a['id']}&include=downloadData")["foundAssets"][0]
    for d in info["downloadFolders"]["default"]["downloadFiletypeCategories"]["zip"]["downloads"]:
        if d["attribute"] == a["variant"]:
            yield d["downloadLink"], d["fileName"], d["size"], None
            return
    raise SystemExit(f"ambientCG {a['id']}: no variant {a['variant']}")


def credit_row(a: dict) -> str:
    if a["source"] == "polyhaven":
        info = http_json(f"https://api.polyhaven.com/info/{a['id']}")
        authors = ", ".join(info.get("authors", {}).keys()) or "Poly Haven"
        return f"| {info.get('name', a['id'])} | {authors} | CC0 1.0 | https://polyhaven.com/a/{a['id']} |"
    if a["source"] == "ambientcg":
        return f"| {a['id']} | ambientCG (Lennart Demes) | CC0 1.0 | https://ambientcg.com/view?id={a['id']} |"
    return f"| {a['id']} | {a['author']} | {a['license']} | {a['page']} |"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--credits", action="store_true", help="only rewrite CREDITS.md")
    args = ap.parse_args()

    manifest = json.load(open(os.path.join(HERE, "assets_manifest.json"), encoding="utf-8"))
    dest_root = os.path.normpath(os.path.join(HERE, manifest["dest"]))
    lock_path = os.path.join(HERE, "assets_lock.json")
    lock = json.load(open(lock_path, encoding="utf-8")) if os.path.exists(lock_path) else {}

    for a in manifest["assets"]:
        if a["source"] == "url" and a.get("license") not in CC0_LICENSES:
            raise SystemExit(f"{a['id']}: licence '{a.get('license')}' is not CC0 / Public Domain")

    if not args.credits:
        for a in manifest["assets"]:
            folder = os.path.join(dest_root, a["source"], a["id"])
            print(f"{a['source']}/{a['id']}", flush=True)
            if a["source"] == "polyhaven":
                items = list(polyhaven_files(a))
            elif a["source"] == "ambientcg":
                items = list(ambientcg_files(a))
            else:
                items = [(a["url"], a["file"], None, None)]
            for url, rel, size, md5 in items:
                path = os.path.join(folder, rel)
                key = f"{a['source']}/{a['id']}/{rel}".replace("\\", "/")
                pinned = lock.get(key)
                download(url, path, size if size is not None else (pinned or {}).get("size"), md5)
                sha = file_hash(path, "sha256")
                if pinned and pinned["sha256"] != sha:
                    raise SystemExit(f"{key}: sha256 differs from assets_lock.json (the source changed the file)")
                lock[key] = {"url": url, "size": os.path.getsize(path), "sha256": sha}
                if path.endswith(".zip"):  # ambientCG ships a zip of texture maps
                    with zipfile.ZipFile(path) as z:
                        z.extractall(folder)
        with open(lock_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(lock, f, indent=1, sort_keys=True)

    rows = [credit_row(a) for a in manifest["assets"]]
    credits = os.path.normpath(os.path.join(HERE, "..", "CREDITS.md"))
    with open(credits, "w", encoding="utf-8", newline="\n") as f:
        f.write("# Credits\n\nCode, design, docs, benchmarks and media: **Krish Gangani**.\n\n"
                "The Showcase map uses only CC0 (public-domain) art, listed below, plus Epic Games' UE5 mannequins "
                "where characters appear (free for Unreal Engine projects under the Unreal Engine EULA; not CC0). "
                "CC0 needs no attribution; it is given anyway. The art is not stored in this repository: "
                "`python -I Tools/fetch_assets.py` downloads it and checks every file against `Tools/assets_lock.json`.\n\n"
                "The benchmark maps contain no third-party art; every measured number comes from them.\n\n"
                "| Asset | Author | Licence | Source |\n|---|---|---|---|\n" + "\n".join(rows) + "\n")
    print(f"OK: {len(manifest['assets'])} assets; credits -> {credits}")


if __name__ == "__main__":
    sys.exit(main())
