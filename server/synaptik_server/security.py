"""Passwords, tokens, one-time codes and sealed secrets."""
import base64, hashlib, hmac, secrets, struct, time
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

# scrypt with parameters from the OWASP password storage guidance (N=2^17, r=8, p=1)
N, R, P = 2 ** 17, 8, 1


def _derive(pw: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(pw.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=32, maxmem=256 * 1024 * 1024)


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    return "$".join(["scrypt", str(N), str(R), str(P), base64.b64encode(salt).decode(), base64.b64encode(_derive(pw, salt, N, R, P)).decode()])


def check_password(pw: str, stored: str) -> bool:
    _, n, r, p, salt, h = stored.split("$")
    return hmac.compare_digest(_derive(pw, base64.b64decode(salt), int(n), int(r), int(p)), base64.b64decode(h))


DUMMY = hash_password("not a real password")  # keeps the answer time equal for unknown addresses
COMMON = {"password", "password1", "password12", "password123", "1234567890", "qwertyuiop", "qwerty12345", "iloveyou12", "synaptik123", "neuroscience", "administrator", "letmein1234", "welcome1234"}


def weak_password(pw: str, *about: str) -> bool:
    low = pw.lower()
    return low in COMMON or len(set(pw)) < 5 or any(a and len(a) > 3 and (low == a.lower() or low.startswith(a.lower())) for a in about)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(t: str) -> bytes:
    """Only this hash is stored, so a copy of the database cannot be used to sign in."""
    return hashlib.sha256(t.encode()).digest()


# ---------- sealed secrets ----------
class Sealer:
    def __init__(self, key: str):
        self._key = hashlib.scrypt(key.encode(), salt=b"synaptik-secrets-v1", n=2 ** 14, r=8, p=1, dklen=32) if key else None

    @property
    def ready(self) -> bool:
        return self._key is not None

    def seal(self, text: str, name: str) -> bytes:
        if not self._key:
            raise RuntimeError("Set SECRET_KEY first.")
        nonce = secrets.token_bytes(12)
        return nonce + AESGCM(self._key).encrypt(nonce, text.encode(), name.encode())

    def open(self, sealed: bytes, name: str) -> str | None:
        if not self._key:
            return None
        try:
            return AESGCM(self._key).decrypt(sealed[:12], bytes(sealed[12:]), name.encode()).decode()
        except InvalidTag:
            return None  # SECRET_KEY was changed after this was saved


# ---------- one-time codes (RFC 6238, SHA-1, 6 digits, 30 seconds) ----------
def totp_code(secret: bytes, step: int) -> str:
    h = hmac.new(secret, struct.pack(">Q", step), hashlib.sha1).digest()
    o = h[-1] & 15
    return f"{(struct.unpack('>I', h[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def check_totp(secret: bytes, code: str, last_step: int = 0) -> int | None:
    """Gives the time step the code belongs to. A step that was used before is refused, so a code works once."""
    now = int(time.time()) // 30
    for step in (now, now - 1, now + 1):
        if step > last_step and hmac.compare_digest(totp_code(secret, step), code):
            return step
    return None
