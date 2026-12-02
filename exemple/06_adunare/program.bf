Adunarea a doua cifre
=====================

Citeste o expresie de forma a plus b (de ex 8 plus 9 scris fara spatii)
unde a si b sunt cifre si afiseaza suma in zecimal (de la 0 la 18)
Suma este afisata cu rutina generala de tiparire a unui numar intre 0 si 255
Notatie: Pk inseamna celula aflata la k pozitii la dreapta de P

,                                             c0 = caracterul primei cifre
>,                                            c1 = semnul operatiei (ignorat)
,                                             c1 = caracterul celei de a doua cifre (suprascrie semnul)
>++++++[<--------<-------->>-]                scade 48 din c1 si din c0: caracter devine cifra
<[-<+>]                                       aduna c1 la c0
<                                             pointerul pe c0 = suma (aici P = c0)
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
