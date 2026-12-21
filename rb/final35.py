"""Final register cleanup for the range profile, after every flow sweep.

Three rewrites, each justified by backward liveness on the linked main body:

* ``mov rX, imm`` then a store of rX, with rX dead afterwards, becomes one
  immediate store.
* ``A op= B`` then ``mov B, A`` for a commutative op, with A dead afterwards,
  becomes ``B op= A``.
* ``mov A, B`` with B dead afterwards is a rename. When A's live range from
  that copy is closed (no other entry, no call, exit or wide constant, and B
  untouched inside it), rename A to B in the range and drop the copy.

The paired leaf and its local helper stay byte-identical for translation
validation, and r1 stays the account base: it is never renamed or written.
Calls are assumed to read every register.
"""
from .sbpf import ALU, JUMPS, LOAD, STORE, Assembler

REVERSE = {v: k for k, v in ALU.items()}
COMMUTATIVE = {ALU[s] | 8 for s in '+*|&^'}
STORE_IMM = {0x7b: 0x7a, 0x73: 0x72, 0x6b: 0x6a, 0x63: 0x62}
EVERY = frozenset(range(10))


def finish(c):
    while _pass(c):
        pass


def _frozen(code):
    frozen = set()
    for i, row in enumerate(code):
        if row[0] == 119 and row[4] == 42:
            frozen.update(range(i-1, i+127))
    return frozen


def _analyse(c, code, frozen):
    """Return (uses, defs, successors, barriers) or None for unknown code."""
    n = len(code)
    uses, defs, edges = [], [], []
    barriers = {0}
    exits = []
    for i, (op, d, s, o, k, t) in enumerate(code):
        u, w, e = set(), set(), [i+1]
        kind = op & 7
        if i in frozen:
            u = set(EVERY)
            if op in (5, 149):
                e = []
            if isinstance(o, str) and o not in c.failures.values():
                if o not in c.labels:
                    return None
                e.append(c.labels[o])
        elif op == 0:
            pass
        elif op == 24:
            w = {d}
        elif op == 5:
            if o in c.failures.values():
                e = []
            elif o in c.labels:
                e = [c.labels[o]]
            else:
                return None
        elif op == 149:
            u = {0}
            exits.append(i)
            e = []
        elif op == 133:
            u = set(EVERY)
            if t.startswith('local L'):
                target = t.split()[1]
                if target not in c.labels:
                    return None
                barriers.add(c.labels[target])
        elif op & ~8 in JUMPS.values():
            u = {d, s} if op & 8 else {d}
            if not isinstance(o, str):
                return None
            if o not in c.failures.values():
                if o not in c.labels:
                    return None
                e.append(c.labels[o])
        elif op in STORE.values():
            u = {d, s}
        elif op in STORE_IMM.values():
            u = {d}
        elif op in LOAD.values():
            u, w = {s}, {d}
        elif op in (183, 191):
            u, w = ({s} if op == 191 else set()), {d}
        elif kind == 7 and (op & ~8 in ALU.values() or op in (0x67, 0x77, 0x6f, 0x7f)):
            u, w = ({d, s} if op & 8 else {d}), {d}
        else:
            return None
        uses.append(u - {10})
        defs.append(w)
        edges.append([j for j in e if j < n])
    # A local function returns r0..r5 to its caller, so its exits read more
    # than the program's own exits do.
    inside, todo = set(), [b for b in barriers if b]
    while todo:
        i = todo.pop()
        if i not in inside:
            inside.add(i)
            todo.extend(edges[i])
    for i in exits:
        if i in inside:
            uses[i] = set(EVERY)
    return uses, defs, edges, barriers


