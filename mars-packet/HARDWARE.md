# GU90N packet-mode acceptance procedure

## 1. Read-only survey

When the Dell is available, insert a spare blank Memorex CD-R. Close other disc software. Check the device path rather than assuming the writer is sr0.

```sh
lsblk -d -o NAME,MODEL,REV,TYPE
python3 bench.py survey /dev/sr0
```

Replace /dev/sr0 throughout with the correct optical device. Survey requests configuration, disc information, write parameters and invisible track information. It does not issue MODE SELECT, WRITE or CLOSE. Save the complete output, including any sense codes. Stop here for the first review.

* Look for GU90N, current profile 9 (CD-R), disc state 0 (blank), erasable false and a valid next writable address of 0.
* Incremental feature 0x0021 and a link size of 7 are useful clues. Firmware can omit these. The present write page describes the selected settings only. A default of track-at-once is inconclusive.
* A positive survey does not establish an accepted write size, persistence or recovery. Check the physical label and capacity. Do not use a disc holding any wanted data.

## 2. Optional controlled write, separate maintenance window

**This consumes a blank disc permanently and deliberately leaves a raw, unfinished track.** Use one expendable CD-R for the packet test only. Do not use the multisession test disc. This path was tested against simulated commands only. Use stable power and an idle host. Avoid automounting, simultaneous access and media swaps. Do not interrupt a recording command. If access is denied, review the local drive permissions. The prototype issues no reset, blank, format, erase or forced retry.

```sh
python3 bench.py trial /dev/sr0 --burn-blank-gu90n-cdr --receipts trial.jsonl
```

The trial has a GU90N model check, requires a blank write-once CD-R and refuses an existing receipt path. By default it makes two synthetic single-line writes five seconds apart. The optional count ranges from 2 to 64. Width defaults to one sector. A different width needs a fresh blank disc for another trial.

1. Read the write parameters page 05h and request variable packet mode, FP clear, incremental data track, 2,048-byte Mode 1 blocks. Read the page again and stop if the required settings did not take effect.
2. Query READ TRACK INFORMATION for the next writable address. Write one payload there with WRITE(10). Request blocking SYNCHRONIZE CACHE.
3. Query track 1 again. Require a valid variable packet track and the predicted address increment. For one-sector writes the hypothesis is 0 → 8 → 16. An unexpected step stops the trial. The code never guesses a retry address.
4. READ(10) the payload and compare every byte. Record a receipt only after a matching readback. A failed command may already have consumed space. Absence of a receipt does not mean nothing was burned.
5. No CLOSE TRACK or CLOSE SESSION is sent. The prototype does not implement finalization or physical append after restart. A tiny open track may be below minimum closing length. Firmware may update disc metadata on eject.

## 3. Check recovery

With two successful receipts, copy trial.jsonl to the test reader host independently. Obtain the final digest and compare both payloads.

```sh
TIP=$(python3 -c 'import json;print(json.loads(open("trial.jsonl").readlines()[-1])["digest"])')
python3 bench.py read /dev/sr0 --count 2 --tip "$TIP" > readback.txt
```

Expect lines containing MARSCOM BENCH 0001 and 0002, each padded to 80 columns. For non-default trials use the same width and count. To examine just the first packet, use count 1 and the first receipt digest. The read command does not require a GU90N and sends only READ(10) to the selected optical drive.

| Test | Evidence to keep |
|---|---|
| Immediate same-drive read | Receipt addresses, elapsed times, comparison result |
| Eject and reload | Both lines and final digest, any firmware behavior |
| Different CD writer | Model, firmware, both lines and digest with no original host database |
| DU90N read-only drive | Record whether it exposes the unfinished track at all |
| Long idle interval | Repeat on fresh media with --pause 120 and compare the second write latency |

A drive can return cached data. Eject can change metadata. Neither result demonstrates survival of an abrupt outage. The decisive test requires an expendable, independently powered bench configuration and loss of recorder power without orderly ejection. Keep an independent record of earlier confirmed packets. Never cut power to the operational Dell. If a different writer cannot recover all earlier confirmed rows after sudden loss, reject this setup for disaster recovery. A DVD-ROM-only reader may need a closed session even if a writer can recover an open one. If DU90N recovery is mandatory, its failure also rules out this unfinished-track arrangement.

The experiment does not qualify equipment against EMP exposure.
