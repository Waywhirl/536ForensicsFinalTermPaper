#!/usr/bin/env bash

#usage: bash hash_check.sh /path/to/examination V01

# compares 3 sha256 hashes:
# original examination/blind/V01.mp4
# working copy examination/work/V01/V01copy.mp4
#manifest the V01 row of examination/blind_manifest.csv

set -u
examination="${1:?give the examination folder}"
id="${2:?give the video ID, e.g. V01}"

orig="$examination/blind/$id.mp4"
copy="$examination/work/$id/${id}copy.mp4"
for f in "$orig" "$copy" "$examination/blind_manifest.csv"; do
	[ -f "$f" ] || { echo "missing: $f"; exit 1; }
done

o=$(shasum -a 256 < "$orig" | cut -d' ' -f1)
c=$(shasum -a 256 < "$copy" | cut -d' ' -f1)
m=$(grep "^$id," "$examination/blind_manifest.csv" | cut -d, -f2 | tr -d '\r')
now=$(date '+%Y-%m-%d %H:%M:%S')

if [ -n "$m" ] && [ "$o" = "$c" ] && [ "$c" = "$m" ]; then
	echo "$now $id MATCH $c" | tee -a "$examination/hash_log.txt"
else
	echo "$now $id MISMATCH original=$0 copy=$c manifest=${m:-not found}" | tee -a "$examination/hash_log.txt"
	exit 1
fi
