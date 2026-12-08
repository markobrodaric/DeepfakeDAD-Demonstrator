"""Optional real-model integration check; requires network on the first run."""
import argparse
import json
from datetime import datetime
from pathlib import Path
from .adapters import make_adapter
from .pipeline import analyse_video
from .settings import default_video, RESULTS, init_dirs


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--device',choices=['Auto','CPU','CUDA'],default='Auto')
    p.add_argument('--video',type=Path,default=default_video())
    args=p.parse_args()
    init_dirs()
    adapter=make_adapter('hcsi',args.device,print,lambda:False)
    result=analyse_video(args.video,adapter,'Research (32 frames)',RESULTS/(datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'_hcsi_smoke'),notify=print)
    print(json.dumps(result.summary,indent=2))
    print('Output:', result.directory)
    if result.summary['status']!='completed' or not result.summary['valid_frames']:
        raise SystemExit('Smoke test did not produce valid face scores.')

if __name__=='__main__': main()
