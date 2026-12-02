#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
bf.py - interpretor optimizat pentru limbajul Brainfuck

Brainfuck (Urban Mueller, 1993) este un limbaj minimalist cu doar 8 instructiuni.
Masina pe care ruleaza seamana foarte mult cu o masina Turing:

    * o BANDA de celule, toate initializate cu 0;
    * un POINTER de date care arata spre celula curenta;
    * un POINTER de instructiune (program counter) care parcurge programul.

Instructiunile sunt:

    >   muta pointerul de date o celula la dreapta
    <   muta pointerul de date o celula la stanga
    +   incrementeaza celula curenta
    -   decrementeaza celula curenta
    .   afiseaza celula curenta ca un caracter
    ,   citeste un caracter de la intrare in celula curenta
    [   daca celula curenta este 0, sare dupa ']' corespunzator
    ]   daca celula curenta NU este 0, sare inapoi dupa '[' corespunzator

Orice alt caracter este comentariu. Optional (cu --debug), caracterul '#'
afiseaza starea benzii -- o extensie des intalnita in interpretoarele BF.

Limbajul este Turing-complet: cu banda nelimitata poate calcula orice functie
calculabila. Este, practic, o varianta a limbajului P'' al lui Corrado Boehm
(1964), primul limbaj fara GOTO demonstrat Turing-complet.

Organizarea acestui fisier (in ordinea in care se executa etapele):

    1. Analiza lexicala      -- pastram doar instructiunile si pozitia lor in sursa
    2. Analiza sintactica    -- verificam parantezele si construim un arbore
    3. Optimizari pe arbore  -- recunoastem tipare frecvente de bucle
    4. Liniarizare           -- arborele devine o lista de instructiuni (IR)
                                cu offset-uri si salturi precalculate
    5. Executie, cu unul din cele 3 motoare:
         * "naiv"      -- executa sursa caracter cu caracter (referinta)
         * "optimizat" -- interpreteaza IR-ul optimizat (implicit)
         * "compilat"  -- traduce IR-ul in cod Python si il executa
    6. Interfata in linie de comanda (CLI)

Utilizare rapida:
    python3 bf.py program.bf                  # intrarea vine de la tastatura/stdin
    python3 bf.py program.bf -f input.txt     # intrarea vine dintr-un fisier
    python3 bf.py program.bf -i "text"        # intrarea data direct
    python3 bf.py -e "++++++[>++++++++<-]>."  # program dat direct in linia de comanda
    python3 bf.py --help                      # toate optiunile
"""

import argparse
import sys
import time
from collections import Counter, namedtuple

# pt ca am bucle adanc imbricate sa nu depaseasca limitele
sys.setrecursionlimit(20000)

# cele 8 instructiuni ale limbajului
INSTRUCTIUNI = "><+-.,[]"

# instructiunea optionala de depanare
INSTR_DEBUG = "#"

# comportamentele posibile la , cand intrarea s a terminat
# o sa l fac configurabil
# 0 inseamna ca celula devine 0, adica cea mai raspandita conventie
# -1 inseamna ca celola devine -1, adica val maxima adica 255 pe 8 biti
# neschimbat inseamna ca celola ramane cum era
MODURI_EOF = ("0", "-1", "neschimbat")

MOTOARE = ("naiv", "optimizat", "compilat")


# ERORILE!!!!!
class BrainfuckError(Exception):
    """clasa de baza pentru toate erorile interpretorului"""


class EroareSintaxa(BrainfuckError):
    """programul nu este corect sintactic - paranteze nepereche"""


class EroareExecutie(BrainfuckError):
    """eroare aparuta in timpul rularii"""


class LimitaPasi(EroareExecutie):
    """programul a depasit numarul maxim de pasi permis"""


#  CONFIGURATIA MASINII!!!!!
class Configuratie:
    """
    parametrii masinii brainfuck
    specificatia originala nu zice cat de mare e banda, cat de mari sunt celulele
    sau ce se intampla cand se termina intrarea, asa ca le fac pe toate configurabile
    """

    def __init__(self, nr_celule=30000, biti=8, eof="0",
                 banda_dinamica=False, max_pasi=None, debug=False):
        if nr_celule < 1:
            raise ValueError("banda trebuie sa aiba cel putin o celula")
        if biti not in (8, 16, 32):
            raise ValueError("celulele pot avea 8, 16 sau 32 de biti")
        if eof not in MODURI_EOF:
            raise ValueError(f"mod EOF necunoscut: {eof!r}")

        self.nr_celule = nr_celule          # lungimea initiala a benzii, clasic e 30000
        self.biti = biti                    # cati biti are o celula, clasic e 8
        self.eof = eof                      # ce se intampla la , dupa ce s a terminat intrarea
        self.banda_dinamica = banda_dinamica  # banda creste la dreapta cand e nevoie
        self.max_pasi = max_pasi            # ca sa nu ramana blocat in bucle infinite
        self.debug = debug                  # activeaza instructiunea #

        # val celulelor se iau modulo 2^biti
        # in loc de % 256 folosesc & 255, adica o masca de biti, da acelasi rezultat dar e mai rapid
        # merge si pt nr negative, de ex (-1) & 255 == 255
        self.masca = (1 << biti) - 1


def _valoare_eof(cfg, valoare_curenta):
    """val pe care o primeste celula la , cand nu mai e intrare"""
    if cfg.eof == "0":
        return 0
    if cfg.eof == "-1":
        return cfg.masca
    return valoare_curenta              # neschimbat


def _asigura_limite(banda, cfg, stanga, dreapta):
    """
    verifica daca pozitiile dintre stanga si dreapta sunt pe banda si intoarce lungimea benzii
    la stanga banda se termina mereu la celula 0
    la dreapta, daca banda e dinamica o dublez ca sa simulez banda infinita de la masina turing, altfel e eroare
    """
    if stanga < 0:
        raise EroareExecutie(
            "pointerul a iesit din banda la stanga (inainte de celula 0)")
    if dreapta >= len(banda):
        if not cfg.banda_dinamica:
            raise EroareExecutie(
                f"pointerul a iesit din banda la dreapta (dupa celula "
                f"{len(banda) - 1}); folositi --celule sau --banda-dinamica")
        lungime_noua = max(2 * len(banda), dreapta + 1)
        banda.extend([0] * (lungime_noua - len(banda)))
    return len(banda)


def _afiseaza_stare(banda, p):
    """instructiunea de debug #, afiseaza pe stderr celulele din jurul pointerului"""
    start, sfarsit = max(0, p - 8), min(len(banda), p + 9)
    celule = " ".join(f"[{banda[i]}]" if i == p else str(banda[i])
                      for i in range(start, sfarsit))
    print(f"# pointer={p} | celulele {start}..{sfarsit - 1}: {celule}",
          file=sys.stderr)


