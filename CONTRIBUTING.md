# Współpraca

Pull requesty są mile widziane, po polsku albo po angielsku.

## Zanim wyślesz zmianę

1. Zmieniaj kod w `Gra/src`, a nie w zbudowanych plikach `.html`.
2. Zbuduj grę i sprawdź ją w przeglądarce (patrz „Budowanie” w README).
3. Uruchom testy:
   ```
   python Serwer/test_rekordy.py
   node Gra/narzedzia/test_fizyki.mjs
   ```
4. Nie dodawaj kluczy API, haseł ani adresów prywatnych serwerów.
5. Zbudowane pliki (`na_sanki.html`, `na_sanki2.html`) mają po kilkadziesiąt MB. Nie dołączaj ich do pull requesta, przebuduje je opiekun projektu.

Wysyłając zmianę, zgadzasz się na licencje projektu: MIT dla kodu i CC BY 4.0 dla assetów. Dodawaj tylko to, do czego masz prawa.
