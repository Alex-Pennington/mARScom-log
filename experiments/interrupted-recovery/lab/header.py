import sys
from recover import *
for method in ['normal','lba']:recover(sys.argv[2],method,address)
