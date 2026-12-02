Sirul lui Fibonacci
===================

Afiseaza primii 13 termeni ai sirului lui Fibonacci (1 1 2 3 5 pana la 233)
cate unul pe linie; 233 este cel mai mare termen care incape intr un octet
Memorie: c0 = contor si c1 = a si c2 = b si c3 = temporar si P = c4 (zona de tiparire)
Notatie: Pk inseamna celula aflata la k pozitii la dreapta de P

+++++++++++++                              c0 = 13 (cati termeni afisam)
>+>+<<                                     a = 1 si b = 1
[                                          de 13 ori:
  >[->>+>+<<<]                               copiaza a in c3 si in P
  >>[-<<+>>]                                 reface a din c3
  >                                          pointerul pe P
  >++++++++++<                               tipareste: celula P1 primeste 10 (impartitorul)
  [->-[>+>>]>[+[-<+>]>+>>]<<<<<]             imparte n la 10 (algoritm divmod): P2 = unitati si P3 = n div 10
  >[-]                                       sterge P1
  >>[->>+<<]                                 muta n div 10 din P3 in P5
  >>>++++++++++<                             celula P6 primeste 10
  [->-[>+>>]>[+[-<+>]>+>>]<<<<<]             imparte din nou la 10: P7 = zeci si P8 = sute
  >[-]                                       sterge P6
  >>[>++++++[<++++++++>-]<.[-]<<<<+>>>>]     daca sutele nu sunt 0: le afiseaza (cifra plus 48) si pune 1 in P4
  <[-<<<+>>>>>+<<]                           aduna zecile la steagul din P4 si le copiaza in P9
  >>[-<<+>>]<<                               muta zecile inapoi din P9 in P7
  <<<[>>>>>++++++[<<++++++++>>-]<<.[-]<<<[-]]     daca steagul P4 nu e 0 (exista sute sau zeci): afiseaza zecile
  <++++++[<++++++++>-]<.[-]                  afiseaza mereu cifra unitatilor din P2
  <<                                         pointerul revine pe P
  ++++++++++.[-]                             afiseaza o linie noua (codul 10) si sterge celula
  <<<                                        pointerul pe c1 (a)
  [->>+<<]                                   muta a in c3
  >[-<+>>+<]                                 muta b in c1 (noul a) si il aduna la c3
  >[-<+>]                                    muta c3 = a plus b in c2 (noul b)
  <<<-                                       scade contorul
]