# ce intoarce o executie - banda finala, pozitia pointerului, nr de pasi
# si motorul care a rulat de fapt programul
Rezultat = namedtuple("Rezultat", "banda pointer pasi motor")


# 1. ANALIZA LEXICALA!!!!!
def tokenizeaza(cod, debug=False):
    """
    parcurge sursa si pastreaza doar instructiunile, restul sunt comentarii
    pt fiecare instructiune tin minte linia si coloana ca mesajele de eroare sa fie utile
    trece o singura data prin sursa, deci timpul e liniar
    """
    permise = INSTRUCTIUNI + (INSTR_DEBUG if debug else "")
    instructiuni, pozitii = [], []
    linie, coloana = 1, 0
    for ch in cod:
        if ch == "\n":
            linie, coloana = linie + 1, 0
            continue
        coloana += 1
        if ch in permise:
            instructiuni.append(ch)
            pozitii.append((linie, coloana))
    return "".join(instructiuni), pozitii


def _loc(pozitii, i):
    """formateaza pozitia instructiunii i pt mesajele de eroare"""
    linie, coloana = pozitii[i]
    return f"linia {linie}, coloana {coloana}"


# 2. ANALIZA SINTACTICA!!!!!
def potriveste_paranteze(instr, pozitii):
    """
    singura regula de sintaxa e ca [ si ] sa fie corect imbricate, le potrivesc cu o stiva
    si fac tabela de salturi, unde salturi[i] e pozitia parantezei pereche pt paranteza i
    asa un salt la executie e o singura operatie si nu mai caut perechea de fiecare data
    """
    stiva = []
    salturi = [0] * len(instr)
    for i, c in enumerate(instr):
        if c == "[":
            stiva.append(i)
        elif c == "]":
            if not stiva:
                raise EroareSintaxa(
                    f"']' fara '[' corespunzator ({_loc(pozitii, i)})")
            j = stiva.pop()
            salturi[i], salturi[j] = j, i
    if stiva:
        raise EroareSintaxa(
            f"'[' fara ']' corespunzator ({_loc(pozitii, stiva[-1])})")
    return salturi


def construieste_arbore(instr):
    """
    face din instructiuni un arbore, fiecare bucla devine un nod LOOP cu corpul ei, parantezele trebuie verificate inainte
    tot aici comasez instructiunile repetate, de ex +++++ devine ADD 5, >>> devine MOVE 3, iar +- dispare
    la MOVE tin minte si cat de departe a ajuns pointerul pe drum, ca sa dau eroare ca originalul daca iese din banda chiar si la <>
    """
    radacina = []
    stiva = [radacina]          # stiva cu listele in care adaug, ultima e nivelul curent de imbricare

    for c in instr:
        curent = stiva[-1]
        if c in "+-":
            delta = 1 if c == "+" else -1
            if curent and curent[-1][0] == "ADD":
                # il comasez cu ADD ul de dinainte
                curent[-1] = ("ADD", curent[-1][1] + delta)
                if curent[-1][1] == 0:      # de ex +- se anuleaza complet
                    curent.pop()
            else:
                curent.append(("ADD", delta))
        elif c in "<>":
            delta = 1 if c == ">" else -1
            if curent and curent[-1][0] == "MOVE":
                # il comasez cu MOVE ul de dinainte si actualizez min si max pe drum
                _, n, minim, maxim = curent[-1]
                n += delta
                curent[-1] = ("MOVE", n, min(minim, n), max(maxim, n))
            else:
                curent.append(("MOVE", delta, min(0, delta), max(0, delta)))
        elif c == ".":
            curent.append(("OUT",))
        elif c == ",":
            curent.append(("IN",))
        elif c == INSTR_DEBUG:
            curent.append(("DEBUG",))
        elif c == "[":
            corp = []
            curent.append(("LOOP", corp))
            stiva.append(corp)          # intru un nivel mai adanc
        elif c == "]":
            stiva.pop()                 # ies din bucla curenta

    return radacina


