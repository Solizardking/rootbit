"""Isolated Z3 context per large selector. The parent checks the ELF digest."""
import json
import struct
import sys
from pathlib import Path

from differential35 import build
from rb import proof35,ir
from rb.language import Program
from rb.pairproof import certify


def run(op,final=False):
    program=Program(ir.encode(Path('compare/full.root').read_text()))
    binary,targets=build(program,True,final)
    targets['pair']=certify(list(struct.iter_unpack('<BBhi',binary[120:])))
    return proof35.validate(program,binary,op,targets)


if __name__=='__main__':
    print(json.dumps(run(int(sys.argv[1]),sys.argv[2:]==['--final-opt'])))
