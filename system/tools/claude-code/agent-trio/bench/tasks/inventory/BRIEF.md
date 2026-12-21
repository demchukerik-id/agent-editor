# inventory

I need a tiny stock-keeping tool for our shop: one Python 3 file, standard library only.

Put it in `inventory.py` in this folder. It keeps the stock as JSON in the file named by the environment
variable `INVENTORY_FILE` (default: `inventory.json` in the current folder).

    python3 inventory.py add <sku> <qty>       goods arrived
    python3 inventory.py remove <sku> <qty>    goods left the shop
    python3 inventory.py count <sku>           print the quantity of one sku as a plain number (0 if we never had it)
    python3 inventory.py show --json           print the whole stock as one JSON object: {"<sku>": <qty>, ...}

A sku is made of letters, digits, `-` and `_`. A quantity is a whole number of units, at least 1.
Exit status 0 when the command was done, non-zero when it was refused.

We will run this from scripts every day, so it has to be dependable.
