from build import *
for p in ['general','aggregate']:
 d=L/p
 start,size=map(int,re.search(r"File data lba: *0 *, *(\d+) *, *\d+ *, *(\d+)",(d/'clean/extents').read_text()).groups())
 with (d/'clean/case.iso').open('rb') as f:
  f.seek(start*2048); original=f.read(size)
 with (d/'payload/case.iso').open('rb') as f:
  f.seek(start*2048); actual=f.read(size)
 count=int((d/'payload/trace').read_text().split()[-1])
 first=int((d/'payload/trace').read_text().split()[3])
 n=first+count-start*2048
 assert 0<n<size and actual[:n]==original[:n] and actual!=original
 print(f"{p.title()} clean week 26 compressed data starts at LBA {start:,}. A separate payload cut matched the first {n:,} of {size:,} compressed bytes ({n/size:.2%}) through the last completed write. The rest of the compressed file did not match.")
