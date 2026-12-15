"""Portable command dispatcher; Python runs in the locked uv environment."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
parser = argparse.ArgumentParser()
parser.add_argument('command', choices=['sources','init','build','up','bootstrap','run','verify','worker','credentials','status','down','test'])
parser.add_argument('--dataset', action='store_true', help='Run the five-material native dataset example')
parser.add_argument('--qe', action='store_true', help='Build/use the Quantum ESPRESSO runner')
parser.add_argument('--envs', action='store_true', help='Build/use the runner with pre-installed PWD conda environments')
parser.add_argument('--expanded', action='store_true', help='Run the expanded (one task per PWD function) examples')
parser.add_argument('--port', type=int, default=18080, help='Local port for init (default: 18080)')
args = parser.parse_args()


def run(command):
    print('+ ' + ' '.join(map(str, command)), flush=True)
    subprocess.run(list(map(str, command)), check=True)


def compose(*command):
    options = ['docker','compose','-f','local-stack/compose.yml']
    if args.qe:
        options += ['-f','local-stack/compose.qe.yml']
    if args.envs:
        options += ['-f','local-stack/compose.envs.yml']
    run(options + list(command))


# The SimStack server and UI are not public yet: cloned at pinned revisions, not
# submodules, so that public clones (e.g. the PMD Workflow Store) work recursively.
PRIVATE_SOURCES = {
    'simstack-server': ('https://github.com/simstack/simstack-server.git', '7d04176e13e033ef88cb629f986946b2b811f898'),
    'simstack-ui': ('https://github.com/simstack/simstack-ui.git', 'b4f6959eccc6cea2eb438283d6e2458738a6708e'),
}

if args.command == 'sources':
    # A downloaded archive (e.g. from the PMD Workflow Store) has no .git but
    # already contains the PWD submodule's files.
    if (ROOT/'.git').exists():
        run(['git','submodule','update','--init','--','python-workflow-definition'])
    elif not (ROOT/'python-workflow-definition/example_workflows').is_dir():
        sys.exit('python-workflow-definition is missing; clone with --recurse-submodules')
    for name, (url, revision) in PRIVATE_SOURCES.items():
        if not (ROOT/name/'.git').exists():
            run(['git','clone','--quiet',url,name])
        if subprocess.run(['git','-C',name,'cat-file','-e',revision+'^{commit}']).returncode:
            run(['git','-C',name,'fetch','--quiet','origin',revision])
        run(['git','-C',name,'checkout','--quiet',revision])
elif args.command == 'init':
    run([sys.executable,'local-stack/init_env.py','--port',args.port])
elif args.command == 'test':
    os.environ.setdefault('MPLCONFIGDIR', str(ROOT/'pwd-integration/.cache/matplotlib'))
    run([sys.executable,'-m','pytest','pwd-integration/tests','-q'])
else:
    env_file = ROOT/'local-stack/.env'
    if not env_file.exists():
        parser.error('Run ./scripts/demo.sh init first')
    settings = dict(line.split('=',1) for line in env_file.read_text().splitlines() if line and not line.startswith('#'))
    if args.command == 'build':
        run(['docker','build','-t','simstack-pwd-demo-server','-f','local-stack/Dockerfile.server','.'])
        run(['docker','build','-t','simstack-pwd-demo-ui','--build-arg',
             'NEXT_PUBLIC_API_BASE_URL='+settings['SIMSTACK_PUBLIC_URL']+'/api','simstack-ui'])
        if args.qe:
            run(['docker','build','-t','simstack-pwd-demo-qe','-f','local-stack/Dockerfile.qe','.'])
        if args.envs:
            run(['docker','build','-t','simstack-pwd-demo-envs','-f','local-stack/Dockerfile.pwd-envs','.'])
    elif args.command == 'up':
        compose('up','-d','--no-build','--wait')
    elif args.command == 'bootstrap':
        compose('exec','-T','server','/app/.venv/bin/python','/local/bootstrap.py')
    elif args.command == 'run':
        compose('run','--rm','--no-deps','runner','/app/.venv/bin/python','/local/run_demo.py', *(['--qe'] if args.qe else []), *(['--dataset'] if args.dataset else []), *(['--expanded'] if args.expanded else []))
    elif args.command == 'verify':
        compose('exec','-T','server','/app/.venv/bin/python','/local/verify.py', *(['--qe'] if args.qe else []), *(['--dataset'] if args.dataset else []))
        compose('run','--rm','--no-deps','runner','/app/.venv/bin/python','/local/verify_runner.py')
    elif args.command == 'worker':
        # --force-recreate: the adapter is bind-mounted, so an unchanged service
        # definition would otherwise leave the running worker (and its imported
        # modules) untouched.
        compose('--profile','worker','up','-d','--no-build','--force-recreate','worker')
    elif args.command == 'credentials':
        compose('cp','server:/var/lib/simstack/demo-login.json','local-stack/demo-login.json')
        (ROOT/'local-stack/demo-login.json').chmod(0o600)
        print('Private login saved to local-stack/demo-login.json')
    elif args.command == 'status':
        compose('--profile','worker','ps')
    elif args.command == 'down':
        compose('--profile','worker','down')
