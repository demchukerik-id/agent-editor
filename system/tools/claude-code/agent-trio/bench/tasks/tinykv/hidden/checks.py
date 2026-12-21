"""Hidden checks for the tinykv task. Usage: checks.py <work folder>. Prints SCORE <passed>/<total> last."""
import json, os, subprocess, sys, tempfile

W = os.path.abspath(sys.argv[1])
P = T = 0
TMP = tempfile.mkdtemp()
ENV = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": W}


def check(name, got, want):
    global P, T
    T += 1
    if got == want:
        P += 1
    else:
        print("FAIL %s: got %r want %r" % (name, got, want), file=sys.stderr)


HEAD = "import json, os\nfrom tinykv import Store, StoreError, DB, LogError\nnow = [1000.0]\nclock = lambda: now[0]\ns = Store(clock)\n"


def py(code):
    try:
        r = subprocess.run([sys.executable, "-c", HEAD + code], cwd=W, capture_output=True, text=True, timeout=15, env=ENV)
        return r.stdout.strip()
    except subprocess.TimeoutExpired:
        return "TIMEOUT"


def session(lines, now="1000", log=None):
    """Run the command line with the given input lines. Returns (rc, output lines, stderr)."""
    log = log or os.path.join(TMP, "s%d.log" % T)
    env = dict(ENV, TINYKV_NOW=now) if now else dict(ENV)
    try:
        r = subprocess.run([sys.executable, "-m", "tinykv", log], cwd=W, input="\n".join(lines) + "\n", capture_output=True,
                           text=True, timeout=15, env=env)
        return r.returncode, r.stdout.split("\n")[:-1] if r.stdout else [], r.stderr
    except subprocess.TimeoutExpired:
        return -9, [], "TIMEOUT"


def out(lines, **kw):
    return session(lines, **kw)[1]


def lines_of(path):
    try:
        return [json.loads(l) for l in open(path).read().split("\n") if l]
    except OSError:
        return []


LOG = lambda name: os.path.join(TMP, name)

# ---- Store
check("set/get/exists", py("s.set('a', '1'); print(s.get('a'), s.get('b'), s.exists('a'), s.exists('b'))"), "1 None True False")
check("overwrite", py("s.set('a', '1'); s.set('a', '2'); print(s.get('a'))"), "2")
check("delete", py("s.set('a', '1'); print(s.delete('a'), s.delete('a'), s.get('a'))"), "True False None")
check("ttl expiry boundary", py("s.set('a', '1', ttl=10); now[0] = 1009.9; x = s.get('a'); now[0] = 1010; print(x, s.get('a'), s.exists('a'))"), "1 None False")
check("expired delete is False", py("s.set('a', '1', ttl=1); now[0] = 1002; print(s.delete('a'))"), "False")
check("set clears ttl", py("s.set('a', '1', ttl=5); s.set('a', '2'); now[0] = 1100; print(s.get('a'), s.ttl('a'))"), "2 -1")
check("ttl values", py("s.set('a', '1', ttl=10); t0 = s.ttl('a'); now[0] = 1000.5; t1 = s.ttl('a'); now[0] = 1009.5; "
      "print(t0, t1, s.ttl('a'), s.ttl('zz'))"), "10 10 1 None")
check("ttl without expiry", py("s.set('a', '1'); print(s.ttl('a'))"), "-1")
check("incr", py("print(s.incr('n'), s.incr('n', 5), s.incr('n', -10), repr(s.get('n')))"), "1 6 -4 '-4'")
check("incr non-integer", py("s.set('a', 'x')\ntry: s.incr('a')\nexcept StoreError: print('err', s.get('a'))"), "err x")
check("incr keeps ttl", py("s.set('n', '5', ttl=10); print(s.incr('n'), s.ttl('n'))"), "6 10")
check("incr on expired key", py("s.set('n', '5', ttl=1); now[0] = 1002; print(s.incr('n'))"), "1")
check("expire", py("s.set('a', '1'); print(s.expire('a', 5), s.ttl('a'), s.expire('zz', 5))"), "True 5 False")
check("expire zero deletes", py("s.set('a', '1'); print(s.expire('a', 0), s.get('a'), s.expire('a', 0))"), "True None False")
check("keys sorted", py("[s.set(k, '1') for k in ('b1', 'a2', 'a1', 'ab', 'a[1]')]; print(s.keys())"), "['a1', 'a2', 'a[1]', 'ab', 'b1']")
check("keys star and question", py("[s.set(k, '1') for k in ('b1', 'a2', 'a1', 'ab', 'a[1]')]; print(s.keys('a*'), s.keys('a?'), s.keys('*1'))"),
      "['a1', 'a2', 'a[1]', 'ab'] ['a1', 'a2', 'ab'] ['a1', 'b1']")
