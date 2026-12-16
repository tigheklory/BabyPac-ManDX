#!/usr/bin/env python3
"""Minimal strict MC6809 instruction decoder for relocation evidence.

Decodes length, operands, static targets and base cycle counts (MC6809 datasheet
values). Undefined opcodes and postbytes raise ``DecodeError``; nothing is guessed.
The module is independent of the relocation engine so it can check the engine's
output, and it is itself cross-checked against F9DASM by the test suite/builder.
"""

from __future__ import annotations

from dataclasses import dataclass


class DecodeError(ValueError):
    """Bytes do not form a documented MC6809 instruction."""


@dataclass(frozen=True)
class Instruction:
    address: int
    raw: bytes
    mnemonic: str
    mode: str
    cycles: int            # base cycles; not-taken count for long conditionals
    target: int | None     # static 16-bit target of a relative/extended/PCR/imm16 operand
    target_kind: str | None  # branch8 branch16 pcr8 pcr16 extended immediate16 extended_indirect
    operand_offset: int | None
    postbyte: int | None = None

    @property
    def size(self) -> int:
        return len(self.raw)

    @property
    def end(self) -> int:
        return self.address + self.size

    @property
    def is_branch(self) -> bool:
        return self.target_kind in {"branch8", "branch16"}

    @property
    def is_call(self) -> bool:
        return self.mnemonic in {"JSR", "BSR", "LBSR"}

    @property
    def is_computed_transfer(self) -> bool:
        return self.mnemonic in {"JMP", "JSR"} and self.mode == "indexed"

    @property
    def ends_flow(self) -> bool:
        if self.mnemonic in {"RTS", "RTI", "BRA", "LBRA", "JMP"}:
            return True
        return self.mnemonic in {"PULS", "PULU"} and bool(self.raw[-1] & 0x80)


_CC = "RA RN HI LS CC CS NE EQ VC VS PL MI GE LT GT LE".split()
_PRIMARY: dict[int, tuple[str, str, int]] = {}
_PAGE2: dict[int, tuple[str, str, int]] = {}
_PAGE3: dict[int, tuple[str, str, int]] = {}

_UNARY = {0: "NEG", 3: "COM", 4: "LSR", 6: "ROR", 7: "ASR", 8: "ASL", 9: "ROL",
          10: "DEC", 12: "INC", 13: "TST", 14: "JMP", 15: "CLR"}
for _low, _name in _UNARY.items():
    _jump = _name == "JMP"
    _PRIMARY[_low] = (_name, "direct", 3 if _jump else 6)
    _PRIMARY[0x60 + _low] = (_name, "indexed", 3 if _jump else 6)
    _PRIMARY[0x70 + _low] = (_name, "extended", 4 if _jump else 7)
    if not _jump:
        _PRIMARY[0x40 + _low] = (_name + "A", "inherent", 2)
        _PRIMARY[0x50 + _low] = (_name + "B", "inherent", 2)
for _low, _name in enumerate(_CC):
    _PRIMARY[0x20 + _low] = ("B" + _name, "relative8", 3)
    if _low:
        _PAGE2[0x20 + _low] = ("LB" + _name, "relative16", 5)
_PRIMARY.update({
    0x12: ("NOP", "inherent", 2), 0x13: ("SYNC", "inherent", 4),
    0x16: ("LBRA", "relative16", 5), 0x17: ("LBSR", "relative16", 9),
    0x19: ("DAA", "inherent", 2), 0x1A: ("ORCC", "immediate8", 3),
    0x1C: ("ANDCC", "immediate8", 3), 0x1D: ("SEX", "inherent", 2),
    0x1E: ("EXG", "registers", 8), 0x1F: ("TFR", "registers", 6),
    0x30: ("LEAX", "indexed", 4), 0x31: ("LEAY", "indexed", 4),
    0x32: ("LEAS", "indexed", 4), 0x33: ("LEAU", "indexed", 4),
    0x34: ("PSHS", "stack", 5), 0x35: ("PULS", "stack", 5),
    0x36: ("PSHU", "stack", 5), 0x37: ("PULU", "stack", 5),
    0x39: ("RTS", "inherent", 5), 0x3A: ("ABX", "inherent", 3),
    0x3B: ("RTI", "inherent", 15), 0x3C: ("CWAI", "immediate8", 20),
    0x3D: ("MUL", "inherent", 11), 0x3F: ("SWI", "inherent", 19),
    0x8D: ("BSR", "relative8", 7),
})
_MODES = ("immediate", "direct", "indexed", "extended")


def _accumulator_row(base: int, names: dict[int, str], table, extra: int = 0) -> None:
    for low, name in names.items():
        for index, mode in enumerate(_MODES):
            wide = name in {"SUBD", "ADDD", "CMPX", "CMPD", "CMPY", "CMPU", "CMPS"}
            load16 = name in {"LDD", "LDX", "LDU", "LDY", "LDS", "STD", "STX", "STU", "STY", "STS"}
            store = name.startswith("ST")
            if mode == "immediate":
                if store or name == "JSR":
                    continue
                cycles = 4 if wide else (3 if load16 else 2)
                kind = "immediate16" if wide or load16 else "immediate8"
            else:
                cycles = 6 if wide else (5 if load16 else 4)
                if name == "JSR":
                    cycles = 7
                if mode == "extended":
                    cycles += 1
                kind = mode
            table[base + 0x10 * index + low] = (name, kind, cycles + extra)


