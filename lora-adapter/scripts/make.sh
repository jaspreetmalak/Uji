#!/bin/sh
# Rebuild everything from design.py: placed board, routed board, zones + DRC, schematic + PDF, fab files.
set -e
HERE=$(cd "$(dirname "$0")" && pwd); K="$HERE/../kicad"; F="$HERE/../fab"
export ITER=${ITER:-90}
export ASTAR_LIB=${ASTAR_LIB:-/tmp/claude-0/libastar.so}
[ -f "$ASTAR_LIB" ] || gcc -O2 -shared -fPIC "$HERE/astar.c" -o "$ASTAR_LIB"
cd "$K"
rm -f lora_adapter*.kicad_pro lora_adapter*.kicad_prl
python3 "$HERE/build_pcb.py" lora_adapter_placed.kicad_pcb
python3 "$HERE/route.py" lora_adapter_placed.kicad_pcb lora_adapter_routed.kicad_pcb | tail -1
cp lora_adapter_placed.kicad_pro lora_adapter_routed.kicad_pro
python3 "$HERE/finish.py" lora_adapter_routed.kicad_pcb lora_adapter.kicad_pcb drc.rpt
python3 "$HERE/gen_sch.py" "$K"
kicad-cli sch export pdf -o lora_adapter_schematic.pdf lora_adapter.kicad_sch >/dev/null
rm -rf "$F"; mkdir -p "$F/gerbers"
kicad-cli pcb export gerbers --layers F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts \
  --subtract-soldermask -o "$F/gerbers/" lora_adapter.kicad_pcb >/dev/null
kicad-cli pcb export drill --format excellon --excellon-separate-th --generate-map --map-format gerberx2 -o "$F/gerbers/" lora_adapter.kicad_pcb >/dev/null
kicad-cli pcb export pos --format csv --units mm --side front -o "$F/positions_front.csv" lora_adapter.kicad_pcb >/dev/null
(cd "$F/gerbers" && zip -q ../lora_adapter_gerbers.zip *)
cd "$HERE" && python3 bom.py "$F/bom.csv" && python3 jlc_files.py "$F"
python3 "$HERE/render.py" "$K/lora_adapter.kicad_pcb" "$HERE/../docs/pcb_render.png"
