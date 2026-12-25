# works on packages/name.toml, the file each package has here.
#   pkg.py new URL [NAME]        writes the file of a new package at its newest version tag
#   pkg.py bump NAME [VERSION]   takes the newest version, or that one
#   pkg.py check [--since REV]   checks all of them, or those that changed since REV
#   pkg.py list                  writes list.txt, which nili 0.6 and 0.7 read
# nothing of a package is run, only `nili check` looks at it
import os, re, subprocess, sys, tempfile, tomllib

KEYS = ["about", "url", "license", "version", "commit"]
NAME = re.compile(r"[a-z][a-z0-9_]{0,39}")
URL = re.compile(r"https://[a-z0-9.-]+(/[A-Za-z0-9_.-]+)+")
VERSION = re.compile(r"v?\d+(\.\d+)*")
COMMIT = re.compile(r"[0-9a-f]{40}")
LICENSE = re.compile(r"[A-Za-z0-9.+() -]{2,80}")
TAKEN = {"std", "main", "test", "nili"}


def git(*args):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}
    return subprocess.run(["git", *args], capture_output=True, text=True, timeout=120, env=env)


def path_of(name):
    return f"packages/{name}.toml"


def names():
    return sorted(f[:-5] for f in os.listdir("packages") if f.endswith(".toml"))


# what a file says, and what is wrong with it
def read(name):
    path = path_of(name)
    try:
        with open(path, "rb") as f:
            p = tomllib.load(f)
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
        return None, [f"{path}: {e}"]
    if sorted(p) != sorted(KEYS) or not all(isinstance(v, str) for v in p.values()):
        return None, [f"{path}: it has exactly these keys, each a text: {', '.join(KEYS)}"]
    bad = []
    if not NAME.fullmatch(name) or name in TAKEN:
        bad.append(f"{name!r} can't be a name, use a-z, 0-9 and _")
    if not URL.fullmatch(p["url"]) or ".." in p["url"]:
        bad.append(f"{p['url']!r} is not a plain https url")
    about = p["about"]
    if not about or len(about) > 100 or not about.isprintable() or about != " ".join(about.split()):
        bad.append("about is one plain sentence, up to 100 characters")
    if not VERSION.fullmatch(p["version"]):
        bad.append("version is a tag like v1.0.0")
    if not COMMIT.fullmatch(p["commit"]):
        bad.append("commit is the 40 hex digits of the version's commit")
    if not LICENSE.fullmatch(p["license"]):
        bad.append("license is a short name like MIT")
    return p, [f"{path}: {b}" for b in bad]


def write(name, p):
    quoted = {k: p[k].replace("\\", "\\\\").replace('"', '\\"') for k in KEYS}
    with open(path_of(name), "w", encoding="utf-8") as f:
        f.writelines(f'{k} = "{quoted[k]}"\n' for k in KEYS)


# each version tag of a repo and its commit
def versions(url):
    out = git("ls-remote", "--tags", "--", url)
    if out.returncode != 0:
        sys.exit(f"error: cannot read {url}, is it public?")
    tags = {}
    for line in out.stdout.splitlines():
        commit, ref = line.split("\t")
        tag = ref.removeprefix("refs/tags/")
        # a tag with a message has a second line with its commit
        if VERSION.fullmatch(tag.removesuffix("^{}")) and (tag.endswith("^{}") or tag not in tags):
            tags[tag.removesuffix("^{}")] = commit
    return tags


def pick(url, wanted=None):
    tags = versions(url)
    if wanted:
        if wanted not in tags:
            sys.exit(f"error: {url} has no version {wanted}")
        return wanted, tags[wanted]
    if not tags:
        sys.exit(f"error: {url} has no version tag like v0.1.0")
    tag = max(tags, key=lambda t: [int(n) for n in t.lstrip("v").split(".")])
    return tag, tags[tag]


def fetch(p, root):
    out = git("-c", "core.symlinks=false", "clone", "-q", "--depth", "1", "--branch", p["version"], "--", p["url"], root)
    return out.stderr.strip() if out.returncode != 0 else ""