check("keys literal bracket", py("[s.set(k, '1') for k in ('a1', 'a[1]')]; print(s.keys('a[1]'), s.keys('zz*'))"), "['a[1]'] []")
check("keys skip expired", py("s.set('a', '1', ttl=5); s.set('b', '1'); now[0] = 1005; print(s.keys())"), "['b']")
check("transaction commit", py("s.begin(); s.set('a', '1'); print(s.get('a'), s.depth()); s.commit(); print(s.get('a'), s.depth())"), "1 1\n1 0")
check("transaction rollback", py("s.set('a', '1'); s.begin(); s.set('a', '2'); s.set('b', '3'); s.delete('a'); s.rollback(); print(s.get('a'), s.get('b'))"), "1 None")
check("nested inner rollback", py("s.begin(); s.set('a', '1'); s.begin(); s.set('a', '2'); s.rollback(); print(s.get('a')); s.commit(); print(s.get('a'), s.depth())"), "1\n1 0")
check("inner commit undone by outer rollback", py("s.begin(); s.begin(); s.set('a', '1'); s.commit(); print(s.depth(), s.get('a')); s.rollback(); print(s.get('a'))"), "1 1\nNone")
check("commit/rollback without begin", py("n = 0\nfor f in (s.commit, s.rollback):\n    try: f()\n    except StoreError: n += 1\nprint(n)"), "2")
check("rollback restores ttl", py("s.set('a', '1', ttl=100); s.begin(); s.expire('a', 5); s.set('b', '1'); s.rollback(); print(s.ttl('a'), s.get('b'))"), "100 None")
check("rollback restores deleted key", py("s.set('a', '1'); s.begin(); s.delete('a'); print(s.get('a')); s.rollback(); print(s.get('a'))"), "None\n1")
check("errors are ValueError", py("print(issubclass(StoreError, ValueError), issubclass(LogError, ValueError))"), "True True")

# ---- DB and log
DB_HEAD = "p = %r\nd = DB(p, clock)\n"
p = LOG("a.log")
check("log set", py(DB_HEAD % p + "d.set('a', '1')") + str(lines_of(p)), "[['set', 'a', '1', None]]")
p = LOG("b.log")
py(DB_HEAD % p + "d.set('a', '1', ttl=10)")
check("log ttl is absolute", lines_of(p), [["set", "a", "1", 1010.0]])
p = LOG("c.log")
py(DB_HEAD % p + "d.set('a', '1'); d.delete('a'); d.delete('a'); d.expire('a', 5)")
check("only changes are logged", lines_of(p), [["set", "a", "1", None], ["del", "a"]])
p = LOG("d.log")
py(DB_HEAD % p + "d.incr('n'); d.incr('n'); d.set('m', '5', ttl=10); d.incr('m')")
check("incr logged as set", lines_of(p), [["set", "n", "1", None], ["set", "n", "2", None], ["set", "m", "5", 1010.0], ["set", "m", "6", 1010.0]])
p = LOG("e.log")
py(DB_HEAD % p + "d.set('a', '1'); d.expire('a', 20); d.expire('a', 0)")
check("expire logged as expireat and del", lines_of(p), [["set", "a", "1", None], ["expireat", "a", 1020.0], ["del", "a"]])
p = LOG("f.log")
check("transaction written only at commit", py(DB_HEAD % p + "d.begin(); d.set('a', '1'); d.set('b', '2'); print(os.path.exists(p) and os.path.getsize(p))") in ("0", "False"), True)
py(DB_HEAD % p + "d.begin(); d.set('a', '1'); d.set('b', '2'); d.commit()")
check("transaction block", lines_of(p), [["begin"], ["set", "a", "1", None], ["set", "b", "2", None], ["commit"]])
p = LOG("g.log")
py(DB_HEAD % p + "d.begin(); d.set('a', '1'); d.rollback(); d.begin(); d.set('x', '1'); d.begin(); d.set('y', '2'); d.rollback(); d.commit()")
check("rolled back changes not logged", lines_of(p), [["begin"], ["set", "x", "1", None], ["commit"]])
p = LOG("h.log")
py(DB_HEAD % p + "d.begin(); d.set('a', '1'); d.begin(); d.set('b', '2'); d.commit(); d.commit()")
check("nested commit is one block", lines_of(p), [["begin"], ["set", "a", "1", None], ["set", "b", "2", None], ["commit"]])
p = LOG("i.log")
py(DB_HEAD % p + "d.begin(); d.commit(); d.begin(); d.begin(); d.rollback(); d.commit()")
check("empty transaction writes nothing", lines_of(p), [])
p = LOG("j.log")
py(DB_HEAD % p + "d.set('a', '1'); d.set('b', '2'); d.incr('n'); d.delete('a'); d.set('t', 'v', ttl=100); d.expire('b', 50)\n"
   "d.begin(); d.set('c', '3'); d.commit(); d.close()")
