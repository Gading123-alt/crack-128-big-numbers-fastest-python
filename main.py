import os
import sys
from math import gcd, isqrt, prod
from operator import sub


def _primes_below(limit):
    sieve = bytearray(b"\x01") * limit
    sieve[0:2] = b"\x00\x00"
    for i in range(2, isqrt(limit) + 1):
        if sieve[i]:
            step = i
            start = i * i
            sieve[start:limit:step] = b"\x00" * ((limit - 1 - start) // step + 1)
    return [i for i in range(limit) if sieve[i]]


_SMALL = _primes_below(2000)
_SMALL_SET = frozenset(_SMALL)
_BASES = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)


def _trial_chunks():
    chunks = []
    primes = []
    product = 1
    for p in _SMALL[1:]:
        if p >= 1000:
            break
        if product.bit_length() > 240:
            chunks.append((product, tuple(primes)))
            primes = []
            product = 1
        primes.append(p)
        product *= p
    if primes:
        chunks.append((product, tuple(primes)))
    return chunks


_CHUNKS = _trial_chunks()


def _stage1_exponent(bound=2000):
    parts = []
    for p in _SMALL:
        if p > bound:
            break
        power = p
        while power * p <= bound:
            power *= p
        parts.append(power)
    return prod(parts)


_B1 = 2000
_B2 = 80000
_BUDGET = 128
_E1 = _stage1_exponent(_B1)
_GAPS = None


def _stage2_gaps():
    global _GAPS
    if _GAPS is None:
        limit = _B2
        sieve = bytearray(b"\x01") * limit
        sieve[0:2] = b"\x00\x00"
        i = 2
        while i * i < limit:
            if sieve[i]:
                sieve[i * i:limit:i] = b"\x00" * ((limit - 1 - i * i) // i + 1)
            i += 1
        primes = []
        start = _B1 + 1
        while True:
            j = sieve.find(1, start)
            if j < 0:
                break
            primes.append(j)
            start = j + 1
        _GAPS = (primes[0], bytes(map(sub, primes[1:], primes)))
    return _GAPS


def _is_prime(n):
    if n < 2000:
        return n in _SMALL_SET
    if n < 25326001:
        bases = (2, 3, 5)
    elif n < 3215031751:
        bases = (2, 3, 5, 7)
    elif n < 4759123141:
        bases = (2, 7, 61)
    else:
        bases = _BASES
    d = n - 1
    s = (d & -d).bit_length() - 1
    d >>= s
    for a in bases:
        a %= n
        if a == 0:
            continue
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = (x * x) % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _rho(n, r_limit=1 << 22, c_start=1):
    if n % 2 == 0:
        return 2
    c = c_start
    while True:
        y = 2
        r = 1
        q = 1
        g = 1
        x = ys = 0
        while g == 1 and r <= r_limit:
            x = y
            for _ in range(r):
                y = (y * y + c) % n
            k = 0
            while k < r and g == 1:
                ys = y
                block = r - k
                if block > 128:
                    block = 128
                for _ in range(block):
                    y = (y * y + c) % n
                    q = q * (x - y) % n
                g = gcd(q, n)
                k += block
            r <<= 1
        if g == n:
            g = 1
            while g == 1:
                ys = (ys * ys + c) % n
                g = gcd(x - ys, n)
        if 1 < g < n:
            return g
        if r > r_limit:
            return None
        c += 1


def _pminus1(n, base=2):
    a = pow(base, _E1, n)
    g = gcd(a - 1, n)
    if g > 1:
        if g < n:
            return g
        return _pminus1(n, 3) if base == 2 else None
    first, gaps = _stage2_gaps()
    a2 = a * a % n
    apow = [1, a2]
    for _ in range(126):
        apow.append(apow[-1] * a2 % n)
    cur = pow(a, first, n)
    q = cur - 1
    for start in range(0, len(gaps), 256):
        block = gaps[start:start + 256]
        block_cur = cur
        for gap in block:
            cur = cur * apow[gap >> 1] % n
            q = q * (cur - 1) % n
        g = gcd(q, n)
        if g > 1:
            if g < n:
                return g
            cur = block_cur
            for gap in block:
                cur = cur * apow[gap >> 1] % n
                g = gcd(cur - 1, n)
                if 1 < g < n:
                    return g
            return _pminus1(n, 3) if base == 2 else None
        q = 1
    return None


def _split(n, out):
    if n == 1:
        return
    root = isqrt(n)
    if root * root == n:
        _split(root, out)
        _split(root, out)
        return
    if _is_prime(n):
        out.append(n)
        return
    if n >= 1 << 44:
        d = _rho(n, _BUDGET) or _pminus1(n) or _rho(n, c_start=2)
    else:
        d = _rho(n)
    _split(d, out)
    _split(n // d, out)


def _factor(x):
    out = []
    n = x
    if n % 2 == 0:
        tz = (n & -n).bit_length() - 1
        out.extend([2] * tz)
        n >>= tz
    for product, primes in _CHUNKS:
        if n == 1:
            break
        g = gcd(n, product)
        if g > 1:
            for p in primes:
                if g % p == 0:
                    while n % p == 0:
                        out.append(p)
                        n //= p
                    if n == 1:
                        break
        if n > 1 and primes[-1] * primes[-1] > n:
            out.append(n)
            n = 1
            break
    if n > 1:
        _split(n, out)
    out.sort()
    return out


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    name = None
    try:
        for entry in os.listdir(in_dir):
            if entry.endswith(".in"):
                name = entry
                break
    except OSError:
        name = None
    if name is not None:
        with open(os.path.join(in_dir, name), "rb") as fh:
            data = fh.read()
    else:
        data = sys.stdin.buffer.read()
    nums = list(map(int, data.split()))
    count = nums[0]
    cache = {}
    lines = []
    for x in nums[1:1 + count]:
        factors = cache.get(x)
        if factors is None:
            factors = " ".join(map(str, _factor(x)))
            cache[x] = factors
        lines.append(factors)
    text = "\n".join(lines) + "\n"
    if name is not None:
        out_name = name[:-3] + ".out"
        with open(os.path.join(out_dir, out_name), "w") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