# 3. OPTIMIZARI PE ARBORE!!!!!
def _recunoaste_tipar(corp, statistici):
    """
    incearca sa inlocuiasca toata bucla cu o singura operatie, daca nu se potriveste niciun tipar intorc None
    [>] si [<] devin SCAN, iar [-] si [+] devin SET 0 pt ca celula ajunge mereu la 0
    [->+<] si altele de genul devin MUL, daca start ul scade cu 1 si pointerul revine bucla ruleaza de v ori si fiecare tinta primeste f * v, deci v pasi devin o singura operatie
    """
    # bucla de scanare, doar o miscare simpla fara ocolisuri ca in [>><]
    if len(corp) == 1 and corp[0][0] == "MOVE":
        _, n, minim, maxim = corp[0]
        if n != 0 and minim == min(0, n) and maxim == max(0, n):
            statistici["bucle -> SCAN"] += 1
            return ("SCAN", n)
        return None

    # buclele care au doar ADD si MOVE, din ele ies SET sau MUL
    if corp and all(nod[0] in ("ADD", "MOVE") for nod in corp):
        offset = 0
        drum_min = drum_max = 0     # cat de departe ajunge pointerul intr o iteratie
        modificari = {}             # pt fiecare offset cat se adauga la o iteratie
        for nod in corp:
            if nod[0] == "MOVE":
                drum_min = min(drum_min, offset + nod[2])
                drum_max = max(drum_max, offset + nod[3])
                offset += nod[1]
            else:
                modificari[offset] = modificari.get(offset, 0) + nod[1]

        if offset != 0:             # pointerul nu revine, deci nu e un tipar simplu
            return None

        delta_start = modificari.pop(0, 0)
        if delta_start not in (-1, 1):
            return None             # de ex [--], nu stiu cate iteratii are

        # daca start ul creste cu 1 bucla ruleaza de -v ori modulo 2^biti, deci schimb doar semnul factorilor
        termeni = [(o, f * -delta_start)
                   for o, f in sorted(modificari.items()) if f != 0]
        if not termeni:
            if drum_min < 0 or drum_max > 0:
                return None         # de ex [<>-], pastrez bucla ca sa se verifice banda
            statistici["bucle -> SET"] += 1
            return ("SET", 0)
        statistici["bucle -> MUL"] += 1
        # drum_min si drum_max sunt celulele vizitate, le verific la executie doar daca bucla ruleaza
        return ("MUL", termeni, drum_min, drum_max)

    return None


def _peephole(noduri, statistici):
    """
    optimizari locale intre doua noduri vecine pe aceeasi celula
    SET v urmat de ADD n devine SET v+n, de ex [-]+++ inseamna direct celula = 3
    ADD sau SET urmat de SET devine doar al doilea SET, ca primul oricum e suprascris
    """
    rezultat = []
    for nod in noduri:
        if rezultat:
            anterior = rezultat[-1]
            if anterior[0] == "SET" and nod[0] == "ADD":
                rezultat[-1] = ("SET", anterior[1] + nod[1])
                statistici["peephole"] += 1
                continue
            if anterior[0] in ("ADD", "SET") and nod[0] == "SET":
                rezultat[-1] = nod
                statistici["peephole"] += 1
                continue
        rezultat.append(nod)
    return rezultat


def optimizeaza(noduri, statistici, la_inceput=False):
    """
    optimizeaza recursiv arborele si sterge buclele moarte, adica cele care sigur nu ruleaza
    o bucla imediat dupa alta nu ruleaza pt ca celula e 0, la fel una de la inceputul programului, asa se scriu des comentariile in brainfuck
    la_inceput e True doar pt lista de pe nivelul cel mai de sus
    """
    rezultat = []
    # aici tin minte daca stiu sigur ca celula curenta e 0
    celula_zero = la_inceput
    # si daca stiu sigur ca toate celulele sunt 0, adica n am modificat nimic inca
    toate_zero = la_inceput

    for nod in noduri:
        tip = nod[0]
        if tip == "LOOP":
            if celula_zero:
                statistici["bucle moarte eliminate"] += 1
                continue
            corp = optimizeaza(nod[1], statistici)
            nou = _recunoaste_tipar(corp, statistici)
            if nou is None:
                nou = ("LOOP", corp)
                statistici["bucle generale"] += 1
            rezultat.append(nou)
            celula_zero = True          # dupa orice bucla celula curenta e 0
            toate_zero = False
        elif tip == "MOVE":
            if nod[1] != 0:             # noua celula e 0 doar daca toate sunt 0
                celula_zero = toate_zero
            rezultat.append(nod)
        elif tip in ("OUT", "DEBUG"):
            rezultat.append(nod)        # nu modifica nici banda, nici pointerul
        else:                           # ADD, IN
            celula_zero = toate_zero = False
            rezultat.append(nod)

    return _peephole(rezultat, statistici)


# 4. LINIARIZAREA, DIN ARBORE IN IR!!!!!
# ir ul e o lista de tupluri, primul element e codul operatiei
# codul e un int ca sa se compare repede
# off inseamna offset fata de pointer, adica celula atinsa e banda[p + off]

