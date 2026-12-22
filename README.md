# Nili packages

The list `nili search` and `nili add` read. It only says where each package is, the code stays in its own repo.

```
nili search json
nili add colors
```

`nili add` writes the newest version into your `nili.pkg` and fetches it. Then `import colors.palette;` is `palette.nili` in that package. These two commands come with Nili 0.6.0. Before that, write the line into `nili.pkg` yourself and run `nili get`.

## Add yours

1. Put your `.nili` files at the top of a public git repo, with a license.
2. Tag a version like `v0.1.0` and push the tag.
3. Add a line to [list.txt](list.txt), where the alphabet wants it, and open a pull request:

```
colors https://github.com/someone/colors Named colors and palettes for the terminal
```

The name is in a-z, 0-9 and `_`, starts with a letter, and is what people write after `import`. The description is one plain sentence, up to 100 characters.

A check looks at the line, fetches your newest version and runs `nili check` on every module at its top. It runs none of your code. New versions need no pull request, tag them and `nili add` finds them.

Someone looks at every new package before it is listed, but nobody promises that it is safe. `nili caps main.nili` shows what your program can touch with its packages in it.

If a listed package is broken or harmful, open an issue.
