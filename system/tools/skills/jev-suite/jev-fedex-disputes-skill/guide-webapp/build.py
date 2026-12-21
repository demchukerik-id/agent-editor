#!/usr/bin/env python3
"""Rebuild Index.html from src/: base.css (the Composio Access guide's design system),
extra.css (this page's components), body.html, script.html. Then push with
clasp --user erik push --force && clasp --user erik create-deployment -i <deployment id>."""
import os
D = os.path.dirname(os.path.abspath(__file__)); r = lambda f: open(os.path.join(D, "src", f)).read()
html = ('<!doctype html>\n<html lang="en" data-theme="light">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n<title>FedEx Dispute Bot</title>\n'
        f"<style>{r('base.css')}\n{r('extra.css')}</style>\n</head>\n<body>\n{r('body.html')}\n{r('script.html')}\n</body>\n</html>\n")
open(os.path.join(D, "Index.html"), "w").write(html); print(f"Index.html {len(html)} bytes")
