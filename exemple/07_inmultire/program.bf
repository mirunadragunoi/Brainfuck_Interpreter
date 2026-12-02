Inmultirea a doua cifre
=======================

Citeste o expresie de forma a ori b (de ex 7 ori 8 scris cu steluta si fara spatii)
si afiseaza produsul in zecimal (de la 0 la 81)
Inmultirea se face prin adunari repetate: de a ori se adauga b la rezultat
Notatie: Pk inseamna celula aflata la k pozitii la dreapta de P

,>,,                                          c0 = prima cifra si c1 = a doua cifra (semnul e suprascris)
>++++++[<--------<-------->>-]                scade 48 din c1 si din c0
<<                                            pointerul pe c0 = a
[                                             de a ori:
  >[->+>+<<]                                    muta b din c1 in c2 (rezultatul) si in c3 (copie)
  >>[-<<+>>]                                    reface b din copia din c3
  <<<-                                          scade a
]
>[-]                                          sterge b din c1
>[-<<+>>]<<                                   muta rezultatul din c2 in c0 (aici P = c0)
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