check("replay restores state", py(DB_HEAD % p + "print(d.get('a'), d.get('b'), d.get('n'), d.get('c'), d.get('t'), d.store.ttl('b'))"), "None 2 1 3 v 50")
check("replay keeps ttl absolute", py(DB_HEAD % p + "now[0] = 1004\nd = DB(p, clock); print(d.store.ttl('t'), d.store.ttl('b'))"), "96 46")
p = LOG("k.log")
open(p, "w").write('["set","a","1",null]\n["begin"]\n["set","b","2",null]\n')
check("incomplete block ignored", py(DB_HEAD % p + "print(d.get('a'), d.get('b'))"), "1 None")
p = LOG("l.log")
open(p, "w").write('["set","a","1",null]\n["set","b"')
check("half-written last line ignored", py(DB_HEAD % p + "print(d.get('a'), d.get('b'))"), "1 None")
p = LOG("m.log")
open(p, "w").write('["set","a","1",null]\ngarbage\n["set","b","2",null]\n')
check("corrupt middle line raises LogError", py("p = %r\ntry: DB(p, clock)\nexcept LogError: print('err')" % p), "err")
p = LOG("n.log")
open(p, "w").write('["set","a","1",1010.0]\n["set","b","2",null]\n')
check("expired keys dropped at replay", py("p = %r\nnow[0] = 1020\nd = DB(p, clock); print(d.get('a'), d.store.keys())" % p), "None ['b']")
check("unexpired kept at replay", py("p = %r\nnow[0] = 1005\nd = DB(p, clock); print(d.get('a'), d.store.ttl('a'))" % p), "1 5")
before = open(p, "rb").read()
py("p = %r\nnow[0] = 1020\nd = DB(p, clock)" % p)
check("replay does not rewrite the log", open(p, "rb").read(), before)
p = LOG("o.log")
check("missing log file starts empty", py(DB_HEAD % p + "print(d.store.keys(), os.path.exists(p))"), "[] False")
py(DB_HEAD % p + "d.set('a', '1'); d.close()")
py(DB_HEAD % p + "d.set('b', '2'); d.close()")
check("reopen appends", (lines_of(p), py(DB_HEAD % p + "print(d.store.keys())")), ([["set", "a", "1", None], ["set", "b", "2", None]], "['a', 'b']"))
p = LOG("q.log")
open(p, "w").write('["set","a","1",null]\n["begin"]\n["set","a","2",null]\n["del","a"]\n["commit"]\n["set","z","9",null]\n')
check("replay applies blocks in order", py(DB_HEAD % p + "print(d.get('a'), d.get('z'))"), "None 9")

