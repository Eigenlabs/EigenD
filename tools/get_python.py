
#
# Copyright 2009 Eigenlabs Ltd.  http://www.eigenlabs.com
#
# This file is part of EigenD.
#
# EigenD is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# EigenD is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with EigenD.  If not, see <http://www.gnu.org/licenses/>.
#

#
# Download the Python that goes in the EigenD packages, into python-runtime in
# the EigenD directory.  The build uses that Python once it is there.
#
# It is from https://github.com/astral-sh/python-build-standalone, whose builds
# of Python work from any directory and need no other libraries.  To change the
# version, change the release and the checksums, which are in the SHA256SUMS
# file of the release.
#

import hashlib
import os
import platform
import shutil
import sys
import tarfile
import tempfile
import urllib.request

release = '20261215'
version = '3.13.18'
url = 'https://github.com/astral-sh/python-build-standalone/releases/download/%s/%s'

builds = {
    ('Darwin','arm64'): ('aarch64-apple-darwin','d48c41b0e03bb060c3a87e18b00e4b1947671fb0286fa6c9066e1637f40c82c8'),
    ('Darwin','x86_64'): ('x86_64-apple-darwin','f42a1c210e73a27dcbecb5bafc0ef6733b5d9f2606c73fc714ecef3e3428cfc0'),
    ('Linux','x86_64'): ('x86_64-unknown-linux-gnu','ff74eb4cbfedf13968cb04545b4626bbcd1c05bf976f7dbaa625cb5143ef44b7'),
}

def main():
    system = (platform.system(),platform.machine())

    if system not in builds:
        sys.exit('there is no Python to download for %s %s' % system)

    (target,checksum) = builds[system]
    name = 'cpython-%s+%s-%s-install_only_stripped.tar.gz' % (version,release,target)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dest = os.path.join(root,'python-runtime')

    print('downloading',name)

    with tempfile.TemporaryDirectory(dir=root,prefix='python-runtime-') as tmp:
        archive = os.path.join(tmp,'python.tar.gz')

        with urllib.request.urlopen(url % (release,name.replace('+','%2B'))) as r, open(archive,'wb') as f:
            shutil.copyfileobj(r,f)

        with open(archive,'rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest() != checksum:
                sys.exit('the download does not have the expected checksum, so it was not used')

        with tarfile.open(archive) as t:
            t.extractall(tmp,filter='data')

        # the archive holds one directory, python
        shutil.rmtree(dest,ignore_errors=True)
        os.rename(os.path.join(tmp,'python'),dest)

    print('Python',version,'is in',dest)

if __name__ == '__main__':
    main()