_accumulator_row(0x80, {0: "SUBA", 1: "CMPA", 2: "SBCA", 3: "SUBD", 4: "ANDA", 5: "BITA",
                        6: "LDA", 7: "STA", 8: "EORA", 9: "ADCA", 10: "ORA", 11: "ADDA",
                        12: "CMPX", 13: "JSR", 14: "LDX", 15: "STX"}, _PRIMARY)
_accumulator_row(0xC0, {0: "SUBB", 1: "CMPB", 2: "SBCB", 3: "ADDD", 4: "ANDB", 5: "BITB",
                        6: "LDB", 7: "STB", 8: "EORB", 9: "ADCB", 10: "ORB", 11: "ADDB",
                        12: "LDD", 13: "STD", 14: "LDU", 15: "STU"}, _PRIMARY)
_accumulator_row(0x80, {3: "CMPD", 12: "CMPY", 14: "LDY", 15: "STY"}, _PAGE2, 1)
_accumulator_row(0xC0, {14: "LDS", 15: "STS"}, _PAGE2, 1)
_accumulator_row(0x80, {3: "CMPU", 12: "CMPS"}, _PAGE3, 1)
_PAGE2[0x3F] = ("SWI2", "inherent", 20)
_PAGE3[0x3F] = ("SWI3", "inherent", 20)

# low nibble of a 1xxxxxxx postbyte -> (extra operand bytes, extra cycles)
_INDEXED = {0: (0, 2), 1: (0, 3), 2: (0, 2), 3: (0, 3), 4: (0, 0), 5: (0, 1), 6: (0, 1),
            8: (1, 1), 9: (2, 4), 11: (0, 4), 12: (1, 1), 13: (2, 5), 15: (2, 2)}


def _signed(data: bytes) -> int:
    return int.from_bytes(data, "big", signed=True)


def decode(image: bytes, base: int, address: int) -> Instruction:
    offset = address - base
    if not 0 <= offset < len(image):
        raise DecodeError(f"address outside image: {address:04X}")
    cursor = offset
    opcode = image[cursor]
    table = _PRIMARY
    if opcode in (0x10, 0x11):
        table = _PAGE2 if opcode == 0x10 else _PAGE3
        cursor += 1
        if cursor >= len(image):
            raise DecodeError("truncated instruction")
        opcode = image[cursor]
    if opcode not in table:
        raise DecodeError(f"undefined opcode at {address:04X}")
    mnemonic, mode, cycles = table[opcode]
    cursor += 1
    target = None
    target_kind = None
    operand_offset = cursor - offset
    postbyte = None

    def take(count: int) -> bytes:
        nonlocal cursor
        if cursor + count > len(image):
            raise DecodeError("truncated instruction")
        data = image[cursor:cursor + count]
        cursor += count
        return data

    if mode == "inherent":
        operand_offset = None
    elif mode in {"immediate8", "direct"}:
        take(1)
    elif mode in {"stack", "registers"}:
        postbyte = take(1)[0]
        if mode == "stack":
            cycles += sum((1, 1, 1, 1, 2, 2, 2, 2)[bit] for bit in range(8) if postbyte >> bit & 1)
        else:
            valid = {0, 1, 2, 3, 4, 5, 8, 9, 10, 11}
            left, right = postbyte >> 4, postbyte & 15
            if left not in valid or right not in valid or (left ^ right) & 8:
                raise DecodeError(f"invalid register pair at {address:04X}")
    elif mode == "immediate16":
        target, target_kind = int.from_bytes(take(2), "big"), "immediate16"
    elif mode == "extended":
        target, target_kind = int.from_bytes(take(2), "big"), "extended"
    elif mode in {"relative8", "relative16"}:
        width = 1 if mode == "relative8" else 2
        displacement = _signed(take(width))
        target = (address + cursor - offset + displacement) & 0xFFFF
        target_kind = "branch8" if width == 1 else "branch16"
    elif mode == "indexed":
        postbyte = take(1)[0]
        operand_offset += 1
        if not postbyte & 0x80:
            cycles += 1
        else:
            low = postbyte & 0x0F
            indirect = bool(postbyte & 0x10)
            if low not in _INDEXED or (indirect and low in (0, 2)) or (low == 15 and postbyte != 0x9F):
                raise DecodeError(f"invalid indexed postbyte at {address:04X}")
            width, extra = _INDEXED[low]
            cycles += extra + (3 if indirect else 0)
            data = take(width)
            if low in (12, 13):
                target = (address + cursor - offset + _signed(data)) & 0xFFFF
                target_kind = "pcr8" if width == 1 else "pcr16"
            elif low == 15:
                target, target_kind = int.from_bytes(data, "big"), "extended_indirect"
    return Instruction(address, bytes(image[offset:cursor]), mnemonic, mode, cycles,
                       target, target_kind, operand_offset, postbyte)
