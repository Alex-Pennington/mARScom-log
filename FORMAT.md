# MARSCD1 disk format

The volume label is MARSCDR1. One new ISO 9660 session adds a single regular file with an eight-character basename, B plus seven decimal digits, and extension MAR. Batch numbers start at 1 and continue across discs. Each directory on a given disc includes all earlier files on that disc. An image commit stages a copy beside the original and replaces it after verification. xorriso emulates session history on an overwritable file and can update ISO metadata. Actual CD-R sessions are physically write-once.

## File layout

Each batch starts with a 512-byte ASCII header. It contains the eight bytes `MARSCD1 `, compact JSON sorted by key, space padding through offset 510 and LF at 511. The remaining data is 1–250,000 fixed 128-byte rows.

| JSON key | Value |
|---|---|
| stream | 32 lowercase hex characters identifying the original queue |
| volume, batch, first | Positive integers for disc, session file and first row, each starting at one |
| count | Number of rows |
| previous | SHA-256 of the previous complete MAR file, 64 zeros at origin |
| payload | SHA-256 of all row bytes in this file |
| check | SHA-256 of the same canonical 512-byte header built without the check key |

Digest fields are lowercase hex. The receipt digest is SHA-256 of the entire MAR file. The sequence and digest links cross volume boundaries. These checks detect accidental damage. They do not authenticate an archive. Logs are plaintext.

| Row byte offsets, inclusive | Content |
|---|---|
| 0–11 | Zero-padded decimal sequence |
| 12 | Space |
| 13–32 | UTC capture time, YYYY-MM-DDThh:mm:ssZ |
| 33 | Space |
| 34–113 | Printed row, padded on the right with spaces |
| 114 | Space |
| 115–122 | Uppercase eight-digit hexadecimal CRC32 of bytes 0–113 using zlib.crc32 |
| 123–126 | Four spaces |
| 127 | LF |

## Space model

For a nominal 80-minute disc the model uses 359,850 data sectors of 2,048 bytes each. This assumes 75 sectors per second less 150 sectors. Check the actual label and drive data. Each session debits ceil((512 + 128 × row count) / 2048) data sectors plus 300 sectors of estimated filesystem, minimum-track and padding allowance. Approximate multisession lead-in and lead-out allowances are 11,400 sectors for the first and 6,900 for subsequent sessions. A limit of 99 sessions is also applied. These are engineering assumptions. Drive-reported free space, supported modes, lead-out accounting and actual filesystem size can change results. The recorder also requires the drive to report enough writable sectors. That conservative check may stop early. It never forces 52× or overburn.

The cloud uses xorriso's file backend. Reported space for such a file reflects the cloud filesystem. Only the application's estimate models the CD. See the [xorriso manual](https://manpages.debian.org/bookworm/xorriso/xorriso.1.en.html) for media types, -close off, session loading and file emulation.

## Adaptive packet model

A .pkt file uses the same group header, row bytes and digest chain as the ISO files. Batch numbers are global across volumes. The first payload starts at sector 0. Each group is padded with NULs to the next 2,048-byte boundary and seven sectors separate groups. Only the header and unpadded payload enter the digest. A 128-byte structured row retains the 80 printable columns. This model supports variable packet lengths. It is separate from the earlier fixed-stride trial utility.

The first checkpoint charges 11,400 sectors once per disc plus its packet cost. Each packet costs seven sectors plus ceil((512 + 128 × rows) / 2048). The final gap is budgeted even though the file ends after the final payload. At 50 critical rows with no intervening traffic that gives floor((359850 − 11400) / 11) = 31,677 complete checkpoints, or 1,583,850 critical rows, by arithmetic alone. The experiment uses 50 checkpoints. Other triggers, mixed telemetry and drive limits will change these estimates.