OP_ADD    = 0   # (OP_ADD, off, n)        banda[p+off] += n
OP_SET    = 1   # (OP_SET, off, v)        banda[p+off] = v
OP_MOVE   = 2   # (OP_MOVE, n)            p += n
OP_MUL    = 3   # (OP_MUL, off, termeni, min, max)
                #                         banda[p+o] += banda[p+off]*f, apoi banda[p+off] = 0
                #                         min..max sunt celulele vizitate intr o iteratie
OP_SCAN   = 4   # (OP_SCAN, pas)          cat timp banda[p] != 0: p += pas
OP_OUT    = 5   # (OP_OUT, off)           afiseaza banda[p+off]
OP_IN     = 6   # (OP_IN, off)            citeste in banda[p+off]
OP_JZ     = 7   # (OP_JZ, tinta)          daca banda[p] == 0: sari dupa tinta
OP_JNZ    = 8   # (OP_JNZ, tinta)         daca banda[p] != 0: sari dupa tinta
OP_CHECK  = 9   # (OP_CHECK, min, max)    verifica p+min .. p+max sa fie pe banda
OP_DEBUG  = 10  # (OP_DEBUG,)             afiseaza starea benzii

NUME_OP = ["ADD", "SET", "MOVE", "MUL", "SCAN", "OUT", "IN",
           "JZ", "JNZ", "CHECK", "DEBUG"]


def liniarizeaza(arbore):
    """
    face din arbore o lista liniara de operatii, salturile JZ si JNZ primesc direct indexul perechii
    in secventele fara bucle nu mut pointerul la fiecare > sau <, tin minte doar offset ul si il mut o data la final, de ex >+>++<<- devine 3 ADD uri fara nicio miscare
    limitele le verific cu un singur CHECK pe bucata, bucata se rupe la fiecare citire sau afisare ca sa apara tot ce trebuia afisat inainte de eroare, la fel ca la executia pas cu pas
    """
    ir = []

    def emite_lista(noduri):
        secventa = []           # operatiile secventei curente, fara bucle
        off = 0                 # cat m am deplasat, inca nu l am aplicat pointerului
        inceput_parte = 0       # unde incepe partea curenta in secventa
        minim = maxim = 0       # offset urile extreme atinse in partea curenta
        verif_min = verif_max = 0   # intervalul deja verificat in secventa
                                    # offset ul 0 e pozitia curenta, deci e valida

        def verifica_partea():
            """pune un CHECK la inceputul partii curente daca e nevoie"""
            nonlocal inceput_parte, minim, maxim, verif_min, verif_max
            if minim < verif_min or maxim > verif_max:
                secventa.insert(inceput_parte, (OP_CHECK, minim, maxim))
                verif_min, verif_max = min(verif_min, minim), max(verif_max, maxim)
            inceput_parte = len(secventa)
            minim = maxim = off

        def inchide_secventa():
            """scrie secventa curenta in ir, cu CHECK si MOVE daca e nevoie"""
            nonlocal secventa, off, inceput_parte, minim, maxim, verif_min, verif_max
            if off:
                secventa.append((OP_MOVE, off))
            verifica_partea()
            ir.extend(secventa)
            secventa, off, inceput_parte = [], 0, 0
            minim = maxim = verif_min = verif_max = 0

        for nod in noduri:
            tip = nod[0]
            if tip == "ADD":
                secventa.append((OP_ADD, off, nod[1]))
            elif tip == "SET":
                secventa.append((OP_SET, off, nod[1]))
            elif tip == "MOVE":
                minim = min(minim, off + nod[2])    # tot drumul parcurs de pointer
                maxim = max(maxim, off + nod[3])
                off += nod[1]
            elif tip in ("OUT", "IN"):
                verifica_partea()                   # verific ce e inainte de citire sau afisare
                secventa.append((OP_OUT if tip == "OUT" else OP_IN, off))
                inceput_parte = len(secventa)
            elif tip == "DEBUG":
                # la afisare pointerul trebuie sa fie la locul lui real
                inchide_secventa()
                ir.append((OP_DEBUG,))
            elif tip == "MUL":
                # celulele tinta nu intra in CHECK ul secventei
                # bucla originala le viziteaza doar daca ruleaza macar o data, adica daca start ul nu e 0
                # asa ca le verific separat, la executie, doar atunci
                termeni = [(off + o, f) for o, f in nod[1]]
                secventa.append((OP_MUL, off, termeni, off + nod[2], off + nod[3]))
            elif tip == "SCAN":
                inchide_secventa()
                ir.append((OP_SCAN, nod[1]))
            elif tip == "LOOP":
                inchide_secventa()
                start = len(ir)
                ir.append(None)                     # locul pt JZ, tinta inca nu se stie
                emite_lista(nod[1])                 # corpul buclei
                ir.append((OP_JNZ, start))          # JNZ sare inapoi la JZ
                ir[start] = (OP_JZ, len(ir) - 1)    # JZ sare la JNZ
            minim, maxim = min(minim, off), max(maxim, off)

        inchide_secventa()

    emite_lista(arbore)
    return ir


