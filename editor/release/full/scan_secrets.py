#!/usr/bin/env python3
"""Fail when a folder that is about to be published holds a key, token or password. Prints file:line and the kind, never the value.
  scan_secrets.py <dir>     (skips .git; reads every other file, binary ones too)"""
import math, os, re, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
RULES = {k: re.compile(v.encode()) for k, v in {
    'private key': r'-----BEGIN (?:RSA |EC |OPENSSH |PGP |DSA )?PRIVATE KEY',
    'github': r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})',
    'anthropic': r'\bsk-ant-[A-Za-z0-9_-]{20,}', 'openai': r'\bsk-(?:proj-|svcacct-|or-v1-)?[A-Za-z0-9_-]{32,}',
    'google': r'\bAIza[A-Za-z0-9_-]{35}|\bya29\.[A-Za-z0-9_-]{30,}|\bGOCSPX-[A-Za-z0-9_-]{20,}|\b1//0[A-Za-z0-9_-]{40,}',
    'slack': r'\bxox[abeprs]-[A-Za-z0-9-]{20,}|hooks\.slack\.com/services/T[A-Z0-9]+/B[A-Z0-9]+/[A-Za-z0-9]{16,}',
    'aws': r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b', 'hugging face': r'\bhf_[A-Za-z0-9]{30,}', 'shopify': r'\bshp(?:at|ca|pa|ss)_[a-fA-F0-9]{32}',
    'supabase': r'\bsb(?:p|_secret)_[A-Za-z0-9_-]{20,}', 'npm': r'\bnpm_[A-Za-z0-9]{36}', '1password': r'\bops_[A-Za-z0-9_-]{60,}',
    'jwt': r'\beyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{15,}', 'elevenlabs': r'\bsk_[a-f0-9]{40,}',
    'url password': r'\b[a-z][a-z0-9+.-]*://[^\s/:@"\'<>]{2,}:[^\s/@"\'<>${}]{6,}@[A-Za-z0-9.-]+'}.items()}
ASSIGN = re.compile(rb'(?i)(?:api[_-]?key|secret|token|passw(?:or)?d|bearer|authorization)["\']?\s*[:=]\s*["\']?(?:bearer\s+)?([A-Za-z0-9_\-+/=.]{20,})')
def entropy(b): return -sum(n / len(b) * math.log2(n / len(b)) for n in Counter(b).values())
def one(p):
    b = open(p, 'rb').read(); out = []
    for kind, r in RULES.items():
        for m in r.finditer(b): out.append((p, b.count(b'\n', 0, m.start()) + 1, kind))
    if b'\0' not in b[:4096] and len(b) < 3e6:
        for m in ASSIGN.finditer(b):
            v = m.group(1)
            if entropy(v) > 4.0 and re.search(rb'\d', v) and re.search(rb'[A-Za-z]', v) and not re.search(rb'[./]\w+[./]|\(|sha\d', v):
                out.append((p, b.count(b'\n', 0, m.start()) + 1, 'assigned value'))
    return out
if __name__ == '__main__':
    files = [os.path.join(d, f) for d, ds, fs in os.walk(sys.argv[1]) if '.git' not in d.split(os.sep) for f in fs if not os.path.islink(os.path.join(d, f))]
    with ProcessPoolExecutor(4) as ex: hits = [h for r in ex.map(one, files, chunksize=50) for h in r]
    for p, n, k in hits: print(f'{os.path.relpath(p, sys.argv[1])}:{n}: {k}')
    print(f'{len(files)} files read, {len(hits)} possible secrets'); sys.exit(bool(hits))
