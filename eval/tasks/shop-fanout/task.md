Add three things to this shop:
1. `apply_discount(price, percent)` in pricing.py: the discounted price rounded to cents;
   a percent below 0 or above 100 raises ValueError.
2. `restock(stock, item, quantity)` in inventory.py: return a new dict with the quantity
   added (an unknown item starts at 0) without changing the dict passed in; a quantity
   below 1 raises ValueError.
3. Two subcommands in cli.py built on them: `discount PRICE PERCENT` prints the result with
   two decimals, and `restock ITEM QUANTITY --stock FILE` updates the JSON stock file in
   place and prints the item's new quantity. The existing `list` subcommand stays as it is.
