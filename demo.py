"""Run an isolated, small Qwen3 cache intervention. No training or network I/O."""
from time import perf_counter

START = perf_counter()
import argparse
import datetime as dt
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sys

from story import (CAP, CHECKS, COLORS, PEOPLE, ROOT, SITES, SNAPSHOT, STOP, chat,
                   digest, prepare, require, score, verify_snapshot)

os.environ["HF_HUB_OFFLINE"] = "1"


def elapsed(t):
    return round(1000 * (perf_counter() - t), 4)


def fork_cache(clean, donor, span):
    """Create private storage at the same positions. Never re-rotate a key."""
    result, checks = [], []
    for target, source in zip(clean, donor, strict=True):
        require(type(target) is KVCache and type(source) is KVCache,
                "Only standard, non-rotating KV caches are supported")
        n = target.offset
        require(n == source.offset and (span is None or 0 <= span[0] < span[1] <= n),
                "Misaligned caches or invalid span")
        pair = []
        for fresh, old in zip(target.keys_and_values(), source.keys_and_values(), strict=True):
            require(fresh.shape == old.shape == (1, 8, n, 128), "Unexpected Qwen KV layout")
            if span is None:
                pair.append(fresh)
            else:
                a, b = span
                pair.append(mx.concatenate([fresh[:, :, :a], old[:, :, a:b], fresh[:, :, b:]], axis=2))
        layer = KVCache()
        layer.update_and_fetch(*pair)
        result.append(layer)
        for actual, fresh, old in zip(layer.keys_and_values(), target.keys_and_values(),
                                      source.keys_and_values(), strict=True):
            if span is None:
                checks.append(mx.array_equal(actual, fresh))
            else:
                a, b = span
                for lo, hi, ref in ((0, a, fresh), (a, b, old), (b, n, fresh)):
                    if lo < hi:
                        checks.append(mx.array_equal(actual[:, :, lo:hi], ref[:, :, lo:hi]))
    require(len(result) == 36 and mx.all(mx.stack(checks)).item(), "Incorrect K/V copy")
    mx.synchronize()
    return result


def generate(model, tok, ids, cache, zero_penalty=False):
    """One question prefill, then one forward pass per additional greedy token."""
    start = perf_counter()
    generated, steps = [], []
    current = ids
    for step in range(CAP):
        logits = model(mx.array([current]), cache=cache)[0, -1].astype(mx.float32)
        if zero_penalty:
            # Explicit additive presence penalty with coefficient zero.
            logits = logits - 0.0 * mx.zeros_like(logits).at[mx.array(ids + generated)].add(1)
        token = mx.argmax(logits).item()
        mx.synchronize()
        steps.append(elapsed(start))
        if step == 0:
            first = logits
        generated.append(token)
        if token == STOP:
            break
        current = [token]
    t = perf_counter()
    stopped = generated[-1] == STOP
    response = tok.decode(generated[:-1] if stopped else generated, skip_special_tokens=False)
    require(mx.all(mx.isfinite(first)).item(), "Nonfinite first-token logits")
    return dict(output=generated, text=response, stopped=stopped, input_count=len(ids),
                calls=len(steps), first_ms=steps[0], completion_ms=steps[-1],
                token_ms=steps, decode_check_ms=elapsed(t)), first


def same(reference, row, logits):
    original, scores = reference
    delta = mx.max(mx.abs(scores - logits)).item()
    row.update(ids_identical=row["output"] == original["output"], max_logit_error=delta)
    return row["ids_identical"] and delta == 0


