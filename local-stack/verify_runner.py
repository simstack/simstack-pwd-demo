"""Verify file publication and download from inside the private runner network."""
import asyncio
import json
from pathlib import Path
import tempfile
from simstack.core.context import context
from simstack.models import FileStack


async def main():
    credentials = json.loads(Path('/runner-credentials/runner.json').read_text())
    await context.initialize(project_root=Path('/demo/pwd-integration'), resource='local',
        server_url=credentials['server_url'], server_token=credentials['token'], api_only=True)
    files = await context.db.find(FileStack)
    assert len(files) >= 2, 'Expected published plot and EOS JSON'
    for file in files:
        assert any(loc.location_type == 's3' for loc in file.locations)
        # Drop local-path locations to force retrieval through signed object URLs.
        file.locations = [loc for loc in file.locations if loc.location_type == 's3']
        path = file.get(Path(tempfile.mkdtemp(dir='/work')))
        assert path.stat().st_size > 0
        print('Verified S3 download:', file.name, path.stat().st_size, flush=True)


asyncio.run(main())
