"""Sign-in for the dashboard. Passwords are stored only as salted scrypt hashes, beside the data.
Usage (your own terminal): ./run.sh user NAME officer|supervisor"""
import datetime as dt, getpass, hashlib, hmac, os, secrets, sqlite3, sys, time
from common.safe import Refused, data_dir, safe_main

ROLES = ("officer", "supervisor"); MIN_LENGTH = 10; TRIES, LOCK_SECONDS, IDLE_SECONDS = 5, 900, 1800


def db():
    p = data_dir() / "users.sqlite"; c = sqlite3.connect(p, timeout=10); os.chmod(p, 0o600)
    c.execute("create table if not exists users (name text primary key, role text not null, salt blob not null, hash blob not null)")
    c.execute("create table if not exists signin (id integer primary key, at real not null, name text not null, ok int not null)")
    for op in ("update", "delete"): c.execute(f"create trigger if not exists no_{op}_signin before {op} on signin begin select raise(abort,'append only'); end")
    return c


def _hash(pw, salt): return hashlib.scrypt(pw.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=2**26)


def add(name, role, pw):
    if role not in ROLES: raise Refused("Role must be officer or supervisor.")
    if not name.strip(): raise Refused("Give a name.")
    if len(pw) < MIN_LENGTH: raise Refused(f"Password needs at least {MIN_LENGTH} characters.")
    salt = secrets.token_bytes(16); c = db()
    with c: c.execute("insert or replace into users values (?,?,?,?)", [name, role, salt, _hash(pw, salt)])
    c.close()


def any_users():
    c = db(); n = c.execute("select count(*) from users").fetchone()[0]; c.close(); return n > 0


def check(name, pw, now=None):
    """(role or None, message). Five wrong tries lock that name for 15 minutes; the message never says whether the name exists."""
    now = now or time.time(); c = db()
    try:
        r = c.execute("select role, salt, hash from users where name=?", [name]).fetchone()
        key = name if r else "unknown:" + hashlib.sha256(name.encode()).hexdigest()[:8]   # unknown names lock the same way, so a lock reveals nothing
        last_ok = c.execute("select coalesce(max(at),0) from signin where name=? and ok=1", [key]).fetchone()[0]
        bad = c.execute("select count(*) from signin where name=? and ok=0 and at>?", [key, max(last_ok, now - LOCK_SECONDS)]).fetchone()[0]
        if bad >= TRIES: return None, "Too many wrong tries. Wait 15 minutes."
        good = hmac.compare_digest(_hash(pw, r[1] if r else b"0" * 16), r[2] if r else b"0" * 64) and r is not None
        with c: c.execute("insert into signin (at,name,ok) values (?,?,?)", [now, key, int(good)])
        return (r[0], "") if good else (None, "Name or password is wrong.")
    finally: c.close()


def service_key():
    """Key that other software must send. Made once, readable only by you."""
    p = data_dir() / "service.key"
    if not p.exists():
        fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w") as f: f.write(secrets.token_urlsafe(32))
    return p.read_text().strip()


@safe_main
def main():
    if len(sys.argv) != 3: raise Refused("Usage: ./run.sh user NAME officer|supervisor")
    a, b = getpass.getpass("Password: "), getpass.getpass("Again: ")
    if a != b: raise Refused("Passwords differ.")
    add(sys.argv[1], sys.argv[2], a); print("Saved.")
if __name__ == "__main__": main()
