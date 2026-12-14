"""Check a Git checkout against the redacted tree and the isolated link repair."""
import argparse
from collections import Counter
from io import BytesIO
import posixpath
import re
import subprocess
from urllib.parse import unquote, urlsplit

from layout import ROOT, moves, translate

BASE = "3d595d9"
SNAPSHOT = "report-final-20261214"
TARGET = re.compile(rb"(?<=\]\()([^)#\s]+)(?=(?:#[^)]*)?\))")


def git(*args, data=None):
    return subprocess.check_output(["git", "-C", ROOT, *args], input=data)


def tree(ref):
    entries = {}
    for line in git("ls-tree", "-r", ref).decode().splitlines():
        meta, name = line.split("\t", 1)
        entries[name] = meta
    return entries


def blobs(names):
    stream = BytesIO(git("cat-file", "--batch", data="".join(f"{n}\n" for n in names).encode()))
    for name in names:
        _, kind, size = stream.readline().split()
        assert kind == b"blob", name
        yield stream.read(int(size))
        assert stream.read(1) == b"\n"


def resolve(doc, path):
    return posixpath.normpath(posixpath.join(posixpath.dirname(doc), path))


def protected(ref):
    old, new = tree(BASE), tree("HEAD")
    names = []
    pins = 0
    for original, meta in old.items():
        name = translate(original)
        if name.startswith(("results/", "provenance/splits/", "provenance/runs/",
                            "provenance/native_configs/", "baselines/", "provenance/run_configs/")) or (
            name.endswith((".sha256", "/provenance.json")) or
            name in ("docs/design/decisions.md", "archive/WORKSPACE_PLAN.md")
        ):
            if name.endswith(".md") and name.startswith(("results/", "provenance/runs/notes/",
                                                         "provenance/splits/", "docs/design/")):
                names.append(original)
            elif name != "provenance/run_configs/REDACTION.md":
                assert new[name] == meta, name
                pins += 1
    originals = {translate(p) for p in old if translate(p).startswith("baselines/")}
    assert len(originals) == 82
    assert {p for p in new if p.startswith("baselines/")} == originals | {"baselines/README.md"}
    print("Baselines: all 82 original files byte-identical, only README.md added.")
    print(f"{pins} original file modes and Git blobs unchanged, including the baseline bundle and status log.")
    changes, counts = set(), Counter()
    requests = [item for p in names for item in (f"{BASE}:{p}", f"HEAD:{translate(p)}")]
    files = blobs(requests)
    for p in names:
        current = translate(p)
        a, b = next(files), next(files)
        assert TARGET.sub(b"<target>", a) == TARGET.sub(b"<target>", b), current
        if a != b:
            changes.add(current)
        for x, y in zip(TARGET.findall(a), TARGET.findall(b), strict=True):
            path = x.decode()
            target = resolve(p, path)
            if target.startswith("artifacts/"):
                counts["result_artifacts"] += int(p.startswith("results/"))
                counts["ignored"] += 1
                assert x == y, current
            elif urlsplit(path).scheme:
                assert x == y, current
            else:
                assert resolve(current, y.decode()) == translate(target), (current, y)
                if x != y:
                    counts["changed"] += 1
                    counts["result_links"] += int(p.startswith("results/"))
    result_changes(ref, changes, counts["result_links"], counts["result_artifacts"])
    if ref:
        modified = set(git("diff", "--name-only", ref + "^", ref).decode().splitlines())
        assert modified == changes, modified ^ changes
        before, after = tree(ref + "^"), tree(ref)
        for original in names:
            name = translate(original)
            assert before[name] == old[original] and after[name] == new[name], name
    print(f"{len(names)} protected documents checked. {len(changes)} changed, "
          f"{counts['changed']} link targets updated, {counts['ignored']} artifact links preserved. "
          "No changes outside destinations.")


def result_changes(ref, changes, result_links, ignored):
    paths = git("diff", "--name-only", BASE + "..HEAD", "--", "results/").decode().splitlines()
    data = [p for p in paths if not p.endswith(".md")]
    assert not data, data
    print("Results data files changed: 0")
    added = git("diff", "--name-only", "--diff-filter=A", BASE + "..HEAD",
                "--", "results/").decode().splitlines()
    assert added == ["results/README.md"], added
    print("Results additions: results/README.md only")
    changed = sorted(p for p in changes if p.startswith("results/"))
    assert set(paths) == set(added + changed)
    assert (len(changed), result_links) == (7, 18)
    revisions = git("log", "--format=%H", BASE + "..HEAD", "--", *changed).decode().splitlines()
    assert revisions == [git("rev-parse", ref).decode().strip()], revisions
    print(f"Results Markdown: {len(changed)} original files, {result_links} destinations, "
          f"{ref} only, 0 byte differences after masking, {ignored} artifact links unchanged.")


