# Token-cost playbook

Measured, not assumed — from `plugin/scripts/token_report.py` run against the
real main session transcript (2,366 assistant turns) plus the three large
real subagent transcripts (209, 133, and 35 turns). Numbers below are the
report's totals; re-run the script to refresh them as the project grows.

## Measured facts

1. **Cache-read (context replay) dwarfs everything else.** Combined across
   all four transcripts: 1,133,942,328 cache-read tokens vs. 87,414 fresh
   input, 19,721,816 cache-creation, and 3,449,037 output tokens. Cache-read
   is billed far cheaper per-token than fresh input, but its sheer volume —
   ~13,000x the fresh-input volume — makes context size the dominant lever,
   not any individual tool call. **This is the single most expensive
   activity category**: re-transmitting accumulated conversation on every
   turn, not the work itself.
2. **Resume replays the whole transcript; fresh doesn't.** A fix-cycle on a
   resumed agent cost 229k tokens for 23 tool calls (~10k/call); a fresh
   agent executing a bigger plan cost 215k tokens for 111 calls (~2k/call) —
   a ~5x per-call cost gap. Confirmed by the growth-rate data below: the
   three subagent transcripts (short, self-contained runs) show late/early
   per-turn context ratios of 3.1x–3.64x over just tens of turns, while the
   long main session — already carrying a huge base context — grows a more
   moderate 1.38x per turn, because it started high. Growth compounds fast
   early; resuming a long transcript buys back into the compounded amount.
3. **Read is the top tool-attributable cost, driven by images.** Combined
   per-tool ranking (est. tokens = result-text/4 + image vision-tokens):
   Read ~367k (261k text + 105,649 vision) > Bash ~122k > ExitPlanMode ~10k
   > Edit ~9k > Write ~5k > everything else under 3k. Every image
   tool_result in the dataset (90 of them) was attributed to a Read call —
   i.e. all measured vision cost came from viewing rendered PNGs, not from
   any other tool.
4. **Montage (4-view-in-one) measured at ~2.56x cheaper, not the
   hypothesized ~4x**, because the composite is deliberately downscaled to
   ~1000x750 rather than packing four full 800x600 tiles losslessly (see
   below). Still a real, worthwhile reduction.

## Rules that follow

- **Prefer fresh agents with self-contained briefs over resuming long
  transcripts.** (Measured: §2 above.) If a task can be described in a
  paragraph, hand it to a fresh agent instead of waking a long-lived one.
- **Numeric checks before any image read.** `verify.sh` and the MCP
  geometry checks (`thin_section_check`, `keepout_plane_check`,
  `drop_fit_check`, etc.) answer precise questions for free; a render only
  answers "does this look sane." Reach for the render second. (Reasoned,
  reinforced by §3 — Read/image cost is the top attributable line item, so
  avoiding unnecessary reads is the highest-leverage single habit.)
- **Use `montage_views.sh` for routine visual review** instead of reading
  four separate `render_views.sh` PNGs: one 2x2 grid at ~1000x750 measured
  ~2.56x cheaper in vision tokens and preserved iso sanity, rail nub
  count/spacing, and slab profile. It did NOT reliably let cross-tile
  pixel comparison (e.g. "is this hole clear of that rail") — but that
  limitation is inherent to the 4-view protocol itself (each view is
  independently auto-scaled by OpenSCAD), not montage-specific, and is
  better answered from the model's own echoed coordinates anyway (see
  next rule). (Measured: §4, Item 3 experiment below.)
- **Derive coordinates from echoes instead of re-rendering.** OpenSCAD
  `echo()` statements already print exact numeric feature positions (rail
  x-offsets, hole centers, wall thickness) as plain text at render time —
  reading that text is orders of magnitude cheaper than inferring the same
  numbers from pixels, and it's exact instead of estimated. (Reasoned.)
- **Keep tool outputs compact.** Bash is the #2 attributable cost (~122k
  est. tokens combined) almost entirely from result text, not images —
  prefer `--quiet`/summary flags, redirect verbose tool logs (e.g.
  OpenSCAD's CGAL cache chatter) away from stdout, and avoid `cat`-ing
  whole files when `grep`/`Read` with a line range will do. (Measured:
  §3, general practice.)

## Montage experiment (Item 3) — verdict

**Adopt `montage_views.sh` at 1000x750** for routine 4-view visual sanity
checks. Tested on `examples/05-under-shelf-jar-rack/under_shelf_jar_rack.scad`:
at 1008x758 actual output, the iso view, top-down rail-nub count/spacing
(4 nubs, including the close center pair, were distinguishable), and the
side-view slab profile were all legible. Hole-placement-relative-to-rails
was only marginally checkable by eye (tiles are independently auto-scaled,
so pixel positions don't line up across quadrants) — this is a protocol
limitation shared with the non-montage 4-view approach, and is better
answered by reading the model's own `echo()`'d hole/rail coordinates than
by either image approach. If a model has finer features than this rack's
simple nubs/holes, bump to 1200x900 or 1400x1050.

Measured cost: four separate 800x600 renders = 4 x (480,000px / 750) =
2,560 est. vision tokens. One 1008x758 montage = 764,064px / 750 = ~1,019
est. vision tokens. **Measured ratio: ~2.56x cheaper**, short of the ~4x
hypothesis because the montage isn't a lossless quarter-tiling — it's
deliberately downscaled per tile, which is exactly what keeps it legible.