def descrie_ir(ir):
    """text lizibil pt ir, se afiseaza cu --arata-ir"""
    def c(o):
        return "[p]" if o == 0 else f"[p{o:+d}]"

    linii = []
    for i, op in enumerate(ir):
        cod = op[0]
        if cod == OP_ADD:
            text = f"{c(op[1])} += {op[2]}"
        elif cod == OP_SET:
            text = f"{c(op[1])} = {op[2]}"
        elif cod == OP_MOVE:
            text = f"p += {op[1]}" if op[1] > 0 else f"p -= {-op[1]}"
        elif cod == OP_MUL:
            text = ", ".join(f"{c(o)} += {c(op[1])}*{f}" for o, f in op[2])
            text += f"; {c(op[1])} = 0"
        elif cod == OP_SCAN:
            text = f"cat timp [p] != 0: p += {op[1]}"
        elif cod in (OP_OUT, OP_IN):
            text = c(op[1])
        elif cod == OP_JZ:
            text = f"daca [p] == 0 sari la {op[1] + 1}"
        elif cod == OP_JNZ:
            text = f"daca [p] != 0 sari la {op[1] + 1}"
        elif cod == OP_CHECK:
            text = f"p{op[1]:+d} .. p{op[2]:+d} trebuie sa fie pe banda"
        else:
            text = ""
        linii.append(f"{i:5d}  {NUME_OP[cod]:<6} {text}")
    return "\n".join(linii)


# PROGRAMUL COMPILAT!!!!!
class Program:
    """
    un program brainfuck analizat si optimizat, gata de rulat
    analiza se face o singura data, apoi il pot rula de cate ori vreau cu orice motor
    """

    def __init__(self, cod, debug=False):
        self.sursa = cod
        # etapa 1, analiza lexicala
        self.instr, self.pozitii = tokenizeaza(cod, debug)
        # etapa 2, verific parantezele si fac tabela de salturi pt motorul naiv
        self.salturi = potriveste_paranteze(self.instr, self.pozitii)
        # etapele 2 si 3, arborele si optimizarile
        self.statistici = Counter()
        arbore = construieste_arbore(self.instr)
        self.arbore = optimizeaza(arbore, self.statistici, la_inceput=True)
        # etapa 4, ir ul liniar
        self.ir = liniarizeaza(self.arbore)


# 5a. MOTORUL NAIV!!!!!
def executa_naiv(program, citeste, scrie, cfg):
    """
    implementarea de referinta, executa instructiunile din sursa una cate una fara optimizari, doar cu tabela de salturi
    e cel mai simplu de verificat ca e corect, de aia testele compara celelalte motoare cu el
    """
    instr, salturi = program.instr, program.salturi
    banda = [0] * cfg.nr_celule
    masca, max_pasi = cfg.masca, cfg.max_pasi
    p = pc = pasi = 0
    n = len(instr)

    try:
        while pc < n:
            c = instr[pc]
            # instructiunile cele mai dese le testez primele
            if c == "+":
                banda[p] = (banda[p] + 1) & masca
            elif c == "-":
                banda[p] = (banda[p] - 1) & masca
            elif c == ">":
                p += 1
                if p >= len(banda):
                    _asigura_limite(banda, cfg, p, p)
            elif c == "<":
                p -= 1
                if p < 0:
                    _asigura_limite(banda, cfg, p, p)
            elif c == "[":
                if not banda[p]:
                    pc = salturi[pc]        # sar la ] si pc += 1 ma duce dupa ea
            elif c == "]":
                if banda[p]:
                    pc = salturi[pc]        # sar la [ si pc += 1 ma duce in corp
            elif c == ".":
                scrie(chr(banda[p]))
            elif c == ",":
                ch = citeste()
                banda[p] = (ord(ch) & masca) if ch else _valoare_eof(cfg, banda[p])
            elif c == INSTR_DEBUG:
                _afiseaza_stare(banda, p)

            pc += 1
            pasi += 1
            if max_pasi is not None and pasi > max_pasi:
                raise LimitaPasi(f"limita de {max_pasi} pasi a fost depasita")
    except EroareExecutie as e:
        # adaug locul din sursa unde a aparut eroarea
        raise type(e)(f"{e} [{_loc(program.pozitii, pc)}]") from None

    return Rezultat(banda, p, pasi, "naiv")


# 5b. MOTORUL OPTIMIZAT!!!!!
def _scaneaza(banda, p, pas, cfg):
    """
    executa o bucla de scanare, cauta cu pasul dat prima celula 0
    pt pasul 1 folosesc list.index care e scris in c, mult mai rapid decat o bucla in python
    """
    if pas == 1:
        try:
            return banda.index(0, p)
        except ValueError:
            # nu e nicio celula 0 pana la capatul benzii
            n = len(banda)
            _asigura_limite(banda, cfg, p, n)   # eroare, sau extinde banda
            return n                            # prima celula noua, care e 0
    while banda[p]:
        p += pas
        if p < 0 or p >= len(banda):
            _asigura_limite(banda, cfg, p, p)
    return p


