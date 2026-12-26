"""Verify source-only / stale-suffix equivalence and measure per-position KV change."""
from time import perf_counter
START = perf_counter()
import argparse
import json
from pathlib import Path
import sys

import demo
from story import COLORS, PEOPLE, ROOT, digest, prepare, require, score, verify_snapshot


def difference(left, right, index):
    # Preserve position and reduce over KV heads, channels and the K/V pair.
    result = []
    for x, y in zip(left, right, strict=True):
        a, b = [mx.concatenate(c.keys_and_values(), axis=-1).astype(mx.float32)
                for c in (x, y)]
        require(mx.array_equal(a[:, :, :index], b[:, :, :index]).item(),
                "A causal prefix changed before the edit")
        def norm2(t):
            return mx.sum(t * t, axis=(0, 1, 3))
        relative = mx.sqrt(2 * norm2(a - b) / mx.maximum(norm2(a) + norm2(b), 1e-30))
        result.append(relative.tolist())
    require(all(row[index] > 0 for row in result), "Missing edit")
    require(not any(result[0][index+1:]), "Layer one K/V should be token-local")
    return result


def identical(a, b):
    checks = [mx.array_equal(x, y) for c, d in zip(a, b, strict=True)
              for x, y in zip(c.keys_and_values(), d.keys_and_values(), strict=True)]
    return mx.all(mx.stack(checks)).item()


def audit(args, log):
    global mx
    import mlx.core as mx
    from mlx_lm.models.cache import KVCache, make_prompt_cache
    from mlx_lm.utils import load_model
    from transformers import AutoTokenizer
    demo.mx, demo.KVCache = mx, KVCache
    mx.random.seed(251226)
    baseline = [json.loads(s) for s in args.run.read_text().splitlines()]
    require(baseline[-1]["event"] == "complete", "Incomplete run")
    for path, sha in baseline[0]["hashes"].items():
        require(digest(ROOT / path) == sha, f"File changed since baseline: {path}")
    require(sys.version.split()[0] == baseline[0]["python"] and str(mx.default_device()) ==
            baseline[1]["device"], "Environment changed")
    for pkg, version in baseline[0]["versions"].items():
        require(demo.importlib.metadata.version(pkg) == version, f"Different {pkg}")
    old_rows = {(r["form"], r["new"], r["person"]):r for r in baseline
                if r["event"] == "readout" and r["site"] == "suffix"}
    t = perf_counter()
    verify_snapshot(args.model)
    tok = AutoTokenizer.from_pretrained(args.model, local_files_only=True, trust_remote_code=False)
    docs = prepare(tok)
    require(docs == json.loads((ROOT / "inputs.json").read_text()), "Input changed")
    log("verified", verify_prepare_ms=demo.elapsed(t))
    t = perf_counter()
    model, _ = load_model(args.model)
    model.eval()
    mx.synchronize()
    log("loaded", load_ms=demo.elapsed(t))
    for form, pair in docs.items():
        caches = {}
        for color, doc in pair.items():
            log("attempt", form=form, prefill=color)
            t = perf_counter()
            cache = caches[color] = make_prompt_cache(model)
            logits = model(mx.array([doc["prefix"]]), cache=cache)
            mx.eval(logits, *[v for layer in cache for v in layer.keys_and_values()])
            mx.synchronize()
            log("prefill", form=form, color=color, input_count=len(doc["prefix"]),
                calls=1, prefill_ms=demo.elapsed(t))
        t = perf_counter()
        values = difference(*caches.values(), pair[COLORS[0]]["edit"])
        log("distances", form=form, values=values, compare_ms=demo.elapsed(t))
        for new, doc in pair.items():
            old = next(c for c in COLORS if c != new)
            i = doc["edit"]
            t = perf_counter()
            suffix = demo.fork_cache(caches[new], caches[old], doc["spans"]["suffix"])
            log("complement", form=form, new=new, copy_check_ms=demo.elapsed(t))
            for person in PEOPLE:
                meta = dict(form=form, new=new, old=old, person=person)
                log("attempt", **meta)
                t = perf_counter()
                one = demo.fork_cache(caches[old], caches[new], [i, i+1])
                equal = identical(one, suffix)
                cost = demo.elapsed(t)
                require(equal, "Source and suffix constructions disagree")
                row, logits = demo.generate(model, tok, doc["queries"][person]["ids"], one)
                t = perf_counter()
                row.update(score(row["text"], row["stopped"], new))
                scores = {c:logits[doc["answers"][c][c][0]].item() for c in COLORS}
                ref = old_rows[form, new, person]
                exact = scores == ref["logits"] and row["output"] == ref["output"]
                log("color_swap", **meta, **row, logits=scores, kv_equal=equal, reproduced=exact,
                    copy_check_ms=cost, score_ms=demo.elapsed(t))
                require(exact, "Source-only outputs disagree with the stale suffix run")
    log("complete", peak_bytes=mx.get_peak_memory())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path(".model"))
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    with args.out.open("x") as fp:
        def log(event, **data):
            fp.write(json.dumps(dict(event=event, wall_ms=demo.elapsed(START), **data),
                                allow_nan=False) + "\n")
            fp.flush()
        log("start", run=digest(args.run), audit=digest(ROOT / "audit.py"),
            utc=demo.dt.datetime.now(demo.dt.UTC).isoformat())
        try:
            audit(args, log)
        except Exception as exc:
            log("error", message=str(exc), error=type(exc).__name__)
            raise
    print(f"Verified {args.run} in {demo.elapsed(START)/1000:.2f}s")
