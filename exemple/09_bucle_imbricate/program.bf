Bucle imbricate (test de viteza)
================================

Test de viteza: trei bucle imbricate (60 ori 60 ori 125 iteratii)
Bucla interioara scade cu 2 deci NU poate fi transformata in inmultire:
aici castigul vine doar din comasare si offset uri
Afiseaza numarul de iteratii modulo 256
Memorie: c0 = contor exterior si c1 = contor mijlociu si c2 = contor interior
si c3 = temporar si c4 = acumulator (P = c4 pentru tiparire)
Notatie: Pk inseamna celula aflata la k pozitii la dreapta de P

>++++++[<++++++++++>-]<                       c0 = 60
[                                             de 60 de ori:
  >>++++++[<++++++++++>-]<                      c1 = 60 (folosind c2 ca temporar) si pointerul pe c1
  [                                             de 60 de ori:
    >>++++++++++[<+++++++++++++++++++++++++>-]<       c2 = 250 (folosind c3)
    [>>+<<--]                                     bucla interioara: scade c2 cu 2 si aduna 1 la c4 (125 de iteratii)
    <-                                            scade c1
  ]
  <-                                            scade c0
]
>>>>                                          pointerul pe acumulatorul c4 (aici P = c4)
>++++++++++<                                  tipareste: celula P1 primeste 10 (impartitorul)
[->-[>+>>]>[+[-<+>]>+>>]<<<<<]                imparte n la 10 (algoritm divmod): P2 = unitati si P3 = n div 10
>[-]                                          sterge P1
>>[->>+<<]                                    muta n div 10 din P3 in P5
>>>++++++++++<                                celula P6 primeste 10
[->-[>+>>]>[+[-<+>]>+>>]<<<<<]                imparte din nou la 10: P7 = zeci si P8 = sute
>[-]                                          sterge P6
>>[>++++++[<++++++++>-]<.[-]<<<<+>>>>]        daca sutele nu sunt 0: le afiseaza (cifra plus 48) si pune 1 in P4
<[-<<<+>>>>>+<<]                              aduna zecile la steagul din P4 si le copiaza in P9
>>[-<<+>>]<<                                  muta zecile inapoi din P9 in P7
<<<[>>>>>++++++[<<++++++++>>-]<<.[-]<<<[-]]   daca steagul P4 nu e 0 (exista sute sau zeci): afiseaza zecile
<++++++[<++++++++>-]<.[-]                     afiseaza mereu cifra unitatilor din P2
<<                                            pointerul revine pe P
++++++++++.[-]                                afiseaza o linie noua (codul 10) si sterge celula
