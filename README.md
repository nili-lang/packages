# Nili packages

The packages `nili search` and `nili add` know. Each has a file here that says where it is and which version somebody looked at. The code stays in its own repo.

```
nili search json
nili add colors
```

`nili add` writes the package into your `nili.toml` and fetches it. Then `import colors.palette;` is `palette.nili` in that package.

## A package

`packages/colors.toml` is the package `colors`:

```toml
about = "Named colors and palettes for the terminal"
url = "https://github.com/someone/colors"
license = "MIT"
version = "v0.1.0"
commit = "3f2c9a1e0b7d4c5f8a6e2d1b9c0f7e4a5d3b8c61"
```

The name is what people write after `import`, in a-z, 0-9 and `_`, and starts with a letter. `about` is one plain sentence, up to 100 characters. `commit` is the commit of the version, so `nili add` notices when a tag was moved later.

What a package needs itself is in the `nili.toml` of its own repo, `nili add` fetches that too.

## Add yours

1. Put your `.nili` files at the top of a public git repo, with a license. If there is one main module, call it like the package.
2. Tag a version like `v0.1.0` and push the tag.
3. In a fork of this repo, let `pkg.py` write the file, fill in `about` and `license`, and check it. It needs Python 3.11 and `nili`:

```
python3 pkg.py new https://github.com/someone/colors
python3 pkg.py check
```

4. Open a pull request with `packages/colors.toml` in it.

## A new version

Tag it, then open a pull request with what this changes:

```
python3 pkg.py bump colors
```

## What is checked

The check fetches the version, compares its commit and runs `nili check` on every module at its top. It runs none of the code. Someone looks at every new package and version before it is listed, but nobody promises that it is safe. `nili caps main.nili` shows what your program can touch with its packages in it.

`list.txt` is made from these files for Nili 0.6 and 0.7. Those versions take the newest tag of a package, not the one listed here.

If a listed package is broken or harmful, open an issue.
