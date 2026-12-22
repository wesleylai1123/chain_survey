"""Single-operation JSON data worker; product state is owned by Research Platform."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from core.research_data_api import execute

MAX_INPUT=24*1024*1024


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stdio',action='store_true')
    parser.add_argument('--request',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args(argv)
    if args.stdio and (args.request or args.output):parser.error('choose stdio or request/output')
    if not args.stdio and not(args.request and args.output):parser.error('request and output are required')
    if args.output:
        if args.request.resolve()==args.output.resolve():parser.error('output must differ from input')
        args.output.unlink(missing_ok=True)
    try:
        if args.stdio:
            raw=sys.stdin.buffer.read(MAX_INPUT+1)
        else:
            if args.request.stat().st_size>MAX_INPUT:raise ValueError('資料請求超過24MiB')
            raw=args.request.read_bytes()
        if len(raw)>MAX_INPUT:raise ValueError('資料請求超過24MiB')
        request=json.loads(raw.decode('utf-8-sig'))
        response=execute(request)
        content=(json.dumps(response,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n').encode('utf-8')
        if args.stdio:
            sys.stdout.buffer.write(content)
        else:
            args.output.parent.mkdir(parents=True,exist_ok=True)
            staged=None
            try:
                with tempfile.NamedTemporaryFile(dir=args.output.parent,prefix='.data-',suffix='.tmp',delete=False) as file:
                    file.write(content);staged=Path(file.name)
                os.replace(staged,args.output)
            finally:
                if staged:staged.unlink(missing_ok=True)
        return 0
    except (ValueError,TypeError,KeyError,OSError) as error:
        print('Research data request failed: '+str(error),file=sys.stderr)
        return 2


if __name__=='__main__':raise SystemExit(main())
