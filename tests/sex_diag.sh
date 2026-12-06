#!/usr/bin/env bash
# אבחון: איך מבדילים BAM של אישה מ-BAM של גבר לפי הקריאות ב-chrY בלבד.
# לכל קובץ: כל הקריאות, קריאות עם MAPQ>=30, ופיזור הקריאות האיכותיות לפי 1Mb לאורך Y (hg38)
for b in "$@"; do
  all=$(samtools view -c "$b"); q=$(samtools view -c -q 30 "$b")
  prof=$(samtools view -q 30 "$b" | awk '{print int($4/1000000)}' | sort -n | uniq -c | awk '{printf "%s:%s ", $2, $1}')
  echo "== $(basename $b) all=$all q30=$q frac=$(awk -v a=$all -v q=$q 'BEGIN{printf "%.3f", q/a}')"
  echo "   $prof"
done
