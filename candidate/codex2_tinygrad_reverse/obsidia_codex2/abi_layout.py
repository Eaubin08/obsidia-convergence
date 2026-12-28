"""Controlled host ABI layout probes; results are platform/compiler scoped."""
from __future__ import annotations

import ctypes
import platform


_FIELD_TYPES = {
    "u8": ctypes.c_uint8, "i8": ctypes.c_int8,
    "u16": ctypes.c_uint16, "i16": ctypes.c_int16,
    "u32": ctypes.c_uint32, "i32": ctypes.c_int32,
    "u64": ctypes.c_uint64, "i64": ctypes.c_int64,
    "f32": ctypes.c_float, "f64": ctypes.c_double,
}


def probe_ctypes_structure(fields: tuple[tuple[str, str], ...]) -> dict[str, object]:
    """Ask ctypes' host ABI implementation for offsets, size and alignment.

    Only a closed set of scalar fields is accepted. This does not claim C ABI
    equivalence for another compiler, target, packing pragma, union or bitfield.
    """
    if type(fields) is not tuple or not fields:
        raise ValueError("ABI_FIELDS_REQUIRED")
    names = [name for name, kind in fields if type(name) is str and type(kind) is str]
    if len(names) != len(fields) or len(set(names)) != len(names) or any(not name for name in names):
        raise ValueError("ABI_FIELD_NAMES_INVALID")
    if any(kind not in _FIELD_TYPES for _, kind in fields):
        raise ValueError("ABI_FIELD_TYPE_UNSUPPORTED")
    class _Probe(ctypes.Structure):
        _fields_ = [(name, _FIELD_TYPES[kind]) for name, kind in fields]
    return {
        "platform": platform.platform(), "pointer_bits": ctypes.sizeof(ctypes.c_void_p) * 8,
        "fields": [{"name": name, "type": kind, "offset": getattr(_Probe, name).offset,
                    "size": ctypes.sizeof(_FIELD_TYPES[kind]),
                    "alignment": ctypes.alignment(_FIELD_TYPES[kind])} for name, kind in fields],
        "size": ctypes.sizeof(_Probe), "alignment": ctypes.alignment(_Probe),
        "producer": "Python ctypes.Structure host ABI probe", "status": "HOST_PROFILE_OBSERVED",
        "non_claims": ["not universal", "no packed structs, unions or bitfields", "not cross-compiler validated"],
    }