def look_at(name, p):
    with tempfile.TemporaryDirectory() as home:
        root = os.path.join(home, name)
        problem = fetch(p, root)
        if problem:
            return [f"{name}: cannot fetch {p['version']}\n{problem}"]
        commit = git("-C", root, "rev-parse", "HEAD").stdout.strip()
        if commit != p["commit"]:
            return [f"{name}: {p['version']} is commit {commit}, the file has {p['commit']}"]
        files = sorted(os.listdir(root))
        modules = [f for f in files if f.endswith(".nili")]
        problems = []
        if not modules:
            problems.append(f"{name}: no .nili file at the top of the repo")
        if not any(f.lower().startswith(("license", "copying")) for f in files):
            problems.append(f"{name}: no license file")
        env = {"PATH": os.environ["PATH"], "HOME": home, "NO_COLOR": "1"}
        needs = "nili.pkg" in files
        if "nili.toml" in files:
            with open(os.path.join(root, "nili.toml"), encoding="utf-8") as f:
                needs = "[packages]" in f.read()
        if needs:
            out = subprocess.run(["nili", "get", root], capture_output=True, text=True, timeout=300, env=env)
            if out.returncode != 0:
                problems.append(f"{name}: what it needs can't be fetched\n{out.stderr.strip()}")
        for f in modules:
            out = subprocess.run(["nili", "check", f], cwd=root, capture_output=True, text=True, timeout=120, env=env)
            if out.returncode != 0:
                problems.append(f"{name}: {f} has errors\n{(out.stdout + out.stderr).strip()}")
        if not problems:
            print(f"{name} {p['version']} is fine, {len(modules)} modules")
        return problems


def before(rev, name):
    out = git("show", f"{rev}:{path_of(name)}")
    return tomllib.loads(out.stdout) if out.returncode == 0 else None


def check(since):
    problems = []
    urls = {}
    if since and git("diff", "--quiet", since, "--", "list.txt").returncode != 0:
        problems.append("list.txt is made from packages/, leave it alone and add packages/name.toml")
    for f in os.listdir("packages"):
        if not f.endswith(".toml"):
            problems.append(f"packages/{f}: only name.toml belongs here")
    for name in names():
        p, bad = read(name)
        problems += bad
        if p and p["url"] in urls:
            problems.append(f"{path_of(name)}: {urls[p['url']]} has the same url")
        if p:
            urls[p["url"]] = name
        if bad:
            continue
        old = before(since, name) if since else None
        if old == p:
            continue
        if old and old["url"] != p["url"]:
            print(f"note: {name} moves from {old['url']} to {p['url']}, make sure its owner wants that")
        problems += look_at(name, p)
    for p in problems:
        print(f"error: {p}", file=sys.stderr)
    print(f"{len(names())} packages")
    sys.exit(1 if problems else 0)


def main():
    if not os.path.exists("list.txt"):
        sys.exit("error: run it at the top of the packages repo")
    os.makedirs("packages", exist_ok=True)
    match sys.argv[1:]:
        case ["new", url, *rest] if len(rest) < 2:
            name = rest[0] if rest else url.rstrip("/").split("/")[-1].removesuffix(".git")
            if not NAME.fullmatch(name) or name in TAKEN:
                sys.exit(f"error: {name!r} can't be a name, give another one behind the url")
            if os.path.exists(path_of(name)):
                sys.exit(f"error: {path_of(name)} is there already, pkg.py bump {name} updates it")
            version, commit = pick(url)
            write(name, {"about": "", "url": url, "license": "", "version": version, "commit": commit})
            print(f"wrote {path_of(name)}, now fill in about and license")
        case ["bump", name, *rest] if len(rest) < 2 and name in names():
            p, bad = read(name)
            if not p:
                sys.exit(f"error: {bad[0]}")
            old = p["version"]
            p["version"], p["commit"] = pick(p["url"], *rest)
            write(name, p)
            print(f"{name} {old} -> {p['version']}")
        case ["check"]:
            check(None)
        case ["check", "--since", rev]:
            check(rev)
        case ["list"]:
            with open("list.txt", "w", encoding="utf-8") as f:
                f.write("# made by pkg.py from packages/, for nili 0.6 and 0.7. don't change it by hand\n")
                for name in names():
                    p, _ = read(name)
                    f.write(f"{name} {p['url']} {p['about']}\n")
        case _:
            with open(__file__, encoding="utf-8") as f:
                sys.exit("".join(line[2:] for line in f if line.startswith("#   ")))


main()
