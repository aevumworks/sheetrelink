"""Local fictional delivery across BatchReceipt, SheetRelink and PackReceipt.

Explicit trusted sibling checkouts only. Inputs and outputs live in a temporary directory.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from sheetrelink.demo import AFTER, example, write_set

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {'before.pdf':'nonempty','after.pdf':'nonempty','reports/pairs.json':'json',
            'reports/pairs.csv':'nonempty','reports/review.pdf':'nonempty',
            'reports/receipt.json':'json','notes.txt':'nonempty'}


def invoke(args, cwd=ROOT, allowed=(0,)):
    p=subprocess.run([sys.executable,*map(str,args)],cwd=cwd,capture_output=True,text=True)
    if p.returncode not in allowed:
        raise RuntimeError(f'unexpected exit {p.returncode}: {p.stderr[-1000:]}')
    return p


def pair(action, folder):
    return invoke(['-m','examples.pair_receipt',action,folder/'before.pdf',folder/'after.pdf',folder/'reports'],allowed=(0,1)).returncode


def producer(stage, inputs, mode):
    for job in ('a','b'):
        if job=='b' and mode=='partial':
            continue
        folder=stage/job; folder.mkdir()
        for name in ('before.pdf','after.pdf'):
            source=inputs/job/name
            shutil.copyfile(source,folder/name)
        if pair('run',folder)!=0:
            raise RuntimeError('fictional producer match failed')
        (folder/'notes.txt').write_text('Fictional delivery.\n',encoding='utf-8')
        if job=='b' and mode=='stale':
            # Simulate a revision replaced before the final folder is receipted.
            shutil.copyfile(inputs/'a'/'after.pdf',folder/'after.pdf')


def contract():
    return {'version':1,'inputs':[{'id':job,'artifacts':[
        {'path':f'{job}/{name}','kind':kind} for name,kind in REQUIRED.items()]} for job in ('a','b')]}


def replay(batch, pack):
    with TemporaryDirectory(prefix='three-receipts-') as tmp:
        root=Path(tmp); inputs=root/'inputs'; (inputs/'a').mkdir(parents=True); (inputs/'b').mkdir()
        example(inputs/'a'); shutil.copyfile(inputs/'a'/'before.pdf',inputs/'b'/'before.pdf')
        reordered=list(AFTER); reordered[0],reordered[2]=reordered[2],reordered[0]
        write_set(inputs/'b'/'after.pdf',reordered,revision=True,rotations={2:-90})
        if (inputs/'a'/'after.pdf').read_bytes()==(inputs/'b'/'after.pdf').read_bytes():
            raise RuntimeError('fixtures must differ')
        c=root/'contract.json'; c.write_text(json.dumps(contract()),encoding='utf-8')
        result={}
        for mode in ('partial','stale','correct','changed_after_manifest'):
            stage=root/mode
            p=invoke([batch/'batchreceipt.py','--contract',c,'--stage',stage,'--',sys.executable,
                      '-m','examples.three_receipts_replay','--producer','{out}',inputs,
                      'correct' if mode=='changed_after_manifest' else mode],allowed=(0,1))
            receipt=json.loads(p.stdout)
            row={'producer_exit':receipt['producer_exit'],'batch_exit':p.returncode,
                 'retry_candidates':receipt['retry_candidates']}
            if p.returncode:
                # Do not present an incomplete batch as ready to deliver.
                result[mode]=row; continue
            row['pair_before_manifest']={job:pair('verify',stage/job) for job in ('a','b')}
            manifest=root/f'{mode}.json'
            invoke(['-m','packreceipt','scan',stage,'--out',manifest],cwd=pack)
            received=root/f'{mode}-received';shutil.copytree(stage,received)
            if mode=='changed_after_manifest':
                (received/'b'/'notes.txt').unlink()
            row['pack_verify_exit']=invoke(['-m','packreceipt','verify',manifest,received,'--html',root/f'{mode}.html'],cwd=pack,allowed=(0,1)).returncode
            row['pair_received']={job:pair('verify',received/job) for job in ('a','b')}
            result[mode]=row
        expected={
            'partial': {'producer_exit':0,'batch_exit':1,'retry_candidates':['b']},
            'stale': {'producer_exit':0,'batch_exit':0,'retry_candidates':[],
                'pair_before_manifest':{'a':0,'b':1},'pack_verify_exit':0,'pair_received':{'a':0,'b':1}},
            'correct': {'producer_exit':0,'batch_exit':0,'retry_candidates':[],
                'pair_before_manifest':{'a':0,'b':0},'pack_verify_exit':0,'pair_received':{'a':0,'b':0}},
            'changed_after_manifest': {'producer_exit':0,'batch_exit':0,'retry_candidates':[],
                'pair_before_manifest':{'a':0,'b':0},'pack_verify_exit':1,'pair_received':{'a':0,'b':0}},
        }
        if result!=expected:
            raise RuntimeError(f'unexpected replay: {result}')
        return result


def main():
    if len(sys.argv)==5 and sys.argv[1]=='--producer':
        producer(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4]);return
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('batchreceipt',type=Path,help='trusted source checkout')
    p.add_argument('packreceipt',type=Path,help='trusted source checkout')
    args=p.parse_args()
    print(json.dumps(replay(args.batchreceipt.resolve(),args.packreceipt.resolve()),indent=2))


if __name__=='__main__':
    main()
