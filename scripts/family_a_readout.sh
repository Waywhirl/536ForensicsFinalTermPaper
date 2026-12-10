#!/usr/bin/env bash
#print the fields of each family A check for a single video, after running the run_family_a.sh script
#can use the output to easily read each output and category of family A information
#
# Usage:  bash a_readout.sh /path/to/examination/work V01 A_run1
#   reads work/V01/Afamily/A_run1/
set -u
work="${1:?give the work folder}"; id="${2:?give the video ID, e.g. V01}"; run="${3:?give the run name, e.g. A_run1}"
dir="$work/$id/Afamily/$run"
p="$dir/${id}_probe.json"; fr="$dir/${id}_frames.csv"; ex="$dir/${id}_exif.txt"; sig="$dir/${id}_encsig.txt"
for f in "$p" "$fr" "$ex" "$sig"; do [ -f "$f" ] || { echo "missing: $f"; exit 1; }; done
 
echo "===== $id ====="
echo
echo "--- A1  declarations and contradictions (exiftool lines mentioning software, provenance, dates or size)"
grep -i -E 'c2pa|jumbf|xmp|software|encoder|handler|compressor|creat|modif|date|width|height|crop|aspect' "$ex" || echo "(no matching lines)"
echo "    full tag list: $ex"
echo
echo "--- A2  re-encoding signature"
echo "    bitstream signature (empty = none found):"
cut -c1-400 "$sig"
echo "    container / stream writer tags:"
grep -E '"(encoder|handler_name)"' "$p" || echo "    (none)"
echo
echo "--- A3  frame count, rate and duration (format duration is the second \"duration\" line)"
grep -E '"(nb_frames|r_frame_rate|avg_frame_rate|duration|time_base)"' "$p"
echo "    frames actually listed in frames.csv: $(wc -l < "$fr" | tr -d ' ')"
echo
fps=$(grep -m1 '"avg_frame_rate"' "$p" | sed -E 's/.*"([0-9]+)\/([0-9]+)".*/\1 \2/' | awk '$2>0{print $1/$2}')
echo "--- A4  timestamps and trim traces (avg frame rate used: ${fps:-unknown})"
grep -E '"start_time"' "$p"
if [ -n "${fps:-}" ]; then
  out=$(awk -F, -v fps="$fps" 'NR>1{d=$2-p; if (d<0.5/fps || d>1.5/fps) printf "    frame %d: previous %s, this %s, gap %.6f s (expected %.6f)\n", NR-1, p, $2, d, 1/fps} {p=$2}' "$fr")
  echo "${out:-    no gap outside 0.5 to 1.5 frame intervals, no repeats, nothing backward}"
fi
echo
echo "--- A5  double-encoding footprint (P-frames at least 2x the median P-frame size)"
med=$(awk -F, '$4=="P" && $3!=""{print $3}' "$fr" | sort -n | awk '{a[NR]=$1} END{if(NR) print (NR%2)?a[(NR+1)/2]:(a[NR/2]+a[NR/2+1])/2}')
if [ -z "$med" ]; then
  echo "    no P-frame sizes in frames.csv (pkt_size blank?); use ${id}_packets.csv"
else
  echo "    median P-frame size: $med bytes"
  big=$(awk -F, -v m="$med" '$4=="P" && $3>=2*m {printf "    frame %d  size %d\n", NR-1, $3}' "$fr")
  echo "${big:-    no P-frame reaches 2x the median}"
  echo "    keyframes (I) at frame: $(awk -F, '$1==1{printf "%d ", NR-1}' "$fr")"
fi
