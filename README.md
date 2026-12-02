# Interpretor Brainfuck

Temă la **Calculabilitate și complexitate**: un interpretor complet pentru limbajul Brainfuck, scris în Python, cu optimizări, trei moduri de execuție, programe de exemplu și o suită de teste automate.

```
$ python3 bf.py exemple/01_hello_world/program.bf
Hello, World!
```

## Cuprins

1. [Structura proiectului](#1-structura-proiectului)
2. [Limbajul Brainfuck](#2-limbajul-brainfuck)
3. [Legătura cu calculabilitatea](#3-legătura-cu-calculabilitatea)
4. [Rulare](#4-rulare)
5. [Arhitectura interpretorului](#5-arhitectura-interpretorului)
6. [Optimizări](#6-optimizări)
7. [Cele trei motoare de execuție](#7-cele-trei-motoare-de-execuție)
8. [Decizii de implementare](#8-decizii-de-implementare)
9. [Complexitate](#9-complexitate)
10. [Exemple](#10-exemple)
11. [Testare](#11-testare)
12. [Performanță](#12-performanță)
13. [Limitări și extinderi posibile](#13-limitări-și-extinderi-posibile)

---

## 1. Structura proiectului

```
tema-brainfuck/
├── bf.py            interpretorul (bibliotecă + program în linie de comandă)
├── teste.py         suita de teste automate (unittest)
├── benchmark.py     compară viteza celor trei motoare
├── README.md        acest document
└── exemple/
    ├── 01_hello_world/
    │   ├── program.bf     programul Brainfuck, comentat linie cu linie
    │   ├── input.txt      intrarea programului (poate fi goală)
    │   └── output.txt     ieșirea așteptată
    ├── 02_ecou/
    ├── ...
    └── 10_bucle_de_copiere/
```

Nu e nevoie de nicio bibliotecă externă: totul folosește doar biblioteca standard Python.

---

## 2. Limbajul Brainfuck

Brainfuck (Urban Müller, 1993) are doar **8 instrucțiuni**. Programul lucrează pe o **bandă** de celule, toate inițial 0, și are un **pointer** care indică celula curentă.

| Instrucțiune | Efect                                                              | Echivalent C        |
|:------------:|--------------------------------------------------------------------|---------------------|
| `>`          | mută pointerul o celulă la dreapta                                 | `p++;`              |
| `<`          | mută pointerul o celulă la stânga                                  | `p--;`              |
| `+`          | incrementează celula curentă                                       | `banda[p]++;`       |
| `-`          | decrementează celula curentă                                       | `banda[p]--;`       |
| `.`          | afișează celula curentă ca un caracter                             | `putchar(banda[p]);`|
| `,`          | citește un caracter în celula curentă                              | `banda[p] = getchar();` |
| `[`          | dacă celula curentă este 0, sare după `]`-ul pereche               | `while (banda[p]) {`|
| `]`          | dacă celula curentă nu este 0, sare înapoi după `[`-ul pereche     | `}`                 |

Orice alt caracter este **comentariu**. Opțional, cu `--debug`, caracterul `#` afișează starea benzii (o extensie des întâlnită).

---

## 3. Legătura cu calculabilitatea

* **Brainfuck este Turing-complet.** Banda cu celule, pointerul care se mută stânga/dreapta și buclele condiționate seamănă foarte mult cu o mașină Turing. Cu o bandă nelimitată, Brainfuck poate calcula orice funcție calculabilă. Opțiunea `--banda-dinamica` simulează exact această bandă infinită: banda crește la dreapta cât e nevoie.
* **Strămoșul lui Brainfuck este limbajul P′′** al lui Corrado Böhm (1964), primul limbaj fără `GOTO` despre care s-a demonstrat că este Turing-complet. Brainfuck este practic P′′ plus instrucțiuni de intrare/ieșire.
* **Problema opririi.** Nu putem decide în general dacă un program Brainfuck se oprește. Din acest motiv interpretorul nu încearcă să detecteze buclele infinite. În schimb oferă `--max-pasi N`, care oprește execuția după N pași: o semi-decizie practică („s-a oprit în N pași?”).
* **Optimizările sunt transformări care păstrează semantica.** Fiecare optimizare înlocuiește o bucată de program cu una echivalentă, dar mai rapidă. Corectitudinea lor este verificată experimental prin teste diferențiale (secțiunea 11).

---

## 4. Rulare

Necesită **Python 3.8** sau mai nou (testat cu Python 3.13).

```bash
# un program dintr-un fișier; intrarea vine de la tastatură
python3 bf.py exemple/01_hello_world/program.bf

# intrarea dintr-un fișier, ieșirea într-un fișier
python3 bf.py exemple/07_inmultire/program.bf -f exemple/07_inmultire/input.txt -o rezultat.txt

# intrarea dată direct
python3 bf.py exemple/03_inversare/program.bf -i "Brainfuck"

# programul dat direct în linia de comandă
python3 bf.py -e ",[.,]" -i "ecou"

# alt motor de execuție + statistici
python3 bf.py exemple/09_bucle_imbricate/program.bf --motor compilat --statistici
```

### Toate opțiunile

| Opțiune | Descriere | Implicit |
|---|---|---|
| `fisier` | fișierul cu programul | – |
| `-e COD`, `--cod COD` | programul dat direct ca text (codul care începe cu `-` se scrie `--cod="-."`) | – |
| `-i TEXT` | intrarea programului, dată ca text | – |
| `-f FISIER` | fișierul din care se citește intrarea | – |
| `-o FISIER` | fișierul în care se scrie ieșirea | ecranul |
| `--motor` | `naiv`, `optimizat` sau `compilat` (secțiunea 7) | `optimizat` |
| `--celule N` | lungimea benzii | 30000 |
| `--banda-dinamica` | banda crește automat la dreapta | dezactivat |
| `--biti` | dimensiunea unei celule: 8, 16 sau 32 | 8 |
| `--eof` | valoarea citită după sfârșitul intrării: `0`, `-1` sau `neschimbat` | `0` |
| `--max-pasi N` | oprește programul după N pași | nelimitat |
| `--debug` | activează instrucțiunea `#` | dezactivat |
| `--statistici` | afișează statistici despre optimizări și execuție | dezactivat |
| `--arata-ir` | afișează codul intermediar optimizat și iese | – |
| `--arata-python` | afișează codul Python generat de motorul compilat și iese | – |

Fără `-i` și `-f`, intrarea se citește de la tastatură (sau dintr-un pipe: `echo abc | python3 bf.py ...`). Citirea este „leneșă”: un caracter se citește abia când programul execută `,`. Așa, programele care nu citesc nimic nu așteaptă degeaba, iar cele interactive afișează mesajul înainte să ceară răspunsul.

### Coduri de ieșire

| Cod | Semnificație |
|---|---|
| 0 | programul s-a executat cu succes |
| 1 | eroare la execuție (pointerul a ieșit de pe bandă, limita de pași depășită) |
| 2 | eroare de sintaxă (paranteze nepereche) sau argumente greșite |

### Mesaje de eroare

```
$ python3 bf.py -e "++[>+<-"
Eroare de sintaxa: '[' fara ']' corespunzator (linia 1, coloana 3)

$ python3 bf.py -e "+.<+" --motor naiv
Eroare la executie: pointerul a iesit din banda la stanga (inainte de celula 0) [linia 1, coloana 3]
```

### Folosire ca bibliotecă

```python
import bf
print(bf.ruleaza("++++++++[>++++++++<-]>+."))          # A
print(bf.ruleaza(">,[>,]<[.<]", intrare="abc"))        # cba
print(bf.ruleaza("-.", biti=16, motor="compilat"))     # caracterul 65535
```

---

## 5. Arhitectura interpretorului

Programul trece prin mai multe etape, la fel ca într-un compilator adevărat:

```
 text sursă
     │  1. analiza lexicală     păstrează doar cele 8 instrucțiuni (+ poziția lor: linie, coloană)
     ▼
 șir de instrucțiuni ───────────────────────────────────────────────┐
     │  2. analiza sintactică   verifică parantezele (cu o stivă)   │
     │                          și construiește un arbore           │
     ▼                                                              │
 arbore (bucle = noduri cu copii)                                   │
     │  3. optimizări           comasare, tipare de bucle,          │
     │                          bucle moarte, peephole              │
     ▼                                                              │
 arbore optimizat                                                   │
     │  4. liniarizare          offset-uri, verificări grupate,     │
     │                          salturi precalculate                │
     ▼                                                              │
 cod intermediar (IR)                                               │
     │                                                              │
     ├──────────────► motorul „optimizat” (interpretează IR-ul)     │
     │                                                              │
     └─ 5. generare de cod ─► motorul „compilat” (cod Python)       │
                                                                    │
 motorul „naiv” execută direct șirul de instrucțiuni ◄──────────────┘
```

Codul intermediar se poate vedea cu `--arata-ir`. De exemplu, pentru `++[->+>+++<<]>>[-]++>,.[>]<<`:

```
$ python3 bf.py --arata-ir -e "++[->+>+++<<]>>[-]++>,.[>]<<"
    0  CHECK  p+0 .. p+3 trebuie sa fie pe banda
    1  ADD    [p] += 2
    2  MUL    [p+1] += [p]*1, [p+2] += [p]*3; [p] = 0
    3  SET    [p+2] = 2
    4  IN     [p+3]
    5  OUT    [p+3]
    6  MOVE   p += 3
    7  SCAN   cat timp [p] != 0: p += 1
    8  CHECK  p-2 .. p+0 trebuie sa fie pe banda
    9  MOVE   p -= 2
```

Cele 28 de instrucțiuni au devenit 10 operații, iar niciuna dintre cele trei bucle nu mai este o buclă.

---

## 6. Optimizări

| # | Optimizare | Exemplu | Devine | Câștig |
|---|---|---|---|---|
| 1 | **Comasare** (run-length) | `+++++` · `>>>` | `ADD 5` · `MOVE 3` | n instrucțiuni → 1 |
| 2 | **Anulare** | `+-` · `+++--` | nimic · `ADD 1` | |
| 3 | **Bucla de curățare** | `[-]` · `[+]` | `SET 0` | buclă de până la 255 iterații → O(1) |
| 4 | **Bucla de multiplicare / copiere** | `[->+>+++<<]` | `MUL` | buclă de v iterații → O(nr. celule atinse) |
| 5 | **Bucla de scanare** | `[>]` · `[<<]` | `SCAN` | căutarea se face în C (`list.index`) |
| 6 | **Bucle moarte** | `[...]` la început sau imediat după `]` | eliminată | |
| 7 | **Peephole** | `[-]+++` | `SET 3` | |
| 8 | **Offset-uri** | `>+>++<<-` | 3 × `ADD` cu offset, fără nicio mutare | |
| 9 | **Verificări grupate** | o secvență fără bucle | un singur `CHECK` | |
| 10 | **Tabelă de salturi** | `[` / `]` | salt direct la perechea precalculată | O(1) per salt |

Detalii pentru cele mai importante:

**Bucla de multiplicare (4).** O buclă al cărei corp conține doar `+ - < >`, care readuce pointerul la poziția de start și scade celula de start cu exact 1 se execută de *v* ori (*v* = valoarea celulei). Fiecare celulă de la offset-ul *o* primește în total *f·v*, unde *f* este cât primea la o iterație. Așadar:

```
[->+>+++<<]   ≡   banda[p+1] += banda[p]*1;  banda[p+2] += banda[p]*3;  banda[p] = 0
```

Dacă celula de start *crește* cu 1 (de ex. `[+>++<]`), bucla se execută de 256 − *v* ori, adică de −*v* ori modulo 256, deci factorii doar își schimbă semnul.

**Bucle moarte (6).** După `]` celula curentă este garantat 0, deci o buclă care urmează imediat nu se execută niciodată. La fel la începutul programului, când toate celulele sunt 0. Așa se scriu de obicei comentariile care conțin semne de punctuație: `[ comentariu cu . și , ]`.

**Offset-uri (8).** Într-o secvență fără bucle, interpretorul nu mută pointerul la fiecare `>`. Ține minte deplasarea și accesează direct `banda[p + offset]`, iar pointerul se mută o singură dată, la final.

### Optimizările nu schimbă comportamentul

Optimizările păstrează **exact** comportamentul interpretorului de referință, inclusiv în cazurile de eroare:

* mișcările care se anulează (`<>`) nu mai mută pointerul, dar zona prin care trece pointerul este reținută și verificată. Un program care ar ieși de pe bandă „pe drum” dă eroare și în varianta optimizată;
* verificarea limitelor se face pe bucăți separate de fiecare citire/afișare, așa că tot ce trebuia afișat înainte de o eroare se afișează;
* celulele atinse de o buclă `MUL` se verifică doar dacă bucla chiar se execută (celula de start ≠ 0);
* o buclă de scanare cu „ocoliș” (`[>><]`) nu este transformată în `SCAN`.

Toate acestea sunt verificate de testele diferențiale (secțiunea 11).

---

## 7. Cele trei motoare de execuție

| Motor | Cum funcționează | Rol |
|---|---|---|
| `naiv` | execută sursa caracter cu caracter, cu o buclă `while` și un lanț de `if`-uri | **implementarea de referință**: simplă, deci ușor de verificat; erorile indică linia și coloana |
| `optimizat` *(implicit)* | interpretează codul intermediar optimizat | echilibrul dintre viteză și simplitate |
| `compilat` | traduce IR-ul într-o funcție Python (buclele BF devin `while`), o compilează cu `compile()` și o execută | cel mai rapid; ideea de bază a compilării JIT |

Codul generat de motorul compilat se poate vedea cu `--arata-python`. Pentru `,[.,]` arată așa:

```python
def program_bf(banda, citeste, scrie, asigura, scaneaza, eof, debug):
    p = 0
    n = len(banda)
    c = citeste()
    banda[p] = (ord(c) & 255) if c else eof(banda[p])
    while banda[p]:
        scrie(chr(banda[p]))
        c = citeste()
        banda[p] = (ord(c) & 255) if c else eof(banda[p])
    return banda, p
```

Motorul compilat trece automat la motorul optimizat în două cazuri:
* când se folosește `--max-pasi`, pentru că codul compilat nu numără pașii;
* când buclele sunt imbricate pe mai mult de 18 niveluri, pentru că Python acceptă cel mult 20 de blocuri imbricate într-o funcție.

Rezultatul este același în ambele cazuri, doar viteza diferă. Cu `--statistici` se vede ce motor a rulat de fapt.

---

## 8. Decizii de implementare

Specificația originală lasă câteva detalii nedefinite. Iată ce am ales:

| Aspect | Alegere implicită | Configurabil |
|---|---|---|
| Lungimea benzii | 30000 de celule (valoarea clasică) | `--celule`, `--banda-dinamica` |
| Mărimea celulelor | 8 biți, valori 0–255 | `--biti 16` / `--biti 32` |
| Depășire | valorile „se dau peste cap”: 255 + 1 = 0, 0 − 1 = 255 | – |
| Marginea stângă | ieșirea înainte de celula 0 este eroare | – |
| Marginea dreaptă | eroare (sau extindere, cu `--banda-dinamica`) | da |
| EOF la `,` | celula devine 0 | `--eof -1`, `--eof neschimbat` |
| Intrare/ieșire | pe 8 biți: octeți bruți (ca un interpretor C); pe 16/32 biți: caractere Unicode | – |
| Comentarii | orice caracter în afară de cele 8 instrucțiuni | `#` devine instrucțiune cu `--debug` |

Câteva detalii tehnice:
* **Valorile se iau modulo 2^biți cu o mască** (`& 255` în loc de `% 256`). Rezultatul e același, chiar și pentru numere negative, dar operația e mai rapidă.
* **Ieșirea este scrisă printr-un tampon (buffer)**, golit la fiecare linie nouă, la fiecare 8192 de caractere și înainte de fiecare citire.
* **Erorile au propriile clase**: `EroareSintaxa`, `EroareExecutie` și `LimitaPasi`, toate derivate din `BrainfuckError`.

---

## 9. Complexitate

Notăm cu *n* lungimea programului și cu *T* numărul de instrucțiuni executate de interpretorul naiv.

| Etapă | Timp | Memorie |
|---|---|---|
| Analiza lexicală | O(n) | O(n) |
| Potrivirea parantezelor (stivă) | O(n) | O(n) |
| Construirea arborelui + optimizări + liniarizare | O(n) | O(n) |
| Execuția naivă | O(T): fiecare instrucțiune și fiecare salt costă O(1) datorită tabelei de salturi | O(dimensiunea benzii) |
| Execuția optimizată | cel mult O(T), adesea mult mai puțin | O(dimensiunea benzii) |

Câștigul cel mai mare vine de la buclele `MUL` și `SET`. O buclă care s-ar executa de *v* ori (de ex. `[->+<]` pe o celulă cu valoarea 200) costă O(1) în loc de O(*v*). Asta schimbă **ordinul de complexitate** al buclei, nu doar constanta.

---

## 10. Exemple

Fiecare exemplu are propriul director, cu `program.bf` (comentat linie cu linie), `input.txt` și `output.txt`.

| Exemplu | Ce face | Intrare | Ieșire |
|---|---|---|---|
| `01_hello_world` | afișează un mesaj; arată și „bucla-comentariu” | – | `Hello, World!` |
| `02_ecou` | copiază intrarea la ieșire (`,[.,]`) | un text pe două linii | același text |
| `03_inversare` | afișează intrarea de la coadă la cap | `Brainfuck` | `kcufniarB` |
| `04_alfabet` | literele de la A la Z | – | `ABCDEFGHIJKLMNOPQRSTUVWXYZ` |
| `05_numarare` | cifrele de la 0 la 9 | – | `0 1 2 3 4 5 6 7 8 9` |
| `06_adunare` | adună două cifre | `8+9` | `17` |
| `07_inmultire` | înmulțește două cifre prin adunări repetate | `7*8` | `56` |
| `08_fibonacci` | primii 13 termeni ai șirului lui Fibonacci | – | `1` … `233`, câte unul pe linie |
| `09_bucle_imbricate` | test de viteză: 3 bucle imbricate care **nu** pot fi transformate în `MUL` | – | `208` |
| `10_bucle_de_copiere` | test de viteză: aceeași structură, dar bucla interioară devine `MUL` | – | `160` |

Exemplele 06, 07, 08, 09 și 10 folosesc o **rutină generală de afișare a unui număr între 0 și 255 în zecimal**, fără zerouri în față. Rutina împarte numărul la 10 de două ori cu algoritmul *divmod* și folosește un „steag” care decide dacă se afișează cifra zecilor. A fost testată separat pentru toate cele 256 de valori.

Ieșirile așteptate din `output.txt` au fost calculate independent, nu copiate din ce afișează interpretorul. Așa am și găsit, în timpul dezvoltării, o greșeală în primul draft al exemplelor 09 și 10.

Pentru a rula un exemplu și a-l compara cu ieșirea așteptată:

```bash
python3 bf.py exemple/06_adunare/program.bf -f exemple/06_adunare/input.txt -o /tmp/out.txt
diff /tmp/out.txt exemple/06_adunare/output.txt && echo "corect"
```

---

## 11. Testare

```bash
python3 teste.py        # rezumat
python3 teste.py -v     # fiecare test în parte
```

Suita are **46 de teste**, împărțite în 6 grupe:

| Grupă | Ce verifică |
|---|---|
| `TestExemple` | fiecare program din `exemple/` pe fiecare motor; ieșirea trebuie să fie identică cu `output.txt` |
| `TestSintaxa` | comentarii, bucle-comentariu, paranteze nepereche (cu linia și coloana), program gol, tabela de salturi |
| `TestSemantica` | depășire pe 8 și 16 biți, cele trei moduri EOF, ieșirea de pe bandă la stânga/dreapta, banda dinamică, limita de pași, `#` |
| `TestOptimizari` | fiecare optimizare produce exact operațiile așteptate (`SET`, `MUL`, `SCAN`, offset-uri, bucle moarte etc.) |
| `TestDiferential` | programe generate aleator rulate pe toate motoarele (vezi mai jos) |
| `TestLinieComanda` | fișiere de intrare/ieșire, stdin, coduri de ieșire, `--statistici`, `--arata-ir` |

**Testarea diferențială** este cea mai puternică. Pornim de la ideea că motorul naiv este atât de simplu încât îl putem considera corect. Generăm sute de programe aleatoare, care conțin intenționat tiparele pe care le optimizăm (`[-]`, `[->+<]`, `[>]` etc.). Pentru fiecare program, motoarele `optimizat` și `compilat` trebuie să dea **exact** același rezultat ca motorul naiv:
* aceeași ieșire;
* aceeași bandă finală;
* aceeași poziție a pointerului;
* aceeași eroare, după aceeași ieșire parțială, când programul iese de pe bandă.

Verificarea se face pe 8 biți, pe 16 biți și cu bandă dinamică. În afara suitei, același test a fost rulat pe peste 12.000 de programe aleatoare, fără nicio diferență.

---

## 12. Performanță

```bash
python3 benchmark.py
```

Rezultate pe mașina de dezvoltare (Python 3.13). Cel mai bun timp din 3 rulări:

| Exemplu | Instrucțiuni | Operații IR | Naiv | Optimizat | Compilat | Accelerare (opt. / comp.) |
|---|---:|---:|---:|---:|---:|---:|
| `08_fibonacci` | 330 | 99 | 5.7 ms | 1.5 ms | 1.5 ms | ×3.8 / ×3.9 |
| `09_bucle_imbricate` | 365 | 112 | 537.6 ms | 224.2 ms | 42.6 ms | ×2.4 / ×12.6 |
| `10_bucle_de_copiere` | 364 | 105 | 959.3 ms | 4.4 ms | 2.2 ms | ×218 / ×433 |

Observații:
* **`09` vs `10`.** Cele două programe au aceeași structură. La `10`, bucla interioară devine o singură operație `MUL`, așa că accelerarea sare de la ×2.4 la ×218. Diferența vine din schimbarea complexității (O(*v*) → O(1)), nu doar din constante.
* **Motorul compilat.** Elimină costul decodării fiecărei instrucțiuni, așa că e de câteva ori mai rapid decât cel optimizat la programele care rulează mult.
* **Programele foarte scurte.** La acestea (sub 1 ms), timpul de compilare al motorului `compilat` domină, deci acolo nu are sens.

Timpii exacți diferă de la un calculator la altul, dar raporturile rămân asemănătoare.

---

## 13. Limitări și extinderi posibile

* Banda nu crește la stânga (convenția clasică: ieșirea înainte de celula 0 este eroare).
* Buclele în care celula de start se modifică cu alt pas decât ±1 (de ex. `[-->+<]`) nu sunt transformate în `MUL`. Pentru un pas impar s-ar putea folosi inversul modular, dar astfel de bucle sunt rare.
* Fiind scris în Python, interpretorul este mai lent decât unul scris în C. O extensie naturală ar fi generarea de cod C sau mașină din același IR.
* Alte optimizări posibile: bucle cu offset-uri multiple combinate, analiza valorilor cunoscute la compilare (*constant propagation*), eliminarea verificărilor de limite din buclele care nu mută pointerul.
