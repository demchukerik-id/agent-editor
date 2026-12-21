import datetime, glob, json, os

class StoreError(ValueError):
    pass

class Store:
    def __init__(self, directory):
        self.dir = directory
        os.makedirs(directory, exist_ok=True)

    def _counter(self):
        try:
            with open(os.path.join(self.dir, "counter.json")) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def issue(self, invoice, date):
        try:
            d = datetime.datetime.strptime(date, "%Y-%m-%d")
        except (ValueError, TypeError):
            raise ValueError("bad date %r" % (date,))
        c = self._counter()
        year = str(d.year)
        c[year] = c.get(year, 0) + 1
        number = "INV-%s-%04d" % (year, c[year])
        with open(os.path.join(self.dir, number + ".json"), "w") as f:
            json.dump(dict(invoice, number=number, date=date), f)
        with open(os.path.join(self.dir, "counter.json"), "w") as f:
            json.dump(c, f)
        return number

    def load(self, number):
        try:
            with open(os.path.join(self.dir, os.path.basename(number) + ".json")) as f:
                return json.load(f)
        except (OSError, ValueError):
            raise StoreError("unknown invoice %s" % number)

    def list(self):
        return sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(self.dir, "INV-*.json")))

    def year_total(self, year):
        return sum(self.load(n)["total_cents"] for n in self.list() if n.split("-")[1] == str(year))
