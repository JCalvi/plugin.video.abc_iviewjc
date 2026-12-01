import os
import re
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

ADDON_ID = 'plugin.video.abc_iviewjc'


def main():
    destination = Path(sys.argv[1]).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    prefix = f'{ADDON_ID}/'
    commit = os.environ.get('GITHUB_SHA', 'HEAD')
    manifest = subprocess.check_output(['git', 'show', f'{commit}:addon.xml'])
    addon = ElementTree.fromstring(manifest)
    version = addon.attrib.get('version', '')
    if addon.get('id') != ADDON_ID or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', version):
        raise SystemExit('Expected the ABC iView+ add-on ID and a three-part version.')

    archive = destination / f'{ADDON_ID}-{version}.zip'
    subprocess.run([
        'git', 'archive', '--format=zip', f'--prefix={prefix}',
        f'--output={archive}', commit, '--', '.',
        ':(exclude).github', ':(exclude,glob)**/__pycache__/**',
    ], check=True)

    with ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            raise SystemExit('The Kodi ZIP failed its integrity check.')
        if any(not name.startswith(prefix) for name in bundle.namelist()):
            raise SystemExit('The Kodi ZIP must contain one top-level add-on directory.')
        for extension in addon.findall('extension'):
            library = extension.get('library')
            if library:
                bundle.getinfo(prefix + library)
        changelog = bundle.read(prefix + 'changelog.txt').decode('utf-8')

    latest_entry = changelog.strip().split('\n\n', 1)[0].splitlines()
    if len(latest_entry) < 2 or latest_entry[0] != version:
        raise SystemExit('changelog.txt must start with the release version and its notes.')
    news = addon.findtext("./extension[@point='xbmc.addon.metadata']/news", '')
    if news.strip().splitlines()[0:1] != [version]:
        raise SystemExit('Kodi release notes must start with the release version.')
    (destination / 'release-notes.md').write_text(
        '\n'.join(latest_entry[1:]) + '\n', encoding='utf-8',
    )
    output = os.environ.get('GITHUB_OUTPUT')
    if output:
        with open(output, 'a', encoding='utf-8') as stream:
            print(f'version={version}', file=stream)
    print(f'Verified {archive.name}')


if __name__ == '__main__':
    main()
