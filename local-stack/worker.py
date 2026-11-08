"""Start the standard API Runner using privately provisioned local credentials."""
import json
import os
from pathlib import Path
from simstack.core.runner import runner_main
import sys
credentials = json.loads(Path('/runner-credentials/runner.json').read_text())
os.environ['SIMSTACK_SERVER_URL'] = credentials['server_url']
os.environ['SIMSTACK_RUNNER_TOKEN'] = credentials['token']
sys.argv = ['simstack_runner', '--resource', 'local', '--project-root', '/demo/pwd-integration',
            '--polling-interval', '2', '--detach', 'false', '--pull', 'false']
runner_main()
