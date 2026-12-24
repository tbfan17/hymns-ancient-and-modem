# Hymns Ancient and Modem

A Christmas carol in which every line was already in the Unix manual.

**[Sing it here](https://tbfan17.github.io/hymns-ancient-and-modem/)**

> We want our tree to look like this: *git-rebase(1)*<br>
> Question: so what's a tree? *HTML::Tree::AboutTrees(3pm)*<br>
> That's probably not what you want. *DBI(3pm)*<br>
> Which would you rather see: *Test::More(3pm)*

The programs in `src/` read all the manual pages on a Mac, use its dictionary to find the lines that scan
as a hymn, and set 24 of them, chosen by hand, to Winchester Old (1592) in new four-part harmony.

## Two versions

- **The web page** (`docs/`) has a synthetic choir that sings only the vowels.
- **The full version** is sung, words and all, by the Mac's own voices. Apple's licence allows those for
  personal, non-commercial use but not for publishing, so the recordings aren't here. To make them on your own Mac:

  ```sh
  src/build.sh
  ```

  It takes a couple of minutes, needs Xcode's command line tools and Python 3 with NumPy, and leaves `index.html` in this folder.
  The lines come from the manual pages that macOS, Xcode and Perl install, so a different macOS version may lack some of them.

Words by the authors of the pages cited. Found, harmonised and programmed by Claude, Christmas Eve 2026.
