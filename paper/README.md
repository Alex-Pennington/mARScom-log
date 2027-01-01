# Member paper log simulator

Run from the repository root with Python 3 on Linux. Use a fresh, private
directory for each synthetic stream. Only the regular file named paper.txt
stands in for a printer. No station API, print queue or device is required.

```sh
python3 -m unittest -v paper.test_member
demo=$(mktemp -d)
touch "$demo/paper.txt"
head -1 paper/example.jsonl > "$demo/first.jsonl"
python3 paper/member.py "$demo/first.jsonl" "$demo"
mv "$demo/paper.txt" "$demo/offline"
python3 paper/member.py paper/example.jsonl "$demo"  # expected exit 1
mv "$demo/offline" "$demo/paper.txt"
python3 paper/member.py paper/example.jsonl "$demo"
cat "$demo/paper.txt"
```

Expect one RX line, a RESTART, LINK ACK and QSL, a GAP for 4 through 5,
then FAILED and EXPIRED. In this demo the outage blocks the restart
marker. The tests also remove the file between events and interrupt
a write after acceptance to exercise POSSIBLE DUPLICATE.

Use increasing positive event numbers starting at 1, up to eight digits.
A missing number means unavailable history. Never reuse the directory
for a renumbered or edited stream. See example.jsonl for the synthetic
fields and member.py for permitted codes. The station is the peer.
Bodies and unknown fields are ignored. Marker times use current UTC.
Input event times come from the file.

Each line is printable ASCII up to 80 columns plus CRLF. The simulator
commits the pending formatted event to SQLite before writing and syncing
one line. Only then does it advance the accepted position. On failure,
restore the file and rerun. An uncertain event is flagged and repeated,
even if it has fallen out of the input. Diagnostic markers can repeat.
A partial physical line cannot be repaired by replay. Acceptance never
proves printing. Set top of form by hand after a real printer restart.

This is a synthetic exercise only. Station replay semantics await
[mARScom-contracts #30](https://github.com/Alex-Pennington/mARScom-contracts/issues/30).

## Sample comparison and unreadable records

The day.jsonl fixture contains the 116 synthetic events from the chosen
member day. The sample_pages test adapter adds the four fixed heading
lines for byte comparison with samples/mARScom-member-day.txt. Normal
output streams the events without those headings. HOURLY and STATION
allow a dash for the absent peer.

A numbered event with invalid fields produces a content-free UNREADABLE
EVENT line and follows the usual pending/accepted recovery path. Bad JSON,
invalid encoding and missing, invalid or out-of-order numbers produce an
input-line diagnostic without advancing the event position. These diagnostics
may repeat on replay. A later valid number can still reveal a gap.
