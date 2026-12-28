"""After sealing only. Bound the domain of the observed 8B half-rounding offset."""
from fractions import Fraction
from pathlib import Path
import sys

from cpe.plant import decode, digest, encode, read, require


def check():
    trial = decode(read(Path("records/e177/diagnosis/midunit.json")))
    source = trial["stages"]["0"]["77"]["session"]["product"]
    sha = digest(source.encode())
    require(sha=="1657b15f7dd9b25a9fb3b7e01997683042a4693519d0673402bf8a0403cbbd7f",
            "applies only to the reviewed implementation")
    # One pane receives a product of up to 20 factors k/20. A zero kills
    # the whole product. Ones leave it unchanged. The minimum below
    # a rounding boundary can ignore values strictly below 100/201 percent.
    products = {1}
    closest = Fraction(1, 2)
    rows = []
    for n in range(1, 21):
        q = 20**n
        products = {x*k for x in products
                    for k in range((q-1)//(201*x)+1,20)}
        # 100*x/q below the next half by (q - 2*(100*x mod q))/(2*q)
        # whenever the fractional part is strictly less than a half.
        gap = min(d for x in products if (d:=q-2*(100*x % q))>0)
        distance = Fraction(gap,2*q)
        closest = min(closest,distance)
        rows.append(dict(factors=n,distinct=len(products),below=str(distance)))
    # Positive binary64 operations, no underflow on nonzero products.
    # 20 divisions, 20 products, scaling, conversion of 1e-8 and addition.
    error = 101*((1+Fraction(1,2**53))**43-1)
    require(error < Fraction(1,10**11) < Fraction(1,10**8)-error and
            Fraction(1,10**8)+error < closest < Fraction(1,2)-Fraction(100,201),
            "offset margin does not hold")
    return dict(product=sha, min_gap=str(closest), by_length=rows)


if __name__=="__main__":
    sys.stdout.buffer.write(encode(check()))
