#!/usr/bin/env python3
"""Render profile/hf.svg and profile/hf-dark.svg from the public Hugging Face API.

No token needed (public data only). Groups and notes come from hf/dashboard/catalog.json,
the same file the dashboard Space uses. Exits non-zero on any fetch error so the
workflow keeps the last good card instead of committing a broken one.
"""
import json
import re
import sys
import urllib.request
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = json.loads((ROOT / "hf/dashboard/catalog.json").read_text())
USER = CATALOG["user"]
API = "https://huggingface.co/api"
OUT = ROOT / "profile"

THEMES = {
    "hf.svg": dict(bg="#ffffff", border="#d0d7de", title="#0969da", text="#1f2328", muted="#59636e", accent="#0969da", rule="#d8dee4"),
    "hf-dark.svg": dict(bg="#0d1117", border="#30363d", title="#4493f8", text="#e6edf3", muted="#8b949e", accent="#4493f8", rule="#21262d"),
}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-cards"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def fmt(n):
    n = n or 0
    return f"{n / 1000:.1f}k" if n >= 10000 else f"{n:,}"


def quant(mid, tags):
    if mid in CATALOG.get("quant", {}):
        return CATALOG["quant"][mid]
    name = mid.split("/")[-1]
    parts = []
    bpw = re.search(r"([\d.]+)bpw", name)
    if "EXL3" in name:
        parts.append("EXL3" + (f" {bpw.group(1)} bpw" if bpw else ""))
    iq = re.search(r"(UD-)?IQ(\d)(XXS|XS|S|M)\b", name)
    if iq:
        parts.append(f"{iq.group(1) or ''}IQ{iq.group(2)}_{iq.group(3)}")
    if not parts and "gguf" in (tags or []):
        parts.append("GGUF")
    return " · ".join(parts)


def main():
    exp = "&".join(f"expand[]={e}" for e in ("downloads", "downloadsAllTime", "likes", "lastModified", "tags"))
    models = get(f"{API}/models?author={USER}&limit=1000&{exp}")
    dexp = "&".join(f"expand[]={e}" for e in ("downloads", "downloadsAllTime", "likes", "lastModified"))
    datasets = get(f"{API}/datasets?author={USER}&limit=1000&{dexp}")

    items = [dict(m, key=m["id"], kind="model") for m in models] + [
        dict(d, key=f"datasets/{d['id']}", kind="dataset") for d in datasets
    ]
    groups = {g["key"]: [] for g in CATALOG["groups"]}
    for it in items:
        for g in CATALOG["groups"]:
            if not g["match"] or re.search(g["match"], it["key"]):
                groups[g["key"]].append(it)
                break

    # Rows: every repo in the main groups; the experiment group is folded into one summary row.
    rows = []
    for key in ("1214", "1017", "data", "other"):
        for it in sorted(groups.get(key, []), key=lambda i: -(i.get("downloads") or 0)):
            label = it["id"].split("/")[-1].replace("DeepSeek-V4.1-Flash-", "DSv4.1-Flash-")
            kind = quant(it["id"], it.get("tags")) if it["kind"] == "model" else "dataset"
            rows.append((label, kind, it.get("downloads"), it.get("downloadsAllTime"), it.get("likes")))
        if key == "1017" and groups.get("1017x"):
            ex = groups["1017x"]
            rows.append((
                f"+ {len(ex)} DSv4.1-Flash-1017 pruning / IQ1–IQ2 experiments",
                "GGUF",
                sum(i.get("downloads") or 0 for i in ex),
                sum(i.get("downloadsAllTime") or 0 for i in ex),
                sum(i.get("likes") or 0 for i in ex),
            ))

    tot30 = sum(i.get("downloads") or 0 for i in items)
    totall = sum(i.get("downloadsAllTime") or 0 for i in items)
    likes = sum(i.get("likes") or 0 for i in items)
    W, top, rh = 740, 86, 26
    H = top + rh * len(rows) + 18
    cols = (20, 400, 600, 670, 720)  # label, quant, 30d (right), all (right), likes (right)

    for fname, t in THEMES.items():
        out = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(USER)} on Hugging Face">',
            "<style>text{font-family:'Segoe UI',Ubuntu,'Helvetica Neue',Sans-Serif}"
            f".t{{font:600 18px 'Segoe UI',Ubuntu,Sans-Serif;fill:{t['title']}}}.s{{font-size:12px;fill:{t['muted']}}}"
            f".h{{font-size:11px;font-weight:600;fill:{t['muted']}}}.r{{font-size:13px;fill:{t['text']}}}.q{{font-size:12px;fill:{t['accent']}}}</style>",
            f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="6" fill="{t["bg"]}" stroke="{t["border"]}"/>',
            f'<text x="20" y="32" class="t">🤗 {escape(USER)} on Hugging Face</text>',
            f'<text x="{W - 20}" y="32" class="s" text-anchor="end">{len(models)} models · {len(datasets)} dataset{"s" if len(datasets) != 1 else ""} · {fmt(tot30)} downloads / 30 d · {fmt(totall)} all time · {likes} likes</text>',
            f'<text x="{cols[0]}" y="66" class="h">REPO</text><text x="{cols[1]}" y="66" class="h">QUANT</text>'
            f'<text x="{cols[2]}" y="66" class="h" text-anchor="end">DL 30 D</text><text x="{cols[3]}" y="66" class="h" text-anchor="end">DL ALL</text>'
            f'<text x="{cols[4]}" y="66" class="h" text-anchor="end">♥</text>',
            f'<line x1="20" y1="74" x2="{W - 20}" y2="74" stroke="{t["rule"]}"/>',
        ]
        for i, (label, kind, d30, dall, lk) in enumerate(rows):
            y = top + rh * i + 9
            out.append(
                f'<text x="{cols[0]}" y="{y}" class="r">{escape(label)}</text>'
                f'<text x="{cols[1]}" y="{y}" class="q">{escape(kind)}</text>'
                f'<text x="{cols[2]}" y="{y}" class="r" text-anchor="end">{fmt(d30)}</text>'
                f'<text x="{cols[3]}" y="{y}" class="r" text-anchor="end">{fmt(dall)}</text>'
                f'<text x="{cols[4]}" y="{y}" class="r" text-anchor="end">{lk or 0}</text>'
            )
        out.append("</svg>")
        OUT.mkdir(exist_ok=True)
        (OUT / fname).write_text("\n".join(out) + "\n")
    print(f"wrote {len(rows)} rows")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # keep the previous card on any failure
        print(f"hf_card failed: {e}", file=sys.stderr)
        sys.exit(1)
