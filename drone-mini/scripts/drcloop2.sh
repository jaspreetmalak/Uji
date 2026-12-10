#!/bin/bash
# drcloop2.sh IN TAG ROUNDS : DRC -> rip violators -> drop orphans -> greedy reroute, repeated
cd /home/user/work
export SIZE=38 VIA_D=0.35 VIA_DRILL=0.2 MARG=0.01 HMARG=0.008
cur=$1
for i in $(seq 1 $3); do
  cp s3.kicad_pro ${cur%.kicad_pcb}.kicad_pro
  python3 drc.py $cur ${2}d$i.kicad_pcb ${2}d$i.rpt 2>&1 | grep DRC
  python3 ripdrc.py ${2}d$i.kicad_pcb ${2}d$i.rpt ${2}r$i.kicad_pcb 2>&1 | grep -v swig | tail -1
  python3 joinfix.py ${2}r$i.kicad_pcb ${2}d$i.rpt ${2}j$i.kicad_pcb 2>&1 | grep -E "^joined [0-9]|no hop"
  python3 orphans.py ${2}j$i.kicad_pcb ${2}o$i.kicad_pcb 2>&1 | grep removed
  SEED=$i timeout 1500 python3 greedy.py ${2}o$i.kicad_pcb ${2}g$i.kicad_pcb 38 2>&1 | grep -E "^round|final open|open joins"
  python3 orphans.py ${2}g$i.kicad_pcb ${2}k$i.kicad_pcb 2>&1 | grep removed
  cur=${2}k$i.kicad_pcb
  python3 opens.py $cur 2>&1 | grep -v swig | tail -1
  cp $cur /mnt/project-files/drone-mini/work36/
done
cp s3.kicad_pro ${cur%.kicad_pcb}.kicad_pro
python3 drc.py $cur ${2}final.kicad_pcb ${2}final.rpt 2>&1 | grep DRC
echo LOOPDONE
