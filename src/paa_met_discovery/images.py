"""Stage 3: image fingerprints, for the objects' pictures and the records that have one (CONTENTdm photographs,
Internet Archive image items, Perseus A&A, Brummer stock cards with crops of their photograph). Two per image: a 64-bit perceptual hash (the same photograph, resized or
recompressed) and a CLIP ViT-B/32 embedding (images that look alike). Cached by URL, so later runs fetch only new
images; a time budget keeps a run within the Action's limit."""
from __future__ import annotations

import io
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests

from .config import IMAGE_MODEL, IMGCACHE, WORK
from .identifiers import IA_MET_ID

CACHE = IMGCACHE / "fingerprints.npz"


def run(objs: list[dict], recs: list[dict], budget_h: float = 1.8) -> None:
    from PIL import Image
    import imagehash
    from sentence_transformers import SentenceTransformer

    ids = {o["id"] for o in objs}
    met = {str(o["id"]): o["picture"] for o in objs if o["picture"]}
    ext = {}
    for e in recs:
        m = IA_MET_ID.fullmatch(e["id"]) if e["source"] == "ia" else None
        if e.get("image") and not (m and int(m.group(1)) in ids):  # the IA's copies of our own images add nothing
            ext[f"{e['source']}:{e['id']}"] = e["image"]
            if e["source"] == "brummer":  # a stock card: its photograph sits at the top left, above the typed entry
                ext[f"brummer:{e['id']}#tl"] = e["image"] + "#crop=0,0,0.55,0.65"
                ext[f"brummer:{e['id']}#tl2"] = e["image"] + "#crop=0,0,0.42,0.5"
    print(f"images: {len(met)} objects, {len(ext)} records", flush=True)
    cache = {}
    if CACHE.exists():
        z = np.load(CACHE, allow_pickle=False)
        cache = {u: (int(h), v) for u, h, v in zip(z["url"], z["phash"], z["clip"])}
    todo = sorted((set(met.values()) | set(ext.values())) - set(cache))
    print(f"{len(cache)} cached, {len(todo)} to fetch", flush=True)
    sess = requests.Session()
    sess.headers["User-Agent"] = "paa_met_cross-collection_discovery"

    def fetch(u):
        base, _, crop = u.partition("#crop=")
        for k in range(3):
            try:
                r = sess.get(base, timeout=40)
                if r.status_code in (403, 404):
                    return u, None
                r.raise_for_status()
                im = Image.open(io.BytesIO(r.content)).convert("RGB")
                if crop:
                    x0, y0, x1, y1 = (float(v) for v in crop.split(","))
                    w, h = im.size
                    im = im.crop((int(x0 * w), int(y0 * h), int(x1 * w), int(y1 * h)))
                im.thumbnail((448, 448))
                return u, im
            except Exception:
                time.sleep(2 ** k)
        return u, None

    def save():
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        ks = sorted(cache)
        if ks:
            np.savez(CACHE, url=np.array(ks), phash=np.array([cache[k][0] for k in ks], dtype=np.int64), clip=np.stack([cache[k][1] for k in ks]))
    if todo:
        model = SentenceTransformer(IMAGE_MODEL)
        t0, done = time.time(), 0
        with ThreadPoolExecutor(8) as pool:
            for s in range(0, len(todo), 256):
                ok = [(u, im) for u, im in pool.map(fetch, todo[s:s + 256]) if im is not None]
                if ok:
                    vecs = model.encode([im for _, im in ok], batch_size=64, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False)
                    for (u, im), v in zip(ok, vecs):
                        h = int(str(imagehash.phash(im)), 16)
                        cache[u] = (h - (1 << 64) if h >= (1 << 63) else h, v.astype(np.float16))
                done += min(256, len(todo) - s)
                if done % 2048 < 256 or done == len(todo):
                    save()
                    print(f"  {done}/{len(todo)} images, {time.time() - t0:.0f} s", flush=True)
                if time.time() - t0 > budget_h * 3600:
                    print("  time budget reached; the rest next run", flush=True)
                    break
        save()

    def pack(d):
        keys = [k for k, u in d.items() if u in cache]
        if not keys:
            return np.array([], dtype=str), np.zeros(0, np.int64), np.zeros((0, 512), np.float16)
        return np.array(keys), np.array([cache[d[k]][0] for k in keys], np.int64), np.stack([cache[d[k]][1] for k in keys])
    mk, mh, mv = pack(met)
    ek, eh, ev = pack(ext)
    WORK.mkdir(parents=True, exist_ok=True)
    np.savez(WORK / "images.npz", met_id=mk, met_phash=mh, met_clip=mv, ext_key=ek, ext_phash=eh, ext_clip=ev)
    print(f"fingerprints: {len(mk)} object images, {len(ek)} record images", flush=True)
