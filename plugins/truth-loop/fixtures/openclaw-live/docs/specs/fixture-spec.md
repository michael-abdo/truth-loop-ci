# Fixture shop spec

#### R-FIX-01 · Stock page
Elements: E-FIX-01
The stock page shows how many widgets are in stock.
Pass/fail: the stock page line "Widgets in stock" reads 42

#### R-FIX-02 · Order total
Elements: E-FIX-02
The order page reveals the total after the Show total button is pressed.
Pass/fail: after pressing Show total the order page total reads 120.00

#### R-FIX-03 · Echo
Elements: E-FIX-03
The echo page repeats the typed message.
Pass/fail: after typing hello-1201 and pressing Echo the echo result reads hello-1201

#### R-FIX-04 · Backorder count (planned miss)
Elements: E-FIX-04
The stock page is planned to show a backorder count that the fixture does not have.
Pass/fail: the stock page backorder count reads 7

## Non-goals

- No sign-in, no real data.

## Open questions

- None.
