# Member paper log simulator

Run from the repository root with Python 3 on Linux. Use a fresh, private
directory for each synthetic stream. Only the regular file named paper.txt
stands in for a printer. No station API, print queue or device is required.

```sh
python3 -m unittest -v paper.test_member
demo=$(mktemp -d)
python3 paper/member.py --sample paper/day.jsonl "$demo" &
logger=$!
sleep 3  # simulated printer is offline
touch "$demo/paper.txt"
wait "$logger"
cat -v "$demo/paper.txt"
```

Expect 116 events and four heading lines. The two ^M^L endings replace
^M plus newline on rows 60 and 120. Omit --sample for normal event output.
Rename paper.txt away and back to simulate another outage during a run.

## Forms and restart

Set the KX-P1695 to **Epson mode**, 10 characters per inch, with automatic
LF on CR disabled. Load 11-inch continuous forms. Use the load or form
control to set the first printable line at the print position. Turning the
platen knob loses the printer's line count. Leave the paper in place on a
software restart. If output is too light, check the ribbon first, then the
head gap lever. Steps 1 and 2 are for thin paper.

The first adapter call for a new stream sends eight binary bytes, with no
line ending. Forward the NUL unchanged. This call does not count as a row.

| Epson bytes (hex) | Setting | KX-P1695 manual |
| --- | --- | --- |
| 1B 32 | 6 lines per inch | 6-25 |
| 1B 43 00 0B | 11-inch form, current position becomes top of form | 6-29 |
| 1B 4F | Skip over perforation off | 6-34 |

The program leaves font, pitch and print quality alone. SQLite records
setup acceptance before any row. An interruption before that checkpoint
can repeat the setup while the paper is stationary. Inspect any partial
write before restarting. Existing log databases skip setup to preserve
their top of form. After a printer reset, restore settings and position
manually before continuing an existing stream.

Every accepted row counts, including headings and diagnostics. Rows 1–59
end in CR LF and row 60 ends in CR FF. Send those bytes unchanged, without
an extra newline or form feed. SQLite retains the row count between runs.
A RESTART notice takes a physical row, so a restarted sample may extend
onto a third sheet. Its fixed headings label the original sample sections.
A pre-pagination database starts at row zero and requires a fresh form.

## Three-sheet alignment check

Generate a binary test file in its own fresh directory.

```sh
forms=$(mktemp -d)
touch "$forms/paper.txt"
python3 paper/member.py --alignment "$forms"
cat -v "$forms/paper.txt"
```

An adapter can call `run(ALIGNMENT, state, accept, ready=ready)` with
`ALIGNMENT` from paper.member. This uses the log's setup, readiness checks
and row endings. Each sheet has two labels with the sheet and line numbers.
Lines 2–59 are blank. Compare each first label's distance from the top
perforation and each last label's distance from the bottom perforation.
The final feed advances to the next top of form. Use a fresh state for
each check. Alignment and log states cannot be interchanged.

## Offline recovery

For a printer adapter, call `run(source, state, accept, ready=ready)`.
Return False from ready() for cover open, offline or paper out. The logger
polls once per second, retaining the current line. If readiness changes
after the check, accept(data) may raise paper.member.PrinterOffline **only
when zero bytes were accepted**. Other exceptions stop the run. The file
simulator maps a missing paper.txt to this safe retry. Restore the same file
to continue. The adapter must enforce a single writer like simulate() does.

The source must retain events during the wait. The logger pauses reading
and drains the remaining input in order when ready. The CLI reads through
EOF once. It does not subscribe to a live station feed. Rerun with the same
stream and state for events added after EOF.

Use increasing positive event numbers starting at 1, up to eight digits.
A missing number means unavailable history. Never reuse the directory
for a renumbered or edited stream. See example.jsonl for the synthetic
fields and member.py for permitted codes. The station is the peer.
Bodies and unknown fields are ignored. Marker times use current UTC.
Input event times come from the file.

Each line is printable ASCII up to 80 columns plus its two-byte ending. The simulator
commits the pending formatted event to SQLite before writing and syncing
one line. Only then does it advance the accepted position. On failure,
restore the file and rerun. An uncertain event is flagged and repeated,
even if it has fallen out of the input. Diagnostic markers can repeat.
A partial physical line cannot be repaired by replay. Acceptance never
proves printing. After a printer reset or
uncertain write, check the actual paper against the saved row count and
realign to the next expected row before resuming. The program cannot
detect paper movement or lost printer buffers.

This is a synthetic exercise only. Station replay semantics await
[mARScom-contracts #30](https://github.com/Alex-Pennington/mARScom-contracts/issues/30).

## Sample comparison and unreadable records

The day.jsonl fixture contains the 116 synthetic events from the chosen
member day. The sample_pages test adapter adds the four fixed heading
lines for comparison with samples/mARScom-member-day.txt after
removing the setup bytes and normalizing the two form feeds to line feeds. Normal
output streams the events without those headings. HOURLY and STATION
allow a dash for the absent peer.

A numbered event with invalid fields produces a content-free UNREADABLE
EVENT line and follows the usual pending/accepted recovery path. Bad JSON,
invalid encoding and missing, invalid or out-of-order numbers produce an
input-line diagnostic without advancing the event position. These diagnostics
may repeat on replay. A later valid number can still reveal a gap.
