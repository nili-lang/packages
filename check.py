# checks list.txt, and fetches and checks the packages that are not in the list given as the second argument.
# check.py list.txt [old list.txt] [--nili path]. nothing of a package is run, only nili check looks at it
import os, re, subprocess, sys, tempfile

NAME = re.compile(r"[a-z][a-z0-9_]{0,39}")
URL = re.compile(r"https://[a-z0-9.-]+(/[A-Za-z0-9_.-]+)+")
VERSION = re.compile(r"v?\d+(\.\d+)*")
TAKEN = {"std", "main", "test", "nili"}


def read(path, problems):
    out = {}
    last = ""
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, 1):
            where = f"{path}:{number}"
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            parts = line.split(" ", 2)
            if len(parts) != 3 or not parts[2].strip():
                problems.append(f"{where}: a line is `name url what it is`")
                continue
            name, url, about = parts
            if not NAME.fullmatch(name) or name in TAKEN:
                problems.append(f"{where}: {name!r} can't be a name, use a-z, 0-9 and _")
            if not URL.fullmatch(url) or ".." in url:
                problems.append(f"{where}: {url!r} is not a plain https url")
            if len(about) > 100 or not about.isprintable() or about != " ".join(about.split()):
                problems.append(f"{where}: the description is one plain sentence, up to 100 characters")
            if name in out:
                problems.append(f"{where}: {name} is there twice")
            elif name < last:
                problems.append(f"{where}: {name} comes before {last}")
            if url in [u for u, _ in out.values()]:
                problems.append(f"{where}: {url} is there twice")
            out[name] = (url, about)
            last = name
    return out


def git(*args):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}
    return subprocess.run(["git", *args], capture_output=True, text=True, timeout=120, env=env)


def newest(url):
    out = git("ls-remote", "--tags", "--refs", "--", url)
    if out.returncode != 0:
        return None
    tags = [line.split("refs/tags/")[1] for line in out.stdout.splitlines()]
    tags = [t for t in tags if VERSION.fullmatch(t)]
    return max(tags, key=lambda t: [int(n) for n in t.lstrip("v").split(".")], default="")


def look_at(name, url, nili):
    tag = newest(url)
    if tag is None:
        return [f"{name}: cannot read {url}, is it public?"]
    if not tag:
        return [f"{name}: no version tag like v0.1.0"]
    with tempfile.TemporaryDirectory() as home:
        root = os.path.join(home, name)
        out = git("-c", "core.symlinks=false", "clone", "-q", "--depth", "1", "--branch", tag, "--", url, root)
        if out.returncode != 0:
            return [f"{name}: cannot fetch {tag}\n{out.stderr.strip()}"]
        files = sorted(os.listdir(root))
        modules = [f for f in files if f.endswith(".nili")]
        problems = []
        if not modules:
            problems.append(f"{name}: no .nili file at the top of the repo")
        if not any(f.lower().startswith(("license", "copying")) for f in files):
            problems.append(f"{name}: no license file")
        env = {"PATH": os.environ["PATH"], "HOME": home, "NO_COLOR": "1"}
        if "nili.pkg" in files:
            out = subprocess.run([nili, "get", root], capture_output=True, text=True, timeout=300, env=env)
            if out.returncode != 0:
                problems.append(f"{name}: what it needs can't be fetched\n{out.stderr.strip()}")
        for f in modules:
            out = subprocess.run([nili, "check", f], cwd=root, capture_output=True, text=True, timeout=120, env=env)
            if out.returncode != 0:
                problems.append(f"{name} {tag}: {f} has errors\n{(out.stdout + out.stderr).strip()}")
        if not problems:
            print(f"{name} {tag} is fine, {len(modules)} modules")
        return problems


def main():
    args = sys.argv[1:]
    nili = "nili"
    if "--nili" in args:
        at = args.index("--nili")
        nili = os.path.abspath(args[at + 1])
        del args[at : at + 2]
    problems = []
    now = read(args[0], problems)
    before = read(args[1], []) if len(args) > 1 else {}
    if not problems:
        for name, (url, _) in now.items():
            if before.get(name, ("", ""))[0] != url:
                problems += look_at(name, url, nili)
        for name, (url, _) in before.items():
            if name not in now:
                print(f"note: {name} is taken out of the list")
            elif now[name][0] != url:
                print(f"note: {name} moves from {url} to {now[name][0]}, make sure its owner wants that")
    for p in problems:
        print(f"error: {p}", file=sys.stderr)
    print(f"{len(now)} packages in the list")
    sys.exit(1 if problems else 0)


main()
