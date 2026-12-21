import time
from .store import Store
from . import wal

class DB:
    def __init__(self, path=None, clock=time.time):
        self.path = path
        self.clock = clock
        self.store = Store(clock)
        self.pending = []   # change records of the open outermost transaction
        self.marks = []     # len(pending) at each begin, for rollback
        if path:
            for r in wal.read_records(path):
                if r[0] == "set":
                    self.store.put(r[1], r[2], r[3])
                elif r[0] == "del":
                    self.store.data.pop(r[1], None)
                elif r[0] == "expireat" and r[1] in self.store.data:
                    self.store.data[r[1]][1] = r[2]
            for k in list(self.store.data):
                self.store.exists(k)

    def _log(self, rec):
        if self.store.depth():
            self.pending.append(rec)
        elif self.path:
            wal.append(self.path, [rec])

    def set(self, key, value, ttl=None):
        self.store.set(key, value, ttl)
        self._log(["set", key, value, self.store.expires_at(key)])

    def get(self, key):
        return self.store.get(key)

    def delete(self, key):
        if self.store.delete(key):
            self._log(["del", key])
            return True
        return False

    def incr(self, key, by=1):
        n = self.store.incr(key, by)
        self._log(["set", key, str(n), self.store.expires_at(key)])
        return n

    def expire(self, key, ttl):
        ok = self.store.expire(key, ttl)
        if ok:
            self._log(["del", key] if ttl <= 0 else ["expireat", key, self.store.expires_at(key)])
        return ok

    def begin(self):
        self.store.begin()
        self.marks.append(len(self.pending))

    def commit(self):
        self.store.commit()
        self.marks.pop()
        if not self.store.depth():
            if self.pending and self.path:
                wal.append(self.path, [["begin"]] + self.pending + [["commit"]])
            self.pending = []

    def rollback(self):
        self.store.rollback()
        del self.pending[self.marks.pop():]

    def execute(self, line):
        from .commands import execute
        return execute(self, line)

    def close(self):
        pass
