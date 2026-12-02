#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
compara viteza celor 3 motoare pe programele din exemple/
fiecare program ruleaza de 3 ori, sau de cate ori zici cu -r, si se ia cel mai bun timp
afiseaza nr de instructiuni, nr de operatii dupa optimizare, timpii si de cate ori e mai rapid fata de naiv
"""

import argparse
import pathlib
import time

import bf
from teste import citeste_exemplu

DIRECTOR_EXEMPLE = pathlib.Path(__file__).resolve().parent / "exemple"


def cronometreaza(program, intrare, motor, repetari):
    """ruleaza programul de mai multe ori si intoarce cel mai bun timp in secunde"""
    cel_mai_bun = float("inf")
    for _ in range(repetari):
        caractere = iter(intrare)
        iesire = []
        start = time.perf_counter()
        bf.executa(program, lambda: next(caractere, ""), iesire.append,
                   bf.Configuratie(), motor)
        cel_mai_bun = min(cel_mai_bun, time.perf_counter() - start)
    return cel_mai_bun


def main():
    parser = argparse.ArgumentParser(description="Benchmark pentru motoarele Brainfuck")
    parser.add_argument("-r", "--repetari", type=int, default=3)
    a = parser.parse_args()

    cap = (f"{'exemplu':<22} {'instr':>6} {'IR':>5} "
           f"{'naiv':>9} {'optimizat':>11} {'compilat':>10}   {'accelerare':>16}")
    print(cap)
    print("-" * len(cap))

    for director in sorted(DIRECTOR_EXEMPLE.iterdir()):
        if not director.is_dir():
            continue
        cod, intrare, _ = citeste_exemplu(director)
        program = bf.Program(cod)
        timpi = {m: cronometreaza(program, intrare, m, a.repetari) for m in bf.MOTOARE}
        accel_opt = timpi["naiv"] / timpi["optimizat"]
        accel_comp = timpi["naiv"] / timpi["compilat"]
        print(f"{director.name:<22} {len(program.instr):>6} {len(program.ir):>5} "
              f"{timpi['naiv'] * 1000:>7.1f}ms {timpi['optimizat'] * 1000:>9.1f}ms "
              f"{timpi['compilat'] * 1000:>8.1f}ms   x{accel_opt:>6.1f} / x{accel_comp:>6.1f}")

    print("\naccelerare = timp naiv / timp optimizat  si  timp naiv / timp compilat")
    print("(la programele foarte scurte, timpul de compilare al motorului 'compilat' domina)")


if __name__ == "__main__":
    main()