def run(directory, log):
    global mx, KVCache
    started = perf_counter()
    import mlx.core as mx
    from mlx_lm.models.cache import KVCache, make_prompt_cache
    from mlx_lm.utils import load_model
    from transformers import AutoTokenizer

    require(mx.metal.is_available() and mx.default_device() == mx.gpu, "Metal required")
    mx.random.seed(251226)
    log("runtime", imports_ms=elapsed(started), device=str(mx.default_device()))
    t = perf_counter()
    verify_snapshot(directory)
    log("verified", verify_ms=elapsed(t))
    t = perf_counter()
    tok = AutoTokenizer.from_pretrained(directory, local_files_only=True, trust_remote_code=False)
    docs = prepare(tok)
    require(docs == json.loads((ROOT / "inputs.json").read_text()), "Frozen inputs changed")
    log("templates", prepare_ms=elapsed(t))
    t = perf_counter()
    model, config = load_model(directory)
    model.eval()
    mx.synchronize()
    require(config["eos_token_id"] == STOP and config["model_type"] == "qwen3", "Wrong reader")
    log("loaded", load_ms=elapsed(t))

    for i, text in enumerate(CHECKS):
        prompt, ids = chat(tok, text)
        for mode in ("normal", "zero", "repeat"):
            log("attempt", check=i, mode=mode)
            row, logits = generate(model, tok, ids, make_prompt_cache(model), mode == "zero")
            if mode == "normal":
                reference = row, logits
            ok = same(reference, row, logits)
            log("check", check=i, mode=mode, prompt=prompt, ids=ids, warmup=i == 0 and mode == "normal", **row)
            require(ok, "Reproducibility check failed")
    caches = {}
    for form, pair in docs.items():
        for color, doc in pair.items():
            log("attempt", prefill=form, color=color)
            t = perf_counter()
            cache = make_prompt_cache(model)
            logits = model(mx.array([doc["prefix"]]), cache=cache)
            mx.eval(logits, *[v for layer in cache for v in layer.keys_and_values()])
            mx.synchronize()
            require(all(layer.offset == len(doc["prefix"]) for layer in cache), "Prefill offset")
            caches[form, color] = cache
            log("prefill", form=form, color=color, calls=1, input_count=len(doc["prefix"]),
                prefill_ms=elapsed(t), layers=len(cache), dtype=str(cache[0].keys.dtype))

    references = {}
    # All identity comparisons must pass before the first donor intervention.
    for site in SITES:
        for form, pair in docs.items():
            for new, doc in pair.items():
                old = next(c for c in COLORS if c != new)
                clean = caches[form, new]
                donor = clean if site in ("clean", "identity") else caches[form, old]
                for person in PEOPLE:
                    meta = dict(site=site, form=form, old=old, new=new, person=person)
                    log("attempt", **meta)
                    t = perf_counter()
                    cache = fork_cache(clean, donor, doc["spans"][site])
                    copy_ms = elapsed(t)
                    row, logits = generate(model, tok, doc["queries"][person]["ids"], cache)
                    t = perf_counter()
                    values = {c: logits[doc["answers"][c][c][0]].item() for c in COLORS}
                    row.update(score(row["text"], row["stopped"], new))
                    row.update(logits=values, margin=values[new] - values[old])
                    key = form, new, person
                    if site == "clean":
                        references[key] = row, logits
                    ok = site != "identity" or same(references[key], row, logits)
                    row["pull"] = references[key][0]["margin"] - row["margin"]
                    log("readout", **meta, copy_check_ms=copy_ms, score_ms=elapsed(t), **row)
                    require(ok, "Self-transplant changed the answer or logits")
                    require(all(layer.offset == len(doc["prefix"]) for layer in clean), "Mutated prefix")
    log("complete", peak_bytes=mx.get_peak_memory())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=Path(".model"))
    parser.add_argument("--out", type=Path, required=True, help="New JSONL file, never overwritten")
    args = parser.parse_args()
    io_ms = 0
    with args.out.open("x", encoding="utf-8") as fp:
        def log(event, **data):
            nonlocal io_ms
            t = perf_counter()
            fp.write(json.dumps(dict(event=event, wall_ms=elapsed(START), io_ms=io_ms, **data),
                                ensure_ascii=False, allow_nan=False) + "\n")
            fp.flush()
            io_ms += elapsed(t)

        try:
            versions = {p: importlib.metadata.version(p) for p in
                        ("mlx", "mlx-metal", "mlx-lm", "transformers", "tokenizers")}
            log("start", utc=dt.datetime.now(dt.UTC).isoformat(), python=platform.python_version(),
                os=platform.platform(), versions=versions, revision=SNAPSHOT["revision"],
                hashes={p: digest(ROOT / p) for p in ("inputs.json", "demo.py", "story.py",
                                                      "snapshot.json", "requirements.txt")},
                cap=CAP, stop=STOP, seed=251226, decoding="greedy")
            for line in (ROOT / "requirements.txt").read_text().splitlines():
                name, version = line.split("==")
                require(importlib.metadata.version(name) == version, f"Install {line}")
            require(sys.version_info[:3] == (3, 14, 8), "Use Python 3.14.8 for this replay")
            run(args.model, log)
        except Exception as exc:
            log("error", error=type(exc).__name__, message=str(exc))
            raise
    print(f"Completed {args.out} in {elapsed(START)/1000:.2f}s")


if __name__ == "__main__":
    main()