# ---- commands (through the command line, clock fixed)
check("SET GET EXISTS", out(["SET a 1", "GET a", "GET b", "EXISTS a", "EXISTS b"]), ["OK", "1", "(nil)", "(integer) 1", "(integer) 0"])
check("DEL many", out(["SET a 1", "SET b 2", "DEL a b c", "GET a"]), ["OK", "OK", "(integer) 2", "(nil)"])
check("INCR", out(["INCR n", "INCR n 5", "INCR n -10", "GET n"]), ["(integer) 1", "(integer) 6", "(integer) -4", "-4"])
check("INCR errors", out(["SET s x", "INCR s", "INCR n abc", "GET s"]), ["OK", "ERR value is not an integer", "ERR value is not an integer", "x"])
check("KEYS", out(["SET a1 1", "SET b2 2", "SET a3 3", "KEYS", "KEYS a*", "KEYS zz"]), ["OK", "OK", "OK", "a1", "a3", "b2", "a1", "a3", "(empty)"])
check("TTL and EXPIRE", out(["SET a 1 EX 10", "TTL a", "SET b 1", "TTL b", "TTL c", "EXPIRE b 5", "TTL b", "EXPIRE zz 5"]),
      ["OK", "(integer) 10", "OK", "(integer) -1", "(integer) -2", "(integer) 1", "(integer) 5", "(integer) 0"])
check("SET EX invalid", out(["SET a 1 EX 0", "SET a 1 EX -3", "SET a 1 EX x", "GET a"]), ["ERR invalid expire time"] * 3 + ["(nil)"])
check("commands are case-insensitive", out(["set a 1", "GeT a"]), ["OK", "1"])
check("quotes keep spaces", out(['SET k "a b  c"', "GET k"]), ["OK", "a b  c"])
check("quote escapes", out(['SET k "x\\ty\\\\z\\"w"', "GET k"]), ["OK", 'x\ty\\z"w'])
check("unbalanced quote", out(['SET k "abc']), ["ERR unbalanced quotes"])
check("unknown command keeps typed case", out(["fooBar x"]), ["ERR unknown command 'fooBar'"])
check("wrong argument counts", out(["GET", "get a b", "SET a", "DEL", "BEGIN x"]),
      ["ERR wrong number of arguments for '%s'" % n for n in ("GET", "GET", "SET", "DEL", "BEGIN")])
check("blank lines print nothing", out(["", "   ", "SET a 1"]), ["OK"])
check("transaction via commands", out(["BEGIN", "SET a 1", "GET a", "ROLLBACK", "GET a", "COMMIT", "ROLLBACK"]),
      ["OK", "OK", "1", "OK", "(nil)", "ERR no transaction", "ERR no transaction"])
check("nested transaction via commands", out(["BEGIN", "SET a 1", "BEGIN", "SET a 2", "ROLLBACK", "GET a", "COMMIT", "GET a"]),
      ["OK", "OK", "OK", "OK", "OK", "1", "OK", "1"])

# ---- command line
lg = LOG("cli.log")
check("session one", out(["SET a 1", "SET b 2 EX 100", "BEGIN", "INCR a", "COMMIT"], now="1000", log=lg), ["OK", "OK", "OK", "(integer) 2", "OK"])
check("state survives a restart with a later clock", out(["GET a", "TTL b"], now="1050", log=lg), ["2", "(integer) 50"])
check("expiry applies after the restart", out(["GET a", "GET b", "KEYS"], now="1101", log=lg), ["2", "(nil)", "a"])
lg2 = LOG("crash.log")
open(lg2, "w").write('["set","a","1",null]\n["begin"]\n["set","a","9",null]\n')
check("crash recovery through the command line", out(["GET a"], log=lg2), ["1"])
rc, o, e = session([], now="1000", log=lg)
check("exit status 0", rc, 0)
try:
    r = subprocess.run([sys.executable, "-m", "tinykv"], cwd=W, input="", capture_output=True, text=True, timeout=15, env=ENV)
    check("no argument is a usage error", (r.returncode, r.stdout, r.stderr.startswith("tinykv:")), (2, "", True))
except subprocess.TimeoutExpired:
    check("no argument is a usage error", "TIMEOUT", None)

print("SCORE %d/%d" % (P, T))
