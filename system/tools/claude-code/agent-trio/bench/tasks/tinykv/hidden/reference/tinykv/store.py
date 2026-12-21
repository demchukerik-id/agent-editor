import math, re, time

class StoreError(ValueError):
    pass

class Store:
    def __init__(self, clock=time.time):
        self.clock = clock
        self.data = {}   # key -> [value, expires_at or None]
        self.stack = []

    def _live(self, key):
        e = self.data.get(key)
        if e is None:
            return None
        if e[1] is not None and e[1] <= self.clock():
            del self.data[key]
            return None
        return e

    def set(self, key, value, ttl=None):
        self.data[key] = [value, None if ttl is None else self.clock() + ttl]

    def put(self, key, value, expires_at):
        self.data[key] = [value, expires_at]

    def get(self, key):
        e = self._live(key)
        return None if e is None else e[0]

    def exists(self, key):
        return self._live(key) is not None

    def delete(self, key):
        if self._live(key) is None:
            return False
        del self.data[key]
        return True

    def incr(self, key, by=1):
        e = self._live(key)
        cur = 0
        if e is not None:
            if not re.fullmatch(r"-?\d+", e[0]):
                raise StoreError("value is not an integer")
            cur = int(e[0])
        n = cur + by
        self.data[key] = [str(n), e[1] if e else None]
        return n

    def expire(self, key, ttl):
        e = self._live(key)
        if e is None:
            return False
        if ttl <= 0:
            del self.data[key]
        else:
            e[1] = self.clock() + ttl
        return True

    def expires_at(self, key):
        e = self._live(key)
        return None if e is None else e[1]

    def ttl(self, key):
        e = self._live(key)
        if e is None:
            return None
        return -1 if e[1] is None else math.ceil(e[1] - self.clock())

    def keys(self, pattern="*"):
        rx = re.compile("".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in pattern), re.S)
        return sorted(k for k in list(self.data) if self._live(k) is not None and rx.fullmatch(k))

    def begin(self):
        self.stack.append({k: list(v) for k, v in self.data.items()})

    def commit(self):
        if not self.stack:
            raise StoreError("no transaction")
        self.stack.pop()

    def rollback(self):
        if not self.stack:
            raise StoreError("no transaction")
        self.data = self.stack.pop()

    def depth(self):
        return len(self.stack)
