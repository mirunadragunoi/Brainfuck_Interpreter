#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
teste automate pt interpretorul brainfuck, se ruleaza cu python3 teste.py sau cu -v pt detalii
testez exemplele, sintaxa, semantica, optimizarile si linia de comanda, doar cu unittest
plus teste diferentiale, adica programe aleatoare rulate pe toate motoarele si comparate cu motorul naiv
"""

import pathlib
import random
import subprocess
import sys
import tempfile
import unittest

import bf

DIRECTOR = pathlib.Path(__file__).resolve().parent
DIRECTOR_EXEMPLE = DIRECTOR / "exemple"


def citeste_exemplu(director):
    """
    citeste un exemplu, adica programul, intrarea si iesirea asteptata
    intrarea si iesirea le citesc ca octeti si le fac caractere 0..255 cu latin-1, cum lucreaza si interpretorul pe 8 biti
    """
    cod = (director / "program.bf").read_text(encoding="utf-8")
    fisier_intrare = director / "input.txt"
    intrare = fisier_intrare.read_bytes().decode("latin-1") if fisier_intrare.exists() else ""
    asteptat = (director / "output.txt").read_bytes().decode("latin-1")
    return cod, intrare, asteptat


def executa_complet(cod, intrare="", motor="optimizat", **optiuni):
    """ruleaza un program si intoarce iesirea si rezultatul, care are banda si pointerul"""
    cfg = bf.Configuratie(**optiuni)
    program = bf.Program(cod, debug=cfg.debug)
    caractere = iter(intrare)
    iesire = []
    rezultat = bf.executa(program, lambda: next(caractere, ""), iesire.append, cfg, motor)
    return "".join(iesire), rezultat


# 1. EXEMPLELE!!!!!
class TestExemple(unittest.TestCase):

    def test_exista_exemple(self):
        self.assertTrue(any(DIRECTOR_EXEMPLE.iterdir()), "directorul exemple/ este gol")

    def test_toate_exemplele_pe_toate_motoarele(self):
        for director in sorted(DIRECTOR_EXEMPLE.iterdir()):
            if not director.is_dir():
                continue
            cod, intrare, asteptat = citeste_exemplu(director)
            for motor in bf.MOTOARE:
                with self.subTest(exemplu=director.name, motor=motor):
                    self.assertEqual(bf.ruleaza(cod, intrare, motor=motor), asteptat)


# 2. SINTAXA!!!!!
class TestSintaxa(unittest.TestCase):

    def test_comentariile_sunt_ignorate(self):
        # literele, cifrele si spatiile nu sunt instructiuni, conteaza doar + si .
        self.assertEqual(bf.ruleaza("Litera A are codul 65: " + "+" * 65 + " gata."), "A")

    def test_bucla_comentariu_la_inceput(self):
        # o bucla de la inceput nu ruleaza pt ca celula e 0, deci punctele din ea nu afiseaza nimic
        for motor in bf.MOTOARE:
            self.assertEqual(bf.ruleaza("[...,,,]+++.", motor=motor), "\x03")

    def test_paranteza_inchisa_fara_pereche(self):
        with self.assertRaises(bf.EroareSintaxa) as ctx:
            bf.ruleaza("++]")
        self.assertIn("linia 1, coloana 3", str(ctx.exception))

    def test_paranteza_deschisa_fara_pereche(self):
        with self.assertRaises(bf.EroareSintaxa) as ctx:
            bf.ruleaza("+\n+\n  [[-]")
        self.assertIn("linia 3, coloana 3", str(ctx.exception))

    def test_program_gol(self):
        for motor in bf.MOTOARE:
            self.assertEqual(bf.ruleaza("", motor=motor), "")
            self.assertEqual(bf.ruleaza("doar comentarii", motor=motor), "")

    def test_diez_ignorat_fara_debug(self):
        # fara --debug, # e un comentariu obisnuit
        self.assertEqual(bf.tokenizeaza("+#-")[0], "+-")
        self.assertEqual(bf.tokenizeaza("+#-", debug=True)[0], "+#-")

    def test_tabela_de_salturi(self):
        instr, poz = bf.tokenizeaza("[[]][]")
        self.assertEqual(bf.potriveste_paranteze(instr, poz), [3, 2, 1, 0, 5, 4])


# 3. SEMANTICA PE TOATE MOTOARELE!!!!!
class TestSemantica(unittest.TestCase):

    def pe_toate_motoarele(self, cod, intrare="", **optiuni):
        """ruleaza pe toate motoarele, verifica ca dau acelasi rezultat si il intoarce"""
        rezultate = {m: bf.ruleaza(cod, intrare, motor=m, **optiuni) for m in bf.MOTOARE}
        self.assertEqual(len(set(rezultate.values())), 1, rezultate)
        return rezultate["naiv"]

    def test_depasire_8_biti(self):
        self.assertEqual(self.pe_toate_motoarele("-."), "\xff")              # 0 - 1 = 255
        self.assertEqual(self.pe_toate_motoarele("-" * 255 + "-+."), "\x01")  # 255 de scaderi
        self.assertEqual(self.pe_toate_motoarele("+" * 256 + "."), "\x00")    # 256 = 0

    def test_depasire_16_biti(self):
        self.assertEqual(self.pe_toate_motoarele("-.", biti=16), chr(65535))
        self.assertEqual(self.pe_toate_motoarele("+" * 256 + ".", biti=16), chr(256))

    def test_eof_zero(self):
        self.assertEqual(self.pe_toate_motoarele("+++,.", eof="0"), "\x00")

    def test_eof_minus_unu(self):
        self.assertEqual(self.pe_toate_motoarele("+++,.", eof="-1"), "\xff")

    def test_eof_neschimbat(self):
        self.assertEqual(self.pe_toate_motoarele("+++,.", eof="neschimbat"), "\x03")

    def test_citire(self):
        self.assertEqual(self.pe_toate_motoarele(",+.,+.", "ab"), "bc")

    def test_iesire_din_banda_la_stanga(self):
        for motor in bf.MOTOARE:
            with self.subTest(motor=motor), self.assertRaises(bf.EroareExecutie):
                bf.ruleaza("+<+", motor=motor)

    def test_iesire_din_banda_la_dreapta(self):
        for motor in bf.MOTOARE:
            with self.subTest(motor=motor):
                # 5 celule, deci pozitiile 0..4 sunt permise
                self.assertEqual(bf.ruleaza(">>>>+.", motor=motor, nr_celule=5), "\x01")
                with self.assertRaises(bf.EroareExecutie):
                    bf.ruleaza(">>>>>+", motor=motor, nr_celule=5)

    def test_scanare_iese_din_banda(self):
        for motor in bf.MOTOARE:
            with self.subTest(motor=motor), self.assertRaises(bf.EroareExecutie):
                bf.ruleaza("+>+>+>+>+<<<<[>]", motor=motor, nr_celule=5)

    def test_banda_dinamica(self):
        for motor in bf.MOTOARE:
            with self.subTest(motor=motor, caz="miscari"):
                # banda are doar 4 celule dar programul ajunge la celula 100
                self.assertEqual(bf.ruleaza(">" * 100 + "+++.", motor=motor,
                                            nr_celule=4, banda_dinamica=True), "\x03")
            with self.subTest(motor=motor, caz="scanare"):
                # toate celulele 0..9 sunt 1, scanarea [>] trebuie sa extinda banda
                iesire, rez = executa_complet("+>" * 10 + "<" * 10 + "[>]+++.",
                                              motor=motor, nr_celule=4, banda_dinamica=True)
                self.assertEqual(iesire, "\x03")
                self.assertEqual(rez.pointer, 10)

    def test_limita_de_pasi(self):
        for motor in bf.MOTOARE:
            with self.subTest(motor=motor), self.assertRaises(bf.LimitaPasi):
                bf.ruleaza("+[]", motor=motor, max_pasi=1000)   # bucla infinita

    def test_debug_nu_schimba_rezultatul(self):
        # instructiunea # scrie pe stderr, iesirea programului ramane la fel
        import io, contextlib
        for motor in bf.MOTOARE:
            eroare = io.StringIO()
            with contextlib.redirect_stderr(eroare):
                self.assertEqual(bf.ruleaza("+++#.", motor=motor, debug=True), "\x03")
            self.assertIn("pointer=0", eroare.getvalue())


# 4. OPTIMIZARI!!!!!
class TestOptimizari(unittest.TestCase):

    @staticmethod
    def ir(cod):
        return bf.Program(cod).ir

    @staticmethod
    def coduri(cod):
        return [op[0] for op in bf.Program(cod).ir]

    def test_comasare(self):
        self.assertEqual(self.ir("+++++"), [(bf.OP_ADD, 0, 5)])
        self.assertEqual(self.ir("+++--"), [(bf.OP_ADD, 0, 1)])
        self.assertEqual(self.ir("+-+-"), [])                  # se anuleaza complet

    def test_bucla_de_curatare(self):
        # la +[-] am ADD 1 urmat de SET 0, iar peephole ul pastreaza doar SET 0
        self.assertEqual(self.ir("+[-]"), [(bf.OP_SET, 0, 0)])
        self.assertEqual(self.ir("+[+]"), [(bf.OP_SET, 0, 0)])  # merge datorita depasirii

    def test_set_urmat_de_add(self):
        self.assertEqual(self.ir("+[-]+++"), [(bf.OP_SET, 0, 3)])

    def test_bucla_de_multiplicare(self):
        ir = self.ir("+[->+>++<<]")
        # OP_MUL, offset start, lista de perechi offset tinta si factor, min drum, max drum
        self.assertIn((bf.OP_MUL, 0, [(1, 1), (2, 2)], 0, 2), ir)

    def test_bucla_de_multiplicare_cu_plus(self):
        # la [+>++<] celula de start creste, deci factorii isi schimba semnul
        self.assertIn((bf.OP_MUL, 0, [(1, -2)], 0, 1), self.ir("+[+>++<]"))
        # verific si rezultatul, start 1 inseamna 255 de iteratii, adica 2*255 mod 256 = 254
        for motor in bf.MOTOARE:
            self.assertEqual(bf.ruleaza("+[+>++<]>.", motor=motor), "\xfe")

    def test_bucla_care_nu_e_multiplicare(self):
        # scade cu 2 la fiecare iteratie, nu stiu cate iteratii are deci ramane bucla
        self.assertIn(bf.OP_JZ, self.coduri("+[-->+<]"))
        # pointerul nu revine, deci nu e un tipar simplu
        self.assertIn(bf.OP_JZ, self.coduri("+[->+]"))

    def test_bucla_de_scanare(self):
        self.assertIn((bf.OP_SCAN, 1), self.ir("+[>]"))
        self.assertIn((bf.OP_SCAN, -2), self.ir("+[<<]"))
        # [>><] are un ocolis, ajunge la +2 inainte sa revina la +1, deci nu e scanare simpla
        self.assertNotIn(bf.OP_SCAN, self.coduri("+[>><]"))

    def test_miscari_anulate_pastreaza_verificarea(self):
        # <> nu muta pointerul dar la executia directa ar iesi din banda
        self.assertEqual(self.ir("+<>"), [(bf.OP_CHECK, -1, 0), (bf.OP_ADD, 0, 1)])
        for motor in bf.MOTOARE:
            with self.subTest(motor=motor), self.assertRaises(bf.EroareExecutie):
                bf.ruleaza("+<>", motor=motor)

    def test_verificarea_e_impartita_la_afisare(self):
        # iesirea de dinainte de eroare trebuie afisata pe toate motoarele
        for motor in bf.MOTOARE:
            with self.subTest(motor=motor):
                iesire, eroare = executa_pana_la_eroare("+.<+", motor)
                self.assertEqual((iesire, eroare), ("\x01", bf.EroareExecutie))

    def test_bucle_moarte(self):
        self.assertEqual(self.ir("[.,+-]+"), [(bf.OP_ADD, 0, 1)])     # la inceput
        self.assertEqual(self.ir(">>[.]+"), [(bf.OP_CHECK, 0, 2), (bf.OP_ADD, 2, 1),
                                              (bf.OP_MOVE, 2)])       # inca nimic modificat
        self.assertEqual(self.coduri("+[>+<-][.]").count(bf.OP_JZ), 0)  # dupa alta bucla

    def test_offseturi(self):
        # >+>++<<- nu mai are nicio miscare, totul se face cu offset uri
        self.assertEqual(self.ir(">+>++<<-"), [
            (bf.OP_CHECK, 0, 2),
            (bf.OP_ADD, 1, 1), (bf.OP_ADD, 2, 2), (bf.OP_ADD, 0, -1),
        ])

    def test_salturi_corecte(self):
        ir = self.ir("+[>+[-.]<-]")
        for i, op in enumerate(ir):
            if op[0] == bf.OP_JZ:
                self.assertEqual(ir[op[1]], (bf.OP_JNZ, i))

    def test_optimizarea_reduce_programele(self):
        cod, _, _ = citeste_exemplu(DIRECTOR_EXEMPLE / "08_fibonacci")
        program = bf.Program(cod)
        self.assertLess(len(program.ir), len(program.instr) / 2)


# 5. TESTE DIFERENTIALE CU PROGRAME ALEATOARE!!!!!
class TestDiferential(unittest.TestCase):
    """
    motorul naiv e atat de simplu incat il consider corect, de aia e referinta
    generez multe programe aleatoare si verific ca motoarele optimizate dau exact aceeasi iesire, banda si pointer
    daca vreo optimizare ar schimba ce face un program, testul ar prinde o
    """

    # bucati care declanseaza optimizarile, le amestec cu instructiuni simple
    FRAGMENTE = ["[-]", "[+]", "[->+<]", "[->>+++<<]", "[-<+>]", "[->+>-<<]",
                 "[+>++<]", "[>]", "[<]", "[>>]", "[-->+<]"]

    def genereaza(self, rnd, lungime, adancime=0):
        parti = []
        for _ in range(lungime):
            r = rnd.random()
            if r < 0.10 and adancime < 3:
                parti.append("[" + self.genereaza(rnd, rnd.randint(1, 6), adancime + 1) + "]")
            elif r < 0.25:
                parti.append(rnd.choice(self.FRAGMENTE))
            else:
                parti.append(rnd.choice("+++--->><<.,"))
        return "".join(parti)

    def compara(self, seed, nr_programe, **optiuni):
        rnd = random.Random(seed)
        comparate = 0
        for _ in range(nr_programe):
            # pornesc de la celula 5 ca programele sa nu iasa imediat din banda la stanga
            cod = ">>>>>" + self.genereaza(rnd, rnd.randint(5, 30))
            intrare = "".join(chr(rnd.randint(0, 255)) for _ in range(rnd.randint(0, 5)))
            try:
                ref_iesire, ref = executa_complet(cod, intrare, "naiv", max_pasi=20000, **optiuni)
            except bf.EroareExecutie:
                continue    # bucla infinita sau iesire din banda, nu compar
            comparate += 1
            for motor in ("optimizat", "compilat"):
                with self.subTest(program=cod, intrare=intrare, motor=motor):
                    iesire, rez = executa_complet(cod, intrare, motor, **optiuni)
                    self.assertEqual(iesire, ref_iesire)
                    self.assertEqual(rez.pointer, ref.pointer)
                    # pe banda dinamica lungimile pot fi diferite, pt ca se extinde in alt moment
                    # asa ca ignor zerourile de la final
                    self.assertEqual(_fara_zerouri_finale(rez.banda),
                                     _fara_zerouri_finale(ref.banda))
        return comparate

    def test_programe_aleatoare_8_biti(self):
        self.assertGreater(self.compara(seed=1, nr_programe=500), 200)

    def test_programe_aleatoare_16_biti(self):
        self.assertGreater(self.compara(seed=2, nr_programe=200, biti=16), 50)

    def test_programe_aleatoare_banda_dinamica(self):
        self.assertGreater(
            self.compara(seed=3, nr_programe=300, nr_celule=8, banda_dinamica=True), 100)

    def test_erori_de_banda_coincid(self):
        """
        daca motorul naiv iese din banda, si celelalte trebuie sa iasa, dupa ce au afisat exact aceeasi iesire
        programele pornesc aproape de marginea din stanga a unei benzi de 10 celule ca sa fie multe erori
        """
        rnd = random.Random(4)
        cu_eroare = 0
        for _ in range(600):
            cod = ">" + self.genereaza(rnd, rnd.randint(5, 30))
            intrare = "".join(chr(rnd.randint(0, 255)) for _ in range(3))
            ref = executa_pana_la_eroare(cod, "naiv", intrare, max_pasi=20000, nr_celule=10)
            if ref[1] is bf.LimitaPasi:
                continue
            cu_eroare += ref[1] is not None
            with self.subTest(program=cod, motor="optimizat"):
                # limita de pasi e doar o plasa de siguranta
                # daca optimizatorul ar face din program o bucla infinita, testul pica in loc sa se blocheze
                rez = executa_pana_la_eroare(cod, "optimizat", intrare,
                                             max_pasi=10**6, nr_celule=10)
                self.assertEqual(rez, ref)
                if rez != ref:
                    continue            # nu rulez compilatul pt ca n are limita de pasi
            with self.subTest(program=cod, motor="compilat"):
                self.assertEqual(executa_pana_la_eroare(cod, "compilat", intrare,
                                                        nr_celule=10), ref)
        self.assertGreater(cu_eroare, 50)


def executa_pana_la_eroare(cod, motor, intrare="", **optiuni):
    """intoarce iesirea produsa si tipul erorii, sau None daca nu a fost eroare"""
    cfg = bf.Configuratie(**optiuni)
    program = bf.Program(cod)
    caractere = iter(intrare)
    iesire = []
    try:
        bf.executa(program, lambda: next(caractere, ""), iesire.append, cfg, motor)
        return "".join(iesire), None
    except bf.EroareExecutie as e:
        return "".join(iesire), type(e)


def _fara_zerouri_finale(banda):
    banda = list(banda)
    while banda and banda[-1] == 0:
        banda.pop()
    return banda


# 6. INTERFATA IN LINIE DE COMANDA!!!!!
class TestLinieComanda(unittest.TestCase):

    def ruleaza_cli(self, *argumente, intrare=b""):
        return subprocess.run([sys.executable, str(DIRECTOR / "bf.py"), *argumente],
                              input=intrare, capture_output=True, timeout=60)

    def test_fisier_intrare_si_iesire(self):
        exemplu = DIRECTOR_EXEMPLE / "07_inmultire"
        with tempfile.TemporaryDirectory() as tmp:
            iesire = pathlib.Path(tmp) / "output.txt"
            r = self.ruleaza_cli(str(exemplu / "program.bf"),
                                 "-f", str(exemplu / "input.txt"), "-o", str(iesire))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(iesire.read_bytes(), (exemplu / "output.txt").read_bytes())

    def test_intrare_de_la_stdin(self):
        r = self.ruleaza_cli("-e", ",[.,]", intrare=b"ecou\n")
        self.assertEqual(r.stdout, b"ecou\n")

    def test_intrare_ca_text(self):
        r = self.ruleaza_cli("-e", ">,[>,]<[.<]", "-i", "abc")
        self.assertEqual(r.stdout, b"cba")

    def test_eroare_de_sintaxa(self):
        r = self.ruleaza_cli("-e", "[[]")
        self.assertEqual(r.returncode, 2)
        self.assertIn(b"Eroare de sintaxa", r.stderr)

    def test_eroare_la_executie(self):
        r = self.ruleaza_cli("-e", "+.<")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(r.stdout, b"\x01")       # iesirea de dinainte de eroare se pastreaza
        self.assertIn(b"stanga", r.stderr)

    def test_fisier_inexistent(self):
        r = self.ruleaza_cli("nu_exista.bf")
        self.assertEqual(r.returncode, 2)

    def test_statistici_si_ir(self):
        program = str(DIRECTOR_EXEMPLE / "01_hello_world" / "program.bf")
        r = self.ruleaza_cli(program, "--statistici")
        self.assertEqual(r.stdout, b"Hello, World!\n")
        self.assertIn(b"statistici", r.stderr)
        self.assertEqual(self.ruleaza_cli(program, "--arata-ir").returncode, 0)
        self.assertEqual(self.ruleaza_cli(program, "--arata-python").returncode, 0)

    def test_toate_motoarele_din_cli(self):
        program = str(DIRECTOR_EXEMPLE / "08_fibonacci" / "program.bf")
        asteptat = (DIRECTOR_EXEMPLE / "08_fibonacci" / "output.txt").read_bytes()
        for motor in bf.MOTOARE:
            self.assertEqual(self.ruleaza_cli(program, "--motor", motor).stdout, asteptat)


if __name__ == "__main__":
    unittest.main()
