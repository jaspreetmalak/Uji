# Kyoto-mini frame (for the 38 mm drone-mini board)

**99 mm motor-to-motor, 2.2 inch props, 1103 motors, 2S.** About 72 g ready to fly with a 2S 450 mAh pack (estimate).

![hero](outputs/render_carbon_hero.png)
![top view](outputs/top_view_dims.png)

Renders: `outputs/render_carbon_hero.png`, `render_carbon_front.png`, `render_carbon_top.png` (2 mm carbon plate), `render_printed_hero.png` (matte black PA12 plate). All with the orange TPU canopy.

## v2 look (Dec 2, 2026)
- **One-piece plate**: tapered arms (11.5 mm at the root to 7.5 mm at the motor) blended into the body with 7 mm fillets, every outside corner rounded 1.2 mm, 0.5 mm chamfer top edge, 0.3 mm bottom.
- **Weight-saving cutouts on purpose**: a tapered slot in each arm, two teardrops front/back, a 9 mm centre hole for wires, two strap slots. Engraved nose arrow.
- **Clean motor pads**: 16 mm round pads, centre clearance hole and four radial slots for the screws.
- **Canopy is one smooth lofted shell** (1.3 mm TPU) that rises from 7 mm at the tail to 13 mm at the nose, with the camera bezel cut into the nose at 20° up-tilt, and a swept antenna fin with a U.FL lead channel at the tail. Side notches for USB and both battery leads.

## Why it looks like this
- **Board rotated 45°.** A board corner points at the nose, so each board *edge* faces a motor.
  A prop only has to clear the edge (19 mm from centre) instead of the corner (26.9 mm). That saves ~16 mm of diagonal.
  It also lines up nicely with the board: each motor pad group (M1-M4) ends up right next to its own arm.
- **Size is set by prop-to-board clearance**, not prop-to-prop. Motor radius = 19 (half board) + 27.95 (prop radius) + 2.5 clearance = 49.45 mm.
  Prop-to-prop gap is 14 mm. With 2.0 inch (50.8 mm) props instead, rerun with `PROP_D=50.8` and the frame drops to ~94 mm.
- **Battery strapped under the plate** (props spin above it, so it can't hit them). Board on 5 mm standoffs above the plate
  (room for the bottom-side parts and motor-wire joints). Lowest point on landing is the battery.
- **TPU canopy**: closed lofted shell on three posts plus the nose screw, camera bezel at the nose with 20° up-tilt,
  antenna fin at the tail. Its closest point is 2.7 mm (horizontal) from a prop tip.

## Motor / prop / battery and the ESC limit
- DRV8316R: 8 A peak output, 95 mΩ HS+LS typ (140 mΩ at 150 °C), OCP 10-21.5 A (TI datasheet SLVSF16B). No continuous rating is given, so thermals decide.
- Hover is ~18 g per motor at 72 g, which a 1103 on 2S makes at ~1 A (a similar 1103 12000KV on 2S makes 22.5 g at 1 A per Happymodel's EX1103 table).
  That's ~0.1 W per DRV8316R, cool. Full throttle on a 2S 1103 runs ~6-8 A, right at the 8 A peak, so **set Betaflight `motor_output_limit = 80`**
  to keep bursts around 5-6 A. Thrust-to-weight is still roughly 4-5 : 1 (estimate, no thrust table for the exact BETAFPV motor).
- Stay on **2S**. The board takes 3S, but a 10500 KV motor on 3S overspeeds and pulls more current than the DRV8316R likes.
- Flight time estimate: ~5 min (360 mAh usable / ~4.3 A hover incl. Wi-Fi video).

## Weight estimate
| Part | g |
|---|---|
| Board (estimate) | 9 |
| OV2640 camera + antenna | 3 |
| Motors 4 x 3.5 | 14 |
| Props | 2.3 |
| Frame, printed PA12 3 mm (mesh volume) | 7.7 (carbon 2 mm: 8.2) |
| Canopy, TPU (mesh volume) | 3.9 |
| Screws, standoffs, strap, XT30 | 5 |
| **Dry** | **~44** |
| Battery GNB 2S 450 | 28 |
| **Ready to fly** | **~72** |

## Cost
See `outputs/parts_list.csv`. Checked prices (Dec 2, 2026): motors $35.99 (4), props $6.99 (12), two batteries $19.98, frame print ~$2-3 material.
**About $65 checked + ~$15 unchecked hardware/TPU ≈ $80, plus shipping.** Nothing ordered.

## Files
- `cad/frame.py` parametric CadQuery source (all dimensions at the top). `cad/render.py` makes the pictures (Mitsuba 3 path tracer, `SPP=256 python render.py <outdir> carbon printed`).
- `outputs/frame_printed_PA12.stl/.step` 3 mm plate, print in nylon (MJF/SLS PA12 or PA-CF).
- `outputs/frame_carbon_2mm.dxf/.step` same outline, 2 mm carbon (stiffer, for a CNC service; chamfers are left to the cutter).
- `outputs/canopy_TPU.stl/.step` print in TPU 95A.
- `outputs/frame_info.json` computed sizes and volumes.

## Assembly
1. Motors on the pads, M1.4x5 screws (BETAFPV ships M1.4x3, too short for the 3 mm plate). Motor wires run along the arms to the board's bottom pads.
2. M2 nylon standoffs (5 mm) on the plate with M2x6 from below. Solder motors to the board, then sit the board on the standoffs, nose corner = the board's top-right corner (camera FPC and U.FL side).
3. Canopy on top: 3x M2x10 through the canopy posts and board into the standoffs, plus 1x M2x8 at the nose hole (no post there, the camera sits in front). Camera into the nose pocket (40 mm FPC through the slot), antenna lead up the tail fin channel.
4. Battery under the plate with a 10 mm strap through the two slots, anti-slip pad between.

## Firmware settings
- **Board yaw alignment 45°** (`align_board_yaw`), sign to confirm in the Betaflight Setup tab (the model must turn the same way as the quad).
- Motor order matches Betaflight's default Quad X if ESCn drives MOTORn: M1 rear-right, M2 front-right, M3 rear-left, M4 front-left. Confirm in the Motors tab before props go on.
- `motor_output_limit = 80`.

## Check before you print / order
1. **Motor bolt pattern.** BETAFPV only says "6.6 mm, M1.4"; the hole count isn't in the text. The pads have four radial slots that fit a 4-hole pattern on a 6.3-9.5 mm circle. If your motors have 3 holes, set `MOTOR_HOLES = 3` and rerun.
2. Camera module size: pocket is 8.9 x 8.9 mm with a 7.4 mm lens bore (common OV2640 8.5 mm board). Measure yours.
3. Motor height: props are assumed ~10-11 mm above the plate; the canopy is clear horizontally anyway.
