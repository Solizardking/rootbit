"""Readable aggregate for two unmodified decisions --full rootbit runs."""
import csv
import hashlib
import json
from pathlib import Path
import sys


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lane(path):
    rows = {}
    elf = path / "bin/rootbit/full.so"
    size = elf.stat().st_size
    with (path / "cases.csv").open() as f:
        for r in csv.DictReader(f):
            k = int(r["operation"]), int(r["case"])
            n = int(r["cu"])
            if (k in rows or n <= 0 or int(r["bytes"]) != size
                    or r["impl"] != "rootbit" or r["group"] != "full"):
                raise ValueError("malformed, duplicated or mislabeled replay row")
            rows[k] = n
    if set(rows) != {(op, i) for op in range(1, 15) for i in range(10000)}:
        raise ValueError("incomplete or unexpected replay coverage")
    return rows, dict(elf_bytes=size, elf_sha256=digest(elf), csv_sha256=digest(path / "cases.csv"))


def summarize(a, b):
    gaps = [x-y for x,y in zip(a,b)]
    return dict(cases=len(gaps), rootbit_mean_cu=round(sum(a)/len(a), 4),
                crust_mean_cu=round(sum(b)/len(b), 4),
                crust_lower=sum(x>0 for x in gaps), ties=sum(x==0 for x in gaps),
                rootbit_lower=sum(x<0 for x in gaps), minimum_crust_lead_cu=min(gaps))


def main():
    out = Path(sys.argv[1])
    a, ma = lane(out / "runs/rootbit")
    b, mb = lane(out / "runs/crust")
    keys = sorted(a)
    print(json.dumps(dict(
        schema="rootbit/community-crust-full/v1",
        corpus_sha256=digest(out / "full.csv"), rootbit=ma, crust=mb,
        aggregate=summarize([a[k] for k in keys], [b[k] for k in keys]),
        operations={str(op): summarize([a[k] for k in keys if k[0] == op],
                                       [b[k] for k in keys if k[0] == op])
                    for op in range(1, 15)},
        scope="official 2.6 accepted case corpus; same layout and unmodified Rootbit harness; no timing or proof",
    ), indent=2))


if __name__ == "__main__":
    main()
