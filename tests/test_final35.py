"""The final pass must shrink the range build without touching it by default."""
import hashlib
import json
import struct
import unittest
from pathlib import Path
from types import SimpleNamespace

from compare.differential35 import build
from rb import final35, ir, proof35
from rb.language import Program
from rb.pairproof import certify
from rb.sbpf import Assembler

RANGE = 'd1e20ccedc37100b888cd8b567b6b022b22f544f9a7afd63a4cc52106335b88f'


def body(emit, fixed=10392):
    a = Assembler()
    emit(a)
    return SimpleNamespace(insns=a.insns, labels=a.labels, failures=a.failures,
                           sections=[], repeat_bounds={}, fixed=fixed)


class FinalBuild(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.program = Program(ir.encode(Path('compare/full.root').read_text()))
        cls.plain = build(cls.program, True)[0]
        cls.binary, cls.targets = build(cls.program, True, True)
        cls.targets['pair'] = certify(list(struct.iter_unpack('<BBhi', cls.binary[120:])))

    def test_range_profile_is_unchanged(self):
        self.assertEqual(hashlib.sha256(self.plain).hexdigest(), RANGE)

    def test_final_profile_is_smaller_and_reported(self):
        self.assertEqual((len(self.plain), len(self.binary)), (8392, 8224))
        report = json.loads(Path('compare/final35-proof.json').read_text())
        self.assertEqual([x['operation'] for x in report['arms']], list(range(1, 15)))
        for arm in report['arms']:
            self.assertEqual(arm['status'], 'proved')
            self.assertEqual(arm['elf_sha256'], hashlib.sha256(self.binary).hexdigest())

    def test_paired_leaf_is_byte_identical(self):
        def leaf(blob):
            code = list(struct.iter_unpack('<BBhi', blob[120:]))
            start = certify(code)
            return code[start:start+128]
        self.assertEqual(leaf(self.plain), leaf(self.binary))

    def test_changed_immediate_store_is_rejected(self):
        row = struct.pack('<BBhi', 0x7a, 1, 112, 1 << 26)
        blob = bytearray(self.binary)
        blob[self.binary.index(row, 120)+4] ^= 1
        with self.assertRaisesRegex(ValueError, 'inconclusive or mismatch'):
            proof35.validate(self.program, bytes(blob), 12, dict(self.targets))


class FinalPass(unittest.TestCase):
    def test_immediate_store(self):
        def emit(a):
            a.const(2, 7)
            a.store(1, 104, 2)
        c = body(emit)
        final35.finish(c)
        self.assertEqual([r[:5] for r in c.insns], [(0x7a, 1, 0, 104, 7)])

    def test_immediate_store_keeps_a_live_register(self):
        def emit(a):
            a.const(2, 7)
            a.store(1, 104, 2)
            a.store(1, 112, 2)
        c = body(emit)
        final35.finish(c)
        self.assertEqual([r[0] for r in c.insns], [0xb7, 0x7b, 0x7b])

    def test_commutative_swap(self):
        def emit(a):
            a.load(2, 1, 10400)
            a.load(7, 1, 10408)
            a.alu('*', 2, 7, reg=True)
            a.mov(7, 2)
            a.store(1, 104, 7)
        c = body(emit)
        final35.finish(c)
        self.assertEqual([r[:3] for r in c.insns][2:], [(0x2f, 7, 2), (0x7b, 1, 7)])

    def test_subtraction_is_not_swapped(self):
        def emit(a):
            a.load(2, 1, 10400)
            a.load(7, 1, 10408)
            a.alu('-', 2, 7, reg=True)
            a.mov(7, 2)
            a.store(1, 104, 7)
        c = body(emit)
        final35.finish(c)
        self.assertEqual(c.insns[2][:3], (0x1f, 2, 7))

    def test_copy_is_renamed_across_a_branch(self):
        def emit(a):
            a.load(2, 1, 10400)
            a.mov(7, 2)
            skip = a.label()
            a.branch('==', 7, 0, skip)
            a.alu('+', 7, 1)
            a.mark(skip)
            a.store(1, 104, 7)
        c = body(emit)
        final35.finish(c)
        self.assertEqual([r[:3] for r in c.insns],
                         [(0x79, 2, 1), (0x15, 2, 0), (0x07, 2, 0), (0x7b, 1, 2)])
        self.assertEqual(c.labels, {'L1': 3})

    def test_copy_stays_when_its_source_is_read_later(self):
        def emit(a):
            a.load(2, 1, 10400)
            a.mov(7, 2)
            a.alu('+', 7, 1)
            a.store(1, 104, 7)
            a.store(1, 112, 2)
        c = body(emit)
        final35.finish(c)
        self.assertEqual(len(c.insns), 5)

    def test_copy_stays_when_the_range_has_another_entry(self):
        def emit(a):
            a.load(2, 1, 10400)
            a.load(7, 1, 10408)
            join = a.label()
            a.branch('==', 2, 0, join)
            a.mov(7, 2)
            a.mark(join)
            a.store(1, 104, 7)
        c = body(emit)
        final35.finish(c)
        self.assertEqual(len(c.insns), 5)

    def test_account_base_is_never_renamed(self):
        def emit(a):
            a.mov(7, 1)
            a.load(2, 7, 10400)
            a.store(7, 104, 2)
        c = body(emit)
        final35.finish(c)
        self.assertEqual(c.insns[0][:3], (0xbf, 7, 1))

    def test_calls_block_renaming(self):
        def emit(a):
            a.load(2, 1, 10400)
            a.mov(7, 2)
            a.emit(0x85, 0, 1, text='local ratio')
            a.store(1, 104, 7)
        c = body(emit)
        final35.finish(c)
        self.assertEqual(len(c.insns), 4)


if __name__ == '__main__':
    unittest.main()
