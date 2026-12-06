#!/usr/bin/env python3
"""
SAN Digital Cinematic Intelligence OS (V19.0)
Permission-Aware Visual Asset Intelligence & Provenance Registry
- Acquires verified CC0 / Public Domain / CC-BY / CC-BY-SA assets from:
  1. Poly Haven API (CC0 HDRIs for Blender 5.0 PBR lighting)
  2. NASA Images API (Public Domain US Gov orbital photography)
  3. Wikimedia Commons API (individually license-checked high-res photography)
- Strictly rejects NC, ND, or unverified licenses.
- Computes SHA-256 checksums and outputs Asset_Provenance_and_Licensing_Report.md.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import cv2
import numpy as np

UA = "SAN-Digital-Documentary-Studio/19.0 (https://github.com/sandigitalofficial-bot/san-digital-documentary-studio; contact: sandigital)"
ALLOWED_LICENSE_PATTERNS = (
    r"^cc0",
    r"^public domain",
    r"^pd[- ]",
    r"^cc[- ]by(\s|\-)[0-9]",
    r"^cc[- ]by[- ]sa",
)
DISALLOWED_PATTERNS = (r"nc", r"nd", r"fair use", r"copyrighted", r"non-free")


def http_get_json(url: str, timeout: int = 20) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_download(url: str, dest: Path, timeout: int = 30) -> str:
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    dest.write_bytes(data)
    return hashlib.sha256(data).hexdigest()


def is_license_admitted(license_short: str) -> bool:
    low = license_short.strip().lower()
    if not low:
        return False
    if any(re.search(bad, low) for bad in DISALLOWED_PATTERNS):
        return False
    return any(re.search(ok, low) for ok in ALLOWED_LICENSE_PATTERNS)


def strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "").replace("\n", " ").strip()


def normalize_16x9_plate(raw_path: Path, out_jpg: Path, min_luma: float = 16.0) -> bool:
    img = cv2.imread(str(raw_path), cv2.IMREAD_COLOR)
    if img is None or img.shape[0] < 400 or img.shape[1] < 600:
        return False
    if float(np.mean(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))) < min_luma:
        return False
    h, w = img.shape[:2]
    target_ratio = 16.0 / 9.0
    cur_ratio = w / h
    if cur_ratio > target_ratio:
        new_w = int(round(h * target_ratio))
        x0 = (w - new_w) // 2
        crop = img[:, x0 : x0 + new_w]
    else:
        new_h = int(round(w / target_ratio))
        y0 = (h - new_h) // 2
        crop = img[y0 : y0 + new_h, :]
    resized = cv2.resize(crop, (1920, 1080), interpolation=cv2.INTER_LANCZOS4)
    cv2.imwrite(str(out_jpg), resized, [int(cv2.IMWRITE_JPEG_QUALITY), 94])
    return True


def fetch_polyhaven_hdri(hdri_id: str, dest_dir: Path) -> dict[str, Any] | None:
    try:
        files = http_get_json(f"https://api.polyhaven.com/files/{hdri_id}")
        # Prefer EXR (natively supported in all Blender builds) or HDR fallback
        if "exr" in files.get("hdri", {}).get("1k", {}):
            hdr_url = files["hdri"]["1k"]["exr"]["url"]
            ext = "exr"
        else:
            hdr_url = files["hdri"]["1k"]["hdr"]["url"]
            ext = "hdr"
        out_hdr = dest_dir / f"{hdri_id}_1k.{ext}"
        sha = http_download(hdr_url, out_hdr)
        return {
            "asset_key": f"hdri_{hdri_id}",
            "source_platform": "Poly Haven",
            "title": hdri_id,
            "author": "Poly Haven Contributors",
            "license": "CC0 1.0 Public Domain",
            "commercial_permitted": True,
            "source_url": f"https://polyhaven.com/a/{hdri_id}",
            "file_path": str(out_hdr),
            "sha256": sha,
            "status": "VERIFIED_ADMITTED",
        }
    except Exception as exc:
        print(f"[AssetIntel] Poly Haven {hdri_id} unavailable ({exc})")
        return None


def fetch_nasa_image(asset_key: str, query: str, dest_dir: Path, pick_index: int = 0) -> dict[str, Any] | None:
    try:
        q = urllib.parse.quote(query)
        data = http_get_json(f"https://images-api.nasa.gov/search?q={q}&media_type=image")
        items = data.get("collection", {}).get("items", [])
        for item in items[pick_index : pick_index + 8]:
            meta = item.get("data", [{}])[0]
            nasa_id = meta.get("nasa_id", "")
            title = meta.get("title", asset_key)
            center = meta.get("center", "NASA")
            # Prefer large/orig jpg from asset manifest
            manifest = http_get_json(item["href"])
            jpgs = [u for u in manifest if u.lower().endswith((".jpg", ".jpeg")) and ("~large" in u or "~orig" in u or "~medium" in u)]
            if not jpgs:
                continue
            # Prefer ~large to keep fast & sharp
            chosen = next((u for u in jpgs if "~large" in u), jpgs[0])
            raw_path = dest_dir / f"{asset_key}_raw.jpg"
            out_jpg = dest_dir / f"{asset_key}.jpg"
            sha = http_download(chosen, raw_path)
            if normalize_16x9_plate(raw_path, out_jpg):
                raw_path.unlink(missing_ok=True)
                return {
                    "asset_key": asset_key,
                    "source_platform": "NASA Images API",
                    "title": title,
                    "author": f"NASA ({center})",
                    "license": "Public Domain (PD-USGov-NASA)",
                    "commercial_permitted": True,
                    "source_url": f"https://images.nasa.gov/details/{nasa_id}",
                    "file_path": str(out_jpg),
                    "sha256": sha,
                    "status": "VERIFIED_ADMITTED",
                }
    except Exception as exc:
        print(f"[AssetIntel] NASA query '{query}' failed ({exc})")
    return None


def fetch_wikimedia_image(asset_key: str, queries: list[str], dest_dir: Path) -> dict[str, Any] | None:
    for query in queries:
        try:
            q = urllib.parse.quote(query)
            url = (
                "https://commons.wikimedia.org/w/api.php?action=query&format=json"
                f"&generator=search&gsrnamespace=6&gsrsearch={q}&gsrlimit=12"
                "&prop=imageinfo&iiprop=url|size|mime|extmetadata&iiurlwidth=1920"
            )
            data = http_get_json(url)
            pages = data.get("query", {}).get("pages", {})
            for page in pages.values():
                ii = (page.get("imageinfo") or [{}])[0]
                mime = ii.get("mime", "")
                if mime not in {"image/jpeg", "image/png"}:
                    continue
                w = int(ii.get("width", 0))
                h = int(ii.get("height", 0))
                if w < 1000 or h < 550 or w <= h * 0.95:
                    continue
                ext = ii.get("extmetadata", {})
                lic = strip_html(ext.get("LicenseShortName", {}).get("value", ""))
                if not is_license_admitted(lic):
                    continue
                author = strip_html(ext.get("Artist", {}).get("value", "Wikimedia Commons Contributor"))[:100]
                dl_url = ii.get("thumburl") or ii.get("url")
                if not dl_url:
                    continue
                raw_path = dest_dir / f"{asset_key}_raw.img"
                out_jpg = dest_dir / f"{asset_key}.jpg"
                sha = http_download(dl_url, raw_path)
                if normalize_16x9_plate(raw_path, out_jpg):
                    raw_path.unlink(missing_ok=True)
                    return {
                        "asset_key": asset_key,
                        "source_platform": "Wikimedia Commons",
                        "title": page.get("title", asset_key),
                        "author": author or "Wikimedia Commons Contributor",
                        "license": lic,
                        "commercial_permitted": True,
                        "source_url": ii.get("descriptionurl", dl_url),
                        "file_path": str(out_jpg),
                        "sha256": sha,
                        "status": "VERIFIED_ADMITTED",
                    }
        except Exception as exc:
            print(f"[AssetIntel] Wikimedia query '{query}' error ({exc})")
    return None


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: asset_intelligence.py <build_dir> <deliverables_dir>")
        return 1

    build_dir = Path(sys.argv[1])
    deliverables_dir = Path(sys.argv[2])
    assets_dir = build_dir / "licensed_assets"
    hdri_dir = build_dir / "hdris"
    assets_dir.mkdir(parents=True, exist_ok=True)
    hdri_dir.mkdir(parents=True, exist_ok=True)
    deliverables_dir.mkdir(parents=True, exist_ok=True)

    registry: list[dict[str, Any]] = []

    # 1. Poly Haven CC0 HDRIs for Blender 5.0 PBR lighting
    for hdri_id in ["studio_small_09", "moonless_golf"]:
        rec = fetch_polyhaven_hdri(hdri_id, hdri_dir)
        if rec:
            registry.append(rec)

    # 2. NASA Public Domain Orbital Photography
    for key, q, idx in [
        ("nasa_earth_sunrise", "earth sunrise horizon international space station", 0),
        ("nasa_earth_horizon_gold", "orbital sunrise earth atmosphere iss", 1),
    ]:
        rec = fetch_nasa_image(key, q, assets_dir, pick_index=idx)
        if rec:
            registry.append(rec)

    # 3. Wikimedia Commons Individually License-Verified Scientific & Documentary Plates
    wiki_targets = [
        ("wiki_night_sky_human", ["milky way silhouette person stars", "stargazing silhouette night sky"]),
        ("wiki_brain_connectome", ["brain tractography diffusion MRI", "human connectome white matter fibers"]),
        ("wiki_supercomputer", ["Frontier supercomputer Oak Ridge", "Summit supercomputer racks", "CERN data center servers"]),
        ("wiki_go_board", ["Go board stones goban", "Go game board close up"]),
        ("wiki_human_eye_macro", ["human iris macro eye close up", "blue eye macro photography"]),
        ("wiki_silicon_wafer", ["silicon wafer semiconductor close up", "integrated circuit die macro", "CPU wafer lithography"]),
        ("wiki_futuristic_skyline", ["Tokyo skyline night skyscrapers", "Shanghai Pudong skyline twilight"]),
        ("wiki_biotech_robotics_lab", ["modern laboratory scientist microscope", "robotic arm laboratory"]),
        ("wiki_fusion_tokamak", ["JET tokamak plasma interior", "Wendelstein 7-X plasma", "ITER tokamak interior"]),
    ]
    for key, queries in wiki_targets:
        rec = fetch_wikimedia_image(key, queries, assets_dir)
        if rec:
            registry.append(rec)
        else:
            registry.append(
                {
                    "asset_key": key,
                    "source_platform": "Fallback",
                    "title": key,
                    "author": "SAN Digital Procedural Fallback",
                    "license": "Original (SAN Digital)",
                    "commercial_permitted": True,
                    "source_url": "N/A",
                    "file_path": "",
                    "sha256": "N/A",
                    "status": "FALLBACK_USED",
                }
            )

    (build_dir / "asset_registry.json").write_text(json.dumps(registry, indent=2), encoding="utf-8")

    # Generate Asset_Provenance_and_Licensing_Report.md
    verified_cnt = sum(1 for r in registry if r["status"] == "VERIFIED_ADMITTED")
    lines = [
        "# Asset Provenance & Commercial Licensing Report (V19.0)",
        "",
        f"- **Verified Individually Licensed External Assets Admitted:** `{verified_cnt} / {len(registry)}`",
        "- **License Gate:** Strictly admits only `CC0`, `Public Domain`, `PD-USGov-NASA`, `CC BY`, and `CC BY-SA`. Any `NC`, `ND`, or unverified asset is automatically rejected.",
        "- **Total Licensing Cost:** `PKR 0`",
        "",
        "| Asset Key | Platform | Verified License | Author / Attribution | Source URL | SHA-256 (prefix) | Status |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for r in registry:
        sha_short = (r.get("sha256") or "N/A")[:12]
        lines.append(
            f"| `{r['asset_key']}` | {r['source_platform']} | `{r['license']}` | {r['author']} | {r['source_url']} | `{sha_short}` | `{r['status']}` |"
        )
    (deliverables_dir / "Asset_Provenance_and_Licensing_Report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"[AssetIntel] Admitted {verified_cnt}/{len(registry)} verified licensed assets -> Asset_Provenance_and_Licensing_Report.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
