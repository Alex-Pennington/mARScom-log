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

Use **11-inch continuous forms**, 6 lines per inch and 10 characters per
inch. Disable automatic line feed on CR and skip-over-perforation. With
the printer offline, align a fresh sheet so its first printable line is
at the print position. Use the tractor load/top-of-form control to register
that position as line 1, then put the printer online. Verify that one
manual form feed lands at the same position on the next sheet before
starting a new stream. Do not advance the paper on a software restart.

Every accepted row counts, including headings and diagnostics. Rows 1–59
end in CR LF and row 60 ends in CR FF. Send those bytes unchanged, without
an extra newline or form feed. SQLite retains the row count between runs.
A RESTART notice takes a physical row, so a restarted sample may extend
onto a third sheet. Its fixed headings label the original sample sections.
A pre-pagination database starts at row zero and requires a fresh form.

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
normalizing the two form feeds to line feeds. Normal
output streams the events without those headings. HOURLY and STATION
allow a dash for the absent peer.

A numbered event with invalid fields produces a content-free UNREADABLE
EVENT line and follows the usual pending/accepted recovery path. Bad JSON,
invalid encoding and missing, invalid or out-of-order numbers produce an
input-line diagnostic without advancing the event position. These diagnostics
may repeat on replay. A later valid number can still reveal a gap.
