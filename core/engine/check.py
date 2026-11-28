"""Verify a trace with the engine and an explicitly supplied independent reference."""
import argparse, importlib.util, os, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ledger


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path, nargs="?", default=HERE.parent / "trace")
    parser.add_argument("--reference", type=Path, default=os.environ.get("PRAXIS_TRACE_REFERENCE"))
    args = parser.parse_args(argv)
    if sys.flags.optimize != 0 or not sys.dont_write_bytecode:
        print("use unoptimized Python with -I -B", file=sys.stderr)
        return 2
    if not args.reference:
        print("provide --reference PATH to an independent verifier of the format (a module with verify())", file=sys.stderr)
        return 2
    spec = importlib.util.spec_from_file_location("engine_trace_reference", args.reference)
    reference = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = reference
    spec.loader.exec_module(reference)
    ok = True
    for name, verify in (("ours", ledger.verify), ("reference", reference.verify)):
        result = verify(args.trace)
        print(f"{name}: ok={result.ok} entries={result.entries} head={result.head_hash}")
        for error in result.errors:
            print("   ", error)
        ok = ok and result.ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
