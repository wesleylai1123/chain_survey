"""Compatibility launcher; Research Platform owns the single website implementation."""
import os
from pathlib import Path
import subprocess
import sys


def find_platform():
    explicit=os.environ.get('RESEARCH_PLATFORM_ROOT')
    if explicit:
        root=Path(explicit).expanduser().resolve()
        if not (root/'scripts/run_platform.py').is_file():
            raise FileNotFoundError('RESEARCH_PLATFORM_ROOT does not contain scripts/run_platform.py')
        return root
    root=Path(__file__).resolve().parents[1]
    for parent in [root,*root.parents]:
        for candidate in (parent,parent/'research-platform',parent/'.worktrees/research-platform'):
            if (candidate/'components.lock.json').is_file() and (candidate/'scripts/run_platform.py').is_file():
                return candidate.resolve()
    raise FileNotFoundError('Install Research Platform alongside Fundamental Research, or set RESEARCH_PLATFORM_ROOT. https://github.com/wesleylai1123/research-platform')


def launch_research_web(argv=None):
    try:
        root=find_platform()
    except FileNotFoundError as error:
        print(str(error),file=sys.stderr)
        raise SystemExit(2) from error
    arguments=list(sys.argv[1:] if argv is None else argv)
    arguments=[item for item in arguments if item != '--web']
    if not any(item=='--catalog-file' or item.startswith('--catalog-file=') for item in arguments) and not os.environ.get('RESEARCH_PLATFORM_CATALOG') and not os.environ.get('CHAIN_SURVEY_CATALOG'):
        try:
            legacy=Path.home()/'.chain-survey/catalog.sqlite3'
        except RuntimeError:
            legacy=None
        if legacy is not None and legacy.is_file():arguments.extend(['--catalog-file',str(legacy)])
    raise SystemExit(subprocess.call([sys.executable,str(root/'scripts/run_platform.py'),*arguments],cwd=root))


if __name__=='__main__':launch_research_web()
