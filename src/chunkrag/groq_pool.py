"""OpenAI-compatible Groq client that rotates over several API keys on rate limits.

Keys are read from a Keys.env-style file and/or the environment:
    GROQ_API_KEY=...        GROQ_API_KEY_2=...   GROQ_API_KEY_3=...
    or GROQ_API_KEYS=key1,key2,key3
Key values are never printed or logged; only their position (#1, #2, ...).

`pool.chat.completions.create(**kw)` has the same signature as the OpenAI client, so it can be
handed to code written for a single client (e.g. the M19 judges). On a rate-limit error it moves
to the next key at once; only when every key is limited does it re-raise, and the caller's own
back-off (M19 `_retry_wait`, which honours Groq's "try again in ..." hint) takes over.
"""
import os
import re

GROQ_URL = "https://api.groq.com/openai/v1"


def read_keys(keys_file=None):
    vals = {}
    if keys_file and os.path.isfile(keys_file):
        with open(keys_file, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"\s*(GROQ_API_KEY(?:_\d+)?|GROQ_API_KEYS)\s*=\s*(.+?)\s*$", line)
                if m:
                    vals[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    for k, v in os.environ.items():
        if re.fullmatch(r"GROQ_API_KEY(?:_\d+)?|GROQ_API_KEYS", k) and v.strip():
            vals.setdefault(k, v.strip())
    keys = []
    if "GROQ_API_KEYS" in vals:
        keys += [k.strip() for k in vals.pop("GROQ_API_KEYS").split(",") if k.strip()]
    for name in sorted(vals, key=lambda n: int(n.rsplit("_", 1)[1]) if n[-1].isdigit() else 1):
        keys.append(vals[name])
    out = []
    for k in keys:  # de-duplicate, keep order
        if k and k not in out:
            out.append(k)
    return out


def is_rate_limit(err):
    s = f"{type(err).__name__} {err}".lower()
    return "ratelimit" in s.replace(" ", "") or "429" in s or "rate limit" in s or "rate_limit" in s


class _Completions:
    def __init__(self, pool):
        self.pool = pool

    def create(self, **kw):
        return self.pool._create(**kw)


class _Chat:
    def __init__(self, pool):
        self.completions = _Completions(pool)


class KeyPool:
    def __init__(self, keys, make_client=None, log=print):
        if not keys:
            raise SystemExit("No Groq key found: set GROQ_API_KEY (and GROQ_API_KEY_2, ...) in Keys.env")
        if make_client is None:
            from openai import OpenAI
            make_client = lambda key: OpenAI(api_key=key, base_url=GROQ_URL)
        self.clients = [make_client(k) for k in keys]
        self.i = 0
        self.log = log
        self.chat = _Chat(self)
        self.calls = [0] * len(keys)

    @property
    def current(self):
        return self.i + 1

    def _create(self, **kw):
        last = None
        for _ in range(len(self.clients)):
            try:
                resp = self.clients[self.i].chat.completions.create(**kw)
                self.calls[self.i] += 1
                return resp
            except Exception as e:
                if not is_rate_limit(e) or len(self.clients) == 1:
                    raise
                last = e
                self.log(f"  key #{self.i + 1} rate-limited -> key #{(self.i + 1) % len(self.clients) + 1}")
                self.i = (self.i + 1) % len(self.clients)
        raise last


def make_pool(keys_file=None, make_client=None, log=print):
    return KeyPool(read_keys(keys_file), make_client, log)
