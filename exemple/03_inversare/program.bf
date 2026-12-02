Inversarea intrarii
===================

Citeste toata intrarea si o afiseaza de la coada la cap urmata de o linie noua
Fiecare caracter este pus in alta celula; celula c0 ramane 0 ca santinela
Observatie: fisierul input txt nu are linie noua la final

>,            c1 = primul caracter (c0 ramane 0)
[>,]          cat timp caracterul citit nu e 0: trece la celula urmatoare si citeste
<             revine pe ultimul caracter citit
[.<]          afiseaza caracterele spre stanga pana la santinela c0
++++++++++.   afiseaza linie noua
