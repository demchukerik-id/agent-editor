# converters

Write `convert.py` in this folder: eight small, independent text converters behind one command-line interface. Python 3, standard library only.

## Library

`convert.CONVERTERS` is a dict that maps each converter name to a function. Each function takes the input text (a `str`) and returns the output text (a `str`). A function raises `ValueError` for input it cannot convert.

The eight converters, with their exact behaviour:

| Name | Input | Output |
|---|---|---|
| `csv2json` | CSV text with a header row | `json.dumps(list_of_row_dicts, indent=2)` plus `"\n"`. Keys in header order, all values strings. Header only: `"[]\n"`. Quoted CSV fields work as in the `csv` module. |
| `json2csv` | a JSON array of flat objects | CSV with `"\n"` line endings. The header is every key in first-seen order across all objects. A missing key gives an empty field. `None` becomes empty, `True` and `False` become `true` and `false`, every other value is `str(value)`. Anything that is not an array of objects raises `ValueError`. |
| `tsv2csv` | tab-separated lines (no quoting in the input) | CSV with `"\n"` line endings, fields quoted only when needed (the `csv` module's minimal quoting). Blank input lines are skipped. |
| `dec2hex` | one integer per line (blank lines skipped, surrounding spaces ignored) | one lowercase hex number per line, no prefix, a leading `-` for negatives (`255` gives `ff`, `-255` gives `-ff`, `0` gives `0`). A line that is not an integer raises `ValueError`. |
| `hex2dec` | one hex number per line, with or without a `0x` prefix, any case, optional leading `-` | one decimal number per line. Not a hex number: `ValueError`. |
| `b64enc` | any text (taken exactly as given, including a trailing newline) | its UTF-8 bytes in standard base64 on one line, plus `"\n"`. |
| `urlenc` | any text (taken exactly as given) | percent-encoded UTF-8: only `A-Z a-z 0-9 - _ . ~` stay, every other byte becomes `%XX` in uppercase hex (a space is `%20`), plus `"\n"` at the end. |
| `slug` | any text | lowercase ASCII slug: accents are stripped (`é` becomes `e`), every run of characters other than `a-z0-9` becomes one `-`, no leading or trailing `-`, plus `"\n"`. Text without any letters or digits gives just `"\n"`. |

Line-oriented converters (`dec2hex`, `hex2dec`) end their output with `"\n"` after the last line; empty input gives empty output.

## Command line

`python3 convert.py <name> [file]` reads the file, or standard input when no file is given, applies the converter and writes the result to standard output without adding anything.
- `python3 convert.py --list` prints the eight names, sorted, one per line.
- `--help` or `-h` prints a usage text that mentions `--list` and exits 0.
- An unknown converter name, an unreadable file, or a `ValueError` from the converter: one line to standard error starting with `convert:`, nothing to standard output, exit status 2. No arguments: the same, exit status 2.