def _pass(c):
    code = c.insns
    if c.repeat_bounds or not getattr(c, 'fixed', 0):
        return False
    frozen = _frozen(code)
    facts = _analyse(c, code, frozen)
    if facts is None:
        return False
    uses, defs, edges, barriers = facts
    n = len(code)
    after = [set() for _ in range(n)]
    changed = True
    while changed:
        changed = False
        for i in reversed(range(n)):
            out = set()
            for j in edges[i]:
                out |= uses[j] | (after[j] - defs[j])
            if out != after[i]:
                after[i], changed = out, True
    before = lambda i: uses[i] | (after[i] - defs[i])
    targets = set(barriers)
    preds = {i: set() for i in range(n)}
    for i, e in enumerate(edges):
        for j in e:
            preds[j].add(i)
            if j != i+1:
                targets.add(j)
    erase = set()
    for i in range(n-1):
        if {i, i+1} & (frozen | erase) or i+1 in targets:
            continue
        op, d, s, o, k, t = code[i]
        op2, d2, s2, o2, k2, t2 = code[i+1]
        if (op == 183 and op2 in STORE_IMM and s2 == d and d2 != d
                and d not in after[i+1]):
            size = {v: b for b, v in STORE.items()}[op2]
            code[i+1] = (STORE_IMM[op2], d2, 0, o2, k, f"st{size*8} [r{d2}{o2:+d}], {k}")
            erase.add(i)
        elif (op in COMMUTATIVE and op2 == 191 and (d2, s2) == (s, d) and d != s and 1 not in (d, s)
                and d not in after[i+1]):
            a = Assembler()
            a.alu(REVERSE[op & ~8], s, d, reg=True)
            code[i] = a.insns[0]
            erase.add(i+1)
    if not erase:
        for i, (op, d, s, o, k, t) in enumerate(code):
            if op != 191 or i in frozen or d == s or {d, s} & {1, 10} or s in after[i]:
                continue
            region, todo = set(), [i+1]
            while todo:
                j = todo.pop()
                if j < n and j not in region and d in before(j):
                    region.add(j)
                    todo.extend(edges[j])
            if not region or region & (frozen | barriers):
                continue
            if any(code[j][0] in (0, 24, 133, 149) or s in uses[j] | defs[j]
                   or not preds[j] <= region | {i} or (i in preds[j] and j != i+1)
                   for j in region):
                continue
            for j in region:
                code[j] = _rename(code[j], d, s)
            erase.add(i)
            break
    if not erase:
        return False
    new, reloc = [], []
    for i, row in enumerate(code):
        reloc.append(len(new))
        if i not in erase:
            new.append(row)
    reloc.append(len(new))
    c.insns = new
    c.labels = {name: reloc[i] for name, i in c.labels.items()}
    c.sections = [(name, reloc[i]) for name, i in c.sections]
    return True


def _rename(row, old, new):
    op, d, s, o, k, t = row
    pick = lambda r: new if r == old else r
    a = Assembler()
    if op in LOAD.values():
        a.load(pick(d), pick(s), o, {v: b for b, v in LOAD.items()}[op])
    elif op in STORE.values():
        a.store(pick(d), o, pick(s), {v: b for b, v in STORE.items()}[op])
    elif op in STORE_IMM.values():
        return (op, pick(d), s, o, k, t.replace(f"[r{old}", f"[r{new}"))
    elif op == 191:
        a.emit(op, pick(d), pick(s), text=f"mov r{pick(d)}, r{pick(s)}")
    elif op == 183:
        a.const(pick(d), k)
    elif op & ~8 in JUMPS.values():
        symbol = {v: b for b, v in JUMPS.items()}[op & ~8]
        a.branch(symbol, pick(d), pick(s) if op & 8 else k, o, reg=bool(op & 8))
    elif op & ~8 in ALU.values():
        a.alu(REVERSE[op & ~8], pick(d), pick(s) if op & 8 else k, reg=bool(op & 8))
    else:
        reg = bool(op & 8)
        sign = {0x67: '<<', 0x77: '>>', 0x6f: '<<', 0x7f: '>>'}[op]
        arg = f"r{pick(s)}" if reg else str(k)
        a.emit(op, pick(d), pick(s) if reg else 0, imm=0 if reg else k,
               text=f"r{pick(d)} {sign}= {arg}")
    return a.insns[0]
