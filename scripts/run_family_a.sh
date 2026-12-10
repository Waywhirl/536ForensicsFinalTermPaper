#!/usr/bin/env bash
# Family A is run on the working copies of the videos
# (work/Vxx/Vxxcopy.mp4)
#
# The result of this script will have 6 files written into the 
# results folder for every working copy.
# Vxx_probe.json container + stream fields (ffprobe -show_format -show_streams)
# Vxx_frames.csv one line per frame, columns: key_frame(1/0), pts_time, pkt_size(bytes), pict_type(I/P/B)
#    (ffprobe fixes the column order, trailing comma on some rows is fine)
# Vxx_packets.csv one line per packet (decode order): pts_time, size(bytes, flags (K=keyframe)
#    backup for frame sizes if pkt_size is blank in ffprobe
# Vxx_encsig.txt software-encoder signature strings found inside the bitstream
#   (x264/ x265 write their version and full settings into the video data)
# Vxx_exif.txt all metadata tags with their group (exiftool -a -G1 -s -ee)
# Vxx_sha256.txt file hash (shasum -a 256)
# exiftool [System] lines (file dates, folder) are dropped: they change
#between runs and would make the rerun diff fail without a real forensic reason
#plus tool_versions.txt with the ffprobe and exiftool versions.
#
#rerun into a second folder (e.g. a_run2) and compare with first run
set -euo pipefail
work="$1"; run="$2"
versions="$(ffprobe -version | head -1; echo "exiftool $(exiftool -ver)")"
for f in "$work"/V*/V*copy.*; do
  [ -f "$f" ] || { echo "no working copies found under $work"; exit 1; }
  id="$(basename "$(dirname "$f")")"
  out="$(dirname "$f")/Afamily/$run"
  mkdir -p "$out"
  echo "$versions" > "$out/tool_versions.txt"
  ffprobe -v error -show_format -show_streams -of json "$f" > "$out/${id}_probe.json"
  ffprobe -v error -select_streams v:0 \
    -show_entries frame=pts_time,pict_type,key_frame,pkt_size -of csv=p=0 "$f" > "$out/${id}_frames.csv"
  ffprobe -v error -select_streams v:0 \
    -show_entries packet=pts_time,size,flags -of csv=p=0 "$f" > "$out/${id}_packets.csv"
  { LC_ALL=C grep -a -o -E '(x264 - core|x265 \(build)[[:print:]]*' "$f" || true; } | cut -c1-1000 > "$out/${id}_encsig.txt"
  exiftool -a -G1 -s -ee "$f" | grep -v -E '^\[System\]' > "$out/${id}_exif.txt"
  ( cd "$(dirname "$f")" && shasum -a 256 "$(basename "$f")" ) > "$out/${id}_sha256.txt"
  echo "done $id"
done