def executa_optimizat(program, citeste, scrie, cfg):
    """
    interpreteaza ir ul optimizat, o operatie poate inlocui zeci sau sute de instructiuni din sursa
    pasii numarati aici sunt operatii din ir, nu instructiuni brainfuck, deci sunt mult mai putini decat la naiv
    """
    ir = program.ir
    banda = [0] * cfg.nr_celule
    masca, max_pasi = cfg.masca, cfg.max_pasi
    p = pc = pasi = 0
    n = len(ir)

    while pc < n:
        op = ir[pc]
        cod = op[0]
        if cod == OP_ADD:
            i = p + op[1]
            banda[i] = (banda[i] + op[2]) & masca
        elif cod == OP_JNZ:
            if banda[p]:
                pc = op[1]
        elif cod == OP_MOVE:
            p += op[1]
        elif cod == OP_JZ:
            if not banda[p]:
                pc = op[1]
        elif cod == OP_CHECK:
            if p + op[1] < 0 or p + op[2] >= len(banda):
                _asigura_limite(banda, cfg, p + op[1], p + op[2])
        elif cod == OP_MUL:
            i = p + op[1]
            v = banda[i]
            if v:
                if p + op[3] < 0 or p + op[4] >= len(banda):
                    _asigura_limite(banda, cfg, p + op[3], p + op[4])
                for o, f in op[2]:
                    j = p + o
                    banda[j] = (banda[j] + v * f) & masca
                banda[i] = 0
        elif cod == OP_SET:
            banda[p + op[1]] = op[2] & masca
        elif cod == OP_SCAN:
            p = _scaneaza(banda, p, op[1], cfg)
        elif cod == OP_OUT:
            scrie(chr(banda[p + op[1]]))
        elif cod == OP_IN:
            i = p + op[1]
            ch = citeste()
            banda[i] = (ord(ch) & masca) if ch else _valoare_eof(cfg, banda[i])
        elif cod == OP_DEBUG:
            _afiseaza_stare(banda, p)

        pc += 1
        pasi += 1
        if max_pasi is not None and pasi > max_pasi:
            raise LimitaPasi(f"limita de {max_pasi} pasi a fost depasita")

    return Rezultat(banda, p, pasi, "optimizat")


# 5c. MOTORUL COMPILAT!!!!!
# in loc sa interpretez ir ul cu un lant de if si elif pt fiecare operatie
# generez o functie python echivalenta, o compilez cu compile() si o rulez
# buclele brainfuck devin bucle while in python, asa nu mai pierd timp sa decodez fiecare instructiune
# asta e ideea de baza la compilarea jit

ADANCIME_MAXIMA_PYTHON = 18   # python permite maxim 20 de blocuri imbricate


def genereaza_python(ir, cfg):
    """intoarce codul python echivalent cu ir ul dat"""
    masca = cfg.masca

    def idx(o):
        return "p" if o == 0 else f"p + {o}" if o > 0 else f"p - {-o}"

    linii = [
        "def program_bf(banda, citeste, scrie, asigura, scaneaza, eof, debug):",
        "    p = 0",
        "    n = len(banda)",
    ]
    nivel = 1
    adancime_max = 0
    inceput_bucla = []          # cate linii erau cand s a deschis fiecare bucla

    for op in ir:
        cod = op[0]
        pre = "    " * nivel
        if cod == OP_ADD:
            i = idx(op[1])
            linii.append(f"{pre}banda[{i}] = (banda[{i}] + {op[2]}) & {masca}")
        elif cod == OP_SET:
            linii.append(f"{pre}banda[{idx(op[1])}] = {op[2] & masca}")
        elif cod == OP_MOVE:
            linii.append(f"{pre}p += {op[1]}")
        elif cod == OP_MUL:
            i = idx(op[1])
            linii.append(f"{pre}v = banda[{i}]")
            linii.append(f"{pre}if v:")
            linii.append(f"{pre}    if {idx(op[3])} < 0 or {idx(op[4])} >= n: "
                         f"n = asigura(banda, {idx(op[3])}, {idx(op[4])})")
            for o, f in op[2]:
                j = idx(o)
                termen = "v" if f == 1 else f"v * {f}"
                linii.append(f"{pre}    banda[{j}] = (banda[{j}] + {termen}) & {masca}")
            linii.append(f"{pre}    banda[{i}] = 0")
        elif cod == OP_SCAN:
            linii.append(f"{pre}p = scaneaza(banda, p, {op[1]})")
        elif cod == OP_OUT:
            linii.append(f"{pre}scrie(chr(banda[{idx(op[1])}]))")
        elif cod == OP_IN:
            i = idx(op[1])
            linii.append(f"{pre}c = citeste()")
            linii.append(f"{pre}banda[{i}] = (ord(c) & {masca}) if c else eof(banda[{i}])")
        elif cod == OP_CHECK:
            linii.append(f"{pre}if {idx(op[1])} < 0 or {idx(op[2])} >= n: "
                         f"n = asigura(banda, {idx(op[1])}, {idx(op[2])})")
        elif cod == OP_DEBUG:
            linii.append(f"{pre}debug(banda, p)")
        elif cod == OP_JZ:
            linii.append(f"{pre}while banda[p]:")
            inceput_bucla.append(len(linii))
            nivel += 1
            adancime_max = max(adancime_max, nivel)
        elif cod == OP_JNZ:
            if len(linii) == inceput_bucla.pop():
                linii.append(f"{pre}pass")      # bucla cu corpul gol, adica []
            nivel -= 1

    linii.append("    return banda, p")
    return "\n".join(linii) + "\n", adancime_max


def compileaza(program, cfg):
    """
    compileaza programul intr o functie python
    daca buclele sunt imbricate prea adanc pt python intoarce None si se foloseste motorul optimizat
    """
    sursa, adancime = genereaza_python(program.ir, cfg)
    if adancime > ADANCIME_MAXIMA_PYTHON:
        return None
    spatiu = {}
    try:
        exec(compile(sursa, "<brainfuck compilat>", "exec"), spatiu)
    except (SyntaxError, RecursionError, MemoryError):
        return None
    return spatiu["program_bf"]