def old_paths():
    # Match paths from the map only at repository-path boundaries. An expression
    # such as a Path variable divided by a filename is not a string literal.
    patterns = []
    for old, new in moves():
        if new == "experiments/matched_replay/slurm":
            patterns.append(re.escape(old) + r"/submit_")
        elif new == "provenance/runs":
            patterns.append(re.escape(old) + r"/(?:registry[.]|notes/)")
        elif old.endswith((".md", ".py")):
            patterns.append(re.escape(old) + r"(?![\w.])")
        else:
            patterns.append(re.escape(old) + r"/(?=[\w*{])")
    pattern = re.compile(r"(?<![\w.-])(?<!\w/)(?<!\-/)(?:" + "|".join(patterns) + ")")
    # Use one Git scan, then filter longer paths and immutable historical sources.
    terms = [arg for old, _ in moves() for arg in ("-e", old if "." in old else old + "/")]
    hits = git("grep", "--threads=1", "-nIF", *terms, "HEAD", "--").decode().splitlines()
    exceptions = {
        "docs/LAYOUT.md", "docs/design/decisions.md", "docs/design/KV_SELECTION_AUDIT.md",
        "archive/WORKSPACE_PLAN.md", "archive/report-v16/feedback-v16.md",
        "archive/report-v16/report_v16_feedback.py", "experiments/ALIGNMENT.md",
        "experiments/matched_replay/E0_REPORT.md", "paper/E5_LABEL_AUDIT.md",
        "provenance/splits/fresh150-128k/SUPERSEDED.md", "provenance/runs/registry.tsv",
        "provenance/upstream.json", "exhibits/numbers.csv", "exhibits/claims.csv",
    }
    records = ("provenance/runs/notes/", "provenance/run_configs/", "provenance/source_docs/",
               "provenance/native_configs/", "exhibits/data/")
    errors, historical = set(), set()
    for line in hits:
        _, path, number, content = line.split(":", 3)
        if not pattern.search(content):
            continue
        if (path in exceptions or path.startswith(records) or
                (path.startswith("results/") and path != "results/README.md")):
            historical.add(path)
        else:
            errors.add((path, number))
    if errors:
        raise SystemExit(f"Unexpected historical references: {sorted(errors)[:24]}")
    print(f"Old paths: {len(historical)} records or layout guides, 0 unexpected files.")


def markdown():
    errors = []
    links = skipped = historical = 0
    snapshot = set(git("ls-tree", "-rt", "--name-only", SNAPSHOT).decode().splitlines())
    documents = git("ls-files", "*.md").decode().splitlines()
    for name in documents:
        original = translate(name, reverse=True)
        data = (ROOT / name).read_bytes()
        archived_log = name == "archive/WORKSPACE_PLAN.md"
        if archived_log:
            # Resolve the original relative links in the published checkout.
            assert data == git("show", f"{SNAPSHOT}:{original}"), name
        for raw in TARGET.findall(data):
            url = urlsplit(raw.decode())
            if url.scheme or url.netloc:
                continue
            path = unquote(url.path)
            if any(resolve(doc, path).startswith("artifacts/") for doc in (name, original)):
                skipped += 1
                continue
            if archived_log:
                historical += 1
                if resolve(original, path) not in snapshot:
                    errors.append((f"{SNAPSHOT}:{original}", path))
                continue
            links += 1
            if not (ROOT / resolve(name, path)).exists():
                errors.append((name, path))
    print(f"{len(documents)} Markdown files, {links} current paths, "
          f"{historical} status log paths at {SNAPSHOT}, {skipped} ignored artifact links, "
          f"{len(errors)} missing targets.")
    if errors:
        raise SystemExit(str(errors))


def citations():
    assert git("rev-parse", SNAPSHOT + "^{commit}").decode().strip() == "0e3e09fda7ec3f3c64d4dbaff67b586d6377a564"
    guide = (ROOT / "docs/LAYOUT.md").read_text()
    targets = re.findall(r"/blob/0e3e09f[0-9a-f]{33}/([^#)]+)(?:#L(\d+)-L(\d+))?\)", guide)
    assert len(targets) == 9
    for (old, lo, hi), data in zip(targets, blobs([f"{SNAPSHOT}:{t[0]}" for t in targets]), strict=True):
        current = ROOT / translate(old)
        assert current.is_file(), current
        if lo:
            assert 1 <= int(lo) <= int(hi) <= len(data.splitlines())
        else:
            assert current.read_bytes() == data, current
    print("9 pinned files and their current destinations verified, including 2 line ranges at the tag.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--link-commit", default="3977320", help="Also verify the exclusive scope of this commit")
    args = parser.parse_args()
    protected(args.link_commit)
    citations()
    markdown()
    old_paths()
