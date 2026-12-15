#!/usr/bin/env bash
# Download the public HUD inputs into data/raw/.
set -euo pipefail
cd "$(dirname "$0")/../data"
mkdir -p raw && cd raw
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"
B=https://www.huduser.gov/portal/datasets/mtsp
for y in 19 20 21; do curl -fsSL -A "$UA" "$B/mtsp$y/MTSP-Data.xlsx" -o "MTSP-Data-FY$y.xlsx"; done
for y in 22 23 24 25 26; do curl -fsSL -A "$UA" "$B/mtsp$y/MTSP-Data-FY$y.xlsx" -o "MTSP-Data-FY$y.xlsx"; done
curl -fsSL -A "$UA" "$B/mtsp26/MTSP-Briefing-26.pdf" -o MTSP-Briefing-26.pdf
curl -fsSL -A "$UA" https://www.huduser.gov/lihtc/lihtcpub.zip -o lihtcpub.zip
mkdir -p lihtcpub && unzip -o -q lihtcpub.zip -d lihtcpub
ls -la