def executa_compilat(program, citeste, scrie, cfg):
    functie = compileaza(program, cfg)
    if functie is None:
        # ma intorc la motorul optimizat, da acelasi rezultat doar ca mai lent
        rezultat = executa_optimizat(program, citeste, scrie, cfg)
        return rezultat._replace(motor="optimizat (compilarea nu a fost posibila)")
    banda = [0] * cfg.nr_celule
    banda, p = functie(
        banda, citeste, scrie,
        lambda b, st, dr: _asigura_limite(b, cfg, st, dr),
        lambda b, poz, pas: _scaneaza(b, poz, pas, cfg),
        lambda v: _valoare_eof(cfg, v),
        _afiseaza_stare,
    )
    return Rezultat(banda, p, None, "compilat")


# FUNCTII DE NIVEL INALT!!!!!
def executa(program, citeste, scrie, cfg=None, motor="optimizat"):
    """
    ruleaza un program deja analizat
    citeste e o functie fara argumente care da urmatorul caracter, sau un sir gol cand s a terminat intrarea
    scrie e o functie care primeste caracterul de afisat
    """
    cfg = cfg or Configuratie()
    if motor == "naiv":
        return executa_naiv(program, citeste, scrie, cfg)
    if motor == "optimizat":
        return executa_optimizat(program, citeste, scrie, cfg)
    if motor == "compilat":
        if cfg.max_pasi is not None:
            # codul compilat nu numara pasii, asa ca pt limita folosesc interpretorul
            rezultat = executa_optimizat(program, citeste, scrie, cfg)
            return rezultat._replace(motor="optimizat (pentru --max-pasi)")
        return executa_compilat(program, citeste, scrie, cfg)
    raise ValueError(f"motor necunoscut: {motor!r}")


def ruleaza(cod, intrare="", motor="optimizat", **optiuni):
    """
    varianta comoda pt teste si pt folosit ca biblioteca
    intrarea e un sir si iesirea e intoarsa tot ca sir

        >>> ruleaza("++++++++[>++++++++<-]>+.")
        'A'
    """
    cfg = Configuratie(**optiuni)
    program = Program(cod, debug=cfg.debug)
    caractere = iter(intrare)
    iesire = []
    executa(program, lambda: next(caractere, ""), iesire.append, cfg, motor)
    return "".join(iesire)


# 6. INTERFATA IN LINIE DE COMANDA!!!!!
class Iesire:
    """
    iesire cu buffer, caracterele se aduna intr o lista si se scriu toate odata, mult mai rapid decat cate un apel pt fiecare
    buffer ul se goleste la linie noua, cand se umple si inainte de fiecare citire, ca utilizatorul sa vada mesajul inainte sa raspunda
    """

    def __init__(self, flux, octeti):
        self.flux = flux
        self.octeti = octeti        # daca e True scriu octeti bruti, pt celule de 8 biti
        self.tampon = []

    def scrie(self, ch):
        self.tampon.append(ch)
        if ch == "\n" or len(self.tampon) >= 8192:
            self.goleste()

    def goleste(self):
        if self.tampon:
            text = "".join(self.tampon)
            self.tampon.clear()
            # pe 8 biti fiecare celula e un octet
            # latin-1 transforma caracterele 0..255 exact in octetii 0..255
            self.flux.write(text.encode("latin-1") if self.octeti else text)
        self.flux.flush()


