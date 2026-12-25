import base64, hashlib, hmac, secrets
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
new_token = lambda: secrets.token_urlsafe(32)
token_hash = lambda t: hashlib.sha256(t.encode()).digest()  # only the hash is stored
