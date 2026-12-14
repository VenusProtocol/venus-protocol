"""Check that every Access Control Manager permission string names the function that checks it.

The Certora access rules model the ACM answer per caller and cannot see the string, so a setter that checks
another function's permission would still pass them. This script closes that gap: for each
`ensureAllowed("sig")` or `_checkAccessAllowed("sig")`, the function name and the ABI types in `sig` must match
the enclosing function. An internal `__name` helper may check the string of its public `_name` entry point.
Contract, interface and enum parameters are accepted for any ABI type.

Usage: python3 tests/certora/scripts/check_acl_strings.py <file.sol> ...   (exit code 1 on a mismatch)
"""
import pathlib
import re
import sys

ELEMENTARY = re.compile(r"^(u?int\d*|address|bool|string|bytes\d*)$")


def abi_type(param):
    words = re.sub(r"\b(memory|calldata|storage|payable)\b", "", param).split()
    m = re.match(r"([A-Za-z0-9_.]+)((\[\d*\])*)$", words[0])
    base, arr = m.group(1), m.group(2)
    if base in ("uint", "int"):
        base += "256"
    return (base + arr) if ELEMENTARY.match(base) else None  # None: user type, any ABI type allowed


def main(paths):
    checked, bad = 0, 0
    for path in paths:
        src = pathlib.Path(path).read_text()
        for m in re.finditer(r'(?:ensureAllowed|_checkAccessAllowed)\(\s*"([^"]+)"\s*\)', src):
            heads = list(re.finditer(r"function\s+(\w+)\s*\(([^)]*)\)", src[: m.start()]))
            if not heads:
                continue
            checked += 1
            name, params = heads[-1].group(1), heads[-1].group(2)
            types = [abi_type(p) for p in params.split(",") if p.strip()]
            sig = m.group(1)
            sig_name, sig_args = sig.split("(", 1)
            sig_types = [a for a in sig_args.rstrip(")").split(",") if a]
            ok = (
                name in (sig_name, "_" + sig_name)
                and len(types) == len(sig_types)
                and all(t is None or t == s for t, s in zip(types, sig_types))
            )
            if not ok:
                bad += 1
                line = src.count("\n", 0, m.start()) + 1
                print(f'{path}:{line}: function {name}({params.strip()}) checks "{sig}"')
    print(f"checked {checked} permission strings, {bad} mismatches")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