def _construieste_parser():
    p = argparse.ArgumentParser(
        prog="bf.py",
        description="Interpretor optimizat pentru limbajul Brainfuck.",
        epilog="Exemple:\n"
               "  python3 bf.py exemple/01_hello_world/program.bf\n"
               "  python3 bf.py program.bf -f input.txt -o output.txt\n"
               "  python3 bf.py -e \",[.,]\" -i \"ecou\"\n"
               "  python3 bf.py program.bf --motor naiv --statistici\n"
               "  python3 bf.py --cod=\"-.\"       (codul care incepe cu '-' se da cu '=')",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("fisier", nargs="?", help="fisierul cu programul Brainfuck")
    p.add_argument("-e", "--cod", help="programul dat direct ca text")

    g = p.add_argument_group("intrare / iesire")
    gi = g.add_mutually_exclusive_group()
    gi.add_argument("-i", "--intrare", help="intrarea programului, data ca text")
    gi.add_argument("-f", "--fisier-intrare", help="fisierul din care se citeste intrarea")
    g.add_argument("-o", "--fisier-iesire", help="fisierul in care se scrie iesirea")

    g = p.add_argument_group("masina")
    g.add_argument("--motor", choices=MOTOARE, default="optimizat",
                   help="modul de executie (implicit: optimizat)")
    g.add_argument("--celule", type=int, default=30000,
                   help="lungimea benzii (implicit: 30000)")
    g.add_argument("--banda-dinamica", action="store_true",
                   help="banda creste automat la dreapta, ca la o masina Turing")
    g.add_argument("--biti", type=int, choices=(8, 16, 32), default=8,
                   help="dimensiunea unei celule (implicit: 8)")
    g.add_argument("--eof", choices=MODURI_EOF, default="0",
                   help="valoarea citita dupa sfarsitul intrarii (implicit: 0)")
    g.add_argument("--max-pasi", type=int,
                   help="opreste programul dupa acest numar de pasi")

    g = p.add_argument_group("depanare / analiza")
    g.add_argument("--debug", action="store_true",
                   help="activeaza instructiunea '#' (afiseaza starea benzii)")
    g.add_argument("--statistici", action="store_true",
                   help="afiseaza statistici despre optimizari si executie")
    g.add_argument("--arata-ir", action="store_true",
                   help="afiseaza codul intermediar optimizat si iese")
    g.add_argument("--arata-python", action="store_true",
                   help="afiseaza codul Python generat de motorul compilat si iese")
    return p


def _pregateste_intrarea(a, octeti, iesire):
    """intoarce functia citeste potrivita pt sursa de intrare aleasa"""
    if a.intrare is not None or a.fisier_intrare is not None:
        if a.intrare is not None:
            date = a.intrare.encode("utf-8") if octeti else a.intrare
        else:
            mod = "rb" if octeti else "r"
            with open(a.fisier_intrare, mod, **({} if octeti else {"encoding": "utf-8"})) as f:
                date = f.read()
        # pe 8 biti lucrez cu octeti, chr(octet) ii transforma in caractere 0..255
        caractere = iter([chr(b) for b in date] if octeti else date)
        return lambda: next(caractere, "")

    # citire lenesa de la tastatura sau stdin, citesc un caracter abia cand programul ajunge la ,
    # asa programele interactive merg bine
    # iar cele care nu citesc nimic nu mai asteapta degeaba dupa intrare
    def citeste():
        iesire.goleste()
        if octeti:
            b = sys.stdin.buffer.read(1)
            return chr(b[0]) if b else ""
        return sys.stdin.read(1)
    return citeste


def _afiseaza_statistici(program, rezultat, durata):
    st = program.statistici
    nr_sursa, nr_ir = len(program.instr), len(program.ir)
    reducere = 100 * (1 - nr_ir / nr_sursa) if nr_sursa else 0
    linii = [
        "",
        "---------------- statistici ----------------",
        f"instructiuni in sursa       : {nr_sursa}",
        f"operatii dupa optimizare    : {nr_ir}  (cu {reducere:.1f}% mai putine)",
    ]
    for cheie in ("bucle -> SET", "bucle -> MUL", "bucle -> SCAN",
                  "bucle moarte eliminate", "bucle generale", "peephole"):
        linii.append(f"{cheie:<28}: {st.get(cheie, 0)}")
    linii += [
        f"motor folosit               : {rezultat.motor}",
        f"pasi executati              : "
        f"{rezultat.pasi if rezultat.pasi is not None else '- (codul compilat nu numara pasii)'}",
        f"timp de executie            : {durata:.4f} s",
        "--------------------------------------------",
    ]
    print("\n".join(linii), file=sys.stderr)


def main(argv=None):
    a = _construieste_parser().parse_args(argv)

    # citesc programul
    if a.cod is not None:
        cod = a.cod
    elif a.fisier is not None:
        try:
            with open(a.fisier, encoding="utf-8", errors="replace") as f:
                cod = f.read()
        except OSError as e:
            print(f"Eroare: nu pot citi fisierul {a.fisier!r}: {e.strerror}", file=sys.stderr)
            return 2
    else:
        _construieste_parser().print_usage(sys.stderr)
        print("Eroare: dati un fisier cu programul sau folositi -e COD", file=sys.stderr)
        return 2

    try:
        cfg = Configuratie(a.celule, a.biti, a.eof, a.banda_dinamica, a.max_pasi, a.debug)
        program = Program(cod, debug=a.debug)
    except EroareSintaxa as e:
        print(f"Eroare de sintaxa: {e}", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"Eroare: {e}", file=sys.stderr)
        return 2

    if a.arata_ir:
        print(descrie_ir(program.ir))
        return 0
    if a.arata_python:
        print(genereaza_python(program.ir, cfg)[0])
        return 0

    # pregatesc iesirea si intrarea
    octeti = cfg.biti == 8      # pe 8 biti lucrez cu octeti bruti ca un interpretor clasic
    if a.fisier_iesire:
        flux = (open(a.fisier_iesire, "wb") if octeti
                else open(a.fisier_iesire, "w", encoding="utf-8", newline=""))
    else:
        flux = sys.stdout.buffer if octeti else sys.stdout
    iesire = Iesire(flux, octeti)

    try:
        citeste = _pregateste_intrarea(a, octeti, iesire)
    except OSError as e:
        print(f"Eroare: nu pot citi intrarea: {e}", file=sys.stderr)
        return 2

    # rulez programul
    cod_iesire = 0
    start = time.perf_counter()
    rezultat = None
    try:
        rezultat = executa(program, citeste, iesire.scrie, cfg, a.motor)
    except EroareExecutie as e:
        iesire.goleste()
        print(f"\nEroare la executie: {e}", file=sys.stderr)
        cod_iesire = 1
    except KeyboardInterrupt:
        iesire.goleste()
        print("\nOprit de utilizator.", file=sys.stderr)
        cod_iesire = 130
    finally:
        iesire.goleste()
        if a.fisier_iesire:
            flux.close()
    durata = time.perf_counter() - start

    if a.statistici and rezultat is not None:
        _afiseaza_statistici(program, rezultat, durata)
    return cod_iesire


if __name__ == "__main__":
    sys.exit(main())
