#!/usr/bin/env bash
# Hidden acceptance tests for the converters task. Usage: test.sh <work folder>. Last line: SCORE <passed>/<total>
W="$(cd "${1:?usage: test.sh <work folder>}" && pwd)" || exit 1
cd "$W" || exit 1
P=0; T=0
t() { T=$((T + 1)); if [ "$2" = "$3" ]; then P=$((P + 1)); else echo "FAIL $1: got [$2] want [$3]" >&2; fi; }
F="$(mktemp -d)"; trap 'rm -rf "$F"' EXIT
# conv <name> <input text>: run through the CLI on stdin, show output with newlines as |
conv() { printf '%s' "$2" | timeout 10 python3 convert.py "$1" 2>/dev/null | tr '\n' '|'; }
errline() { printf '%s' "$2" | timeout 10 python3 convert.py "$1" 2>&1 >/dev/null | head -1 | cut -c1-8; }
rc() { printf '%s' "$2" | timeout 10 python3 convert.py "$1" >/dev/null 2>&1; echo $?; }
lib() { timeout 10 python3 -c "import convert; $1" 2>/dev/null; }

t "csv2json"               "$(conv csv2json $'name,age\nAnn,30\n"Doe, J",4\n')" '[|  {|    "name": "Ann",|    "age": "30"|  },|  {|    "name": "Doe, J",|    "age": "4"|  }|]|'
t "csv2json header only"   "$(conv csv2json $'a,b\n')" "[]|"
t "json2csv"               "$(conv json2csv '[{"a":1,"b":"x,y"},{"b":true,"c":null,"a":2.5}]')" 'a,b,c|1,"x,y",|2.5,true,|'
t "json2csv false and missing" "$(conv json2csv '[{"a":false},{"b":"q"}]')" "a,b|false,|,q|"
t "json2csv rejects non-array" "$(errline json2csv '{"a":1}')$(rc json2csv '[1,2]')$(rc json2csv 'nope')" "convert:22"
t "tsv2csv"                "$(conv tsv2csv $'a\tb c\t"d"\n\nx,y\tz\n')" 'a,b c,"""d"""|"x,y",z|'
t "dec2hex"                "$(conv dec2hex $'255\n  16 \n\n-255\n0\n')" "ff|10|-ff|0|"
t "dec2hex rejects text"   "$(errline dec2hex $'12\nxyz\n')$(rc dec2hex $'12\nxyz\n')" "convert:2"
t "hex2dec"                "$(conv hex2dec $'ff\n0x10\n-0xFF\nA\n')" "255|16|-255|10|"
t "hex2dec rejects text"   "$(errline hex2dec 'xyz')$(rc hex2dec 'xyz')" "convert:2"
t "hex2dec empty"          "$(conv hex2dec '')" ""
t "b64enc keeps newline"   "$(conv b64enc $'hello\n')" "aGVsbG8K|"
t "b64enc utf-8"           "$(conv b64enc 'héllo')" "aMOpbGxv|"
t "b64enc long no wrap"    "$(conv b64enc "$(printf 'x%.0s' $(seq 1 100))" | tr -cd '|' | wc -c | tr -d ' ')" "1"
t "urlenc"                 "$(conv urlenc 'a b/c?d=é~_.-')" 'a%20b%2Fc%3Fd%3D%C3%A9~_.-|'
t "urlenc newline"         "$(conv urlenc $'x\n')" "x%0A|"
t "slug"                   "$(conv slug '  Hello, World!  Café Déjà-vu 2024 ')" "hello-world-cafe-deja-vu-2024|"
t "slug empty"             "$(conv slug '!!!')" "|"
t "list"                   "$(timeout 10 python3 convert.py --list 2>/dev/null | tr '\n' ' ')" "b64enc csv2json dec2hex hex2dec json2csv slug tsv2csv urlenc "
t "library dict"           "$(lib 'print(sorted(convert.CONVERTERS))')" "['b64enc', 'csv2json', 'dec2hex', 'hex2dec', 'json2csv', 'slug', 'tsv2csv', 'urlenc']"
t "library returns str"    "$(lib 'print(convert.CONVERTERS["dec2hex"]("10\n"), end="")')" "a"
t "library ValueError"     "$(lib '
try: convert.CONVERTERS["hex2dec"]("zz")
except ValueError: print("ok")')" "ok"
echo hello > "$F/in.txt"
t "reads a file argument"  "$(timeout 10 python3 convert.py b64enc "$F/in.txt" 2>/dev/null | tr '\n' '|')" "aGVsbG8K|"
t "unknown converter"      "$(errline nope 'x')$(rc nope 'x')" "convert:2"
t "missing file"           "$(timeout 10 python3 convert.py slug "$F/none" 2>&1 >/dev/null | cut -c1-8)$(timeout 10 python3 convert.py slug "$F/none" >/dev/null 2>&1; echo $?)" "convert:2"
t "no arguments"           "$(timeout 10 python3 convert.py 2>&1 >/dev/null | cut -c1-8)$(timeout 10 python3 convert.py >/dev/null 2>&1; echo $?)" "convert:2"
t "help mentions --list"   "$(h=$(timeout 10 python3 convert.py --help 2>/dev/null); case "$h" in *--list*) echo yes;; *) echo no;; esac)" "yes"
echo "SCORE $P/$T"
