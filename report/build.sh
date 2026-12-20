#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

engine="${1:-tectonic}"
case "$engine" in
  tectonic)
    tectonic --keep-logs --keep-intermediates main.tex
    ;;
  pdflatex|xelatex|lualatex)
    "$engine" -interaction=nonstopmode -halt-on-error -file-line-error main.tex
    bibtex main
    "$engine" -interaction=nonstopmode -halt-on-error -file-line-error main.tex
    "$engine" -interaction=nonstopmode -halt-on-error -file-line-error main.tex
    ;;
  *)
    printf 'Usage: %s [tectonic|pdflatex|xelatex|lualatex]\n' "$0" >&2
    exit 2
    ;;
esac
printf 'Built %s/main.pdf\n' "$PWD"
