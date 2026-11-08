"""Start the standard API Runner using privately provisioned local credentials."""
import json
import os
from pathlib import Path
from simstack.core.runner import runner_main
from simstack.runner_api.repository import HTTPRepository

# Workaround for a SimStack Core race (report upstream): every poll, the API
# Runner "recovers" all claim receipts on disk. A nested child created by an
# inline claim has such a receipt until its own run_node process starts
# (~0.3 s). A poll landing in that window runs the child a second time, and
# the parent then fails with HTTP 409 "Task write requires its current
# execution". Expanded PWD workflows create many children, so they hit it
# reliably. Keep crash recovery at worker start; skip it on later polls.
_recover_claims = HTTPRepository.recover_claims
_recovered_once = False


async def recover_claims_at_startup_only(self):
    global _recovered_once
    if _recovered_once:
        return []
    _recovered_once = True
    return await _recover_claims(self)


HTTPRepository.recover_claims = recover_claims_at_startup_only
import sys
credentials = json.loads(Path('/runner-credentials/runner.json').read_text())
os.environ['SIMSTACK_SERVER_URL'] = credentials['server_url']
os.environ['SIMSTACK_RUNNER_TOKEN'] = credentials['token']
sys.argv = ['simstack_runner', '--resource', 'local', '--project-root', '/demo/pwd-integration',
            '--polling-interval', '2', '--detach', 'false', '--pull', 'false']
runner_main()
