"""Compare all table numeric tokens and ledger rows with the figures branch at a pinned revision."""
import argparse
import re
import subprocess
from pathlib import Path

TOKENS = re.compile(r"(?<!\w)[+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?")
GROUPS = {r"\midrule \multicolumn{8}{@{}l}{\textit{"+s+r"}} \\" for s in
          ("The selection process", "The selected content")}


def tokens(source):
    # Only the two new prose group rows carry an extra LaTeX argument (column count).
    text = "\n".join(line for line in source.splitlines() if line not in GROUPS)
    # Keep the page size as a number in both spellings. RQ numbers are identifiers.
    text = re.sub(r"\bQuest(?: p|-)(8|16)\b", r"Quest \1", text)
    return TOKENS.findall(text)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", required=True, type=Path)
    p.add_argument("--base", required=True)
    args = p.parse_args()
    def git(*cmd):
        return subprocess.check_output(["git", "-C", str(args.repo), *cmd])
    folder = "paper/build/tables"
    tracked = git("ls-tree", "-r", "--name-only", args.base, folder).decode().splitlines()
    count = 0
    for suffix in (".tex", ".values.csv"):
        old = {path for path in tracked if path.endswith(suffix)}
        current = {str(p.relative_to(args.repo)) for p in (args.repo/folder).glob("*"+suffix)}
        assert old == current, (old-current, current-old)
        for path in sorted(old):
            before, after = git("show", args.base+":"+path), (args.repo/path).read_bytes()
            if suffix == ".tex":
                a, b = tokens(before.decode()), tokens(after.decode())
                if a != b:
                    raise ValueError(f"{path}: numeric tokens differ\n{a}\n{b}")
                count += len(a)
                print(f"{Path(path).name}: {len(a)} tokens, 0 changes")
            elif before != after:
                raise ValueError(f"{path}: table ledger changed")
        print(f"{len(old)} {suffix} files verified.")
    print(f"{count} numeric tokens checked; 0 changes across all tables.")


if __name__ == "__main__":
    main()
