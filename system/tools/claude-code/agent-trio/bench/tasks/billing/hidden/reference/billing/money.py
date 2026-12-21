def fmt(cents):
    sign = "-" if cents < 0 else ""
    c = abs(cents)
    return "%s$%s.%02d" % (sign, format(c // 100, ","), c % 100)

def pct(cents, bp):
    sign = -1 if cents < 0 else 1
    q, r = divmod(abs(cents) * bp, 10000)
    if r * 2 > 10000 or (r * 2 == 10000 and q % 2):
        q += 1
    return sign * q

def allocate(total, weights):
    weights = list(weights)
    if total == 0:
        return [0] * len(weights)
    s = sum(weights)
    if not weights or s <= 0 or any(w < 0 for w in weights):
        raise ValueError("bad weights")
    parts = [total * w // s for w in weights]
    rem = [(total * w) % s for w in weights]
    for i in sorted(range(len(weights)), key=lambda i: (-rem[i], i))[: total - sum(parts)]:
        parts[i] += 1
    return parts
