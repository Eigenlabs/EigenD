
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
# Copy the parts of a Python that the EigenD programs use: its shared library
# and the standard library.  Run by the build, with the Python being copied.
#

import compileall
import os
import py_compile
import shutil
import sys

from os.path import join

# nothing in EigenD uses these, and Tcl and Tk are most of the size
unused = ('__pycache__','ensurepip','idlelib','lib2to3','site-packages','test','tests','tkinter','turtledemo','turtle.py')
unused_prefixes = ('config-','_tkinter.','_test','_xxtest','xxlimited','xxsubtype')

def ignore(path,names):
    return [n for n in names if n in unused or n.startswith(unused_prefixes)]

def main(prefix,dest):
    stdlib = 'python%d.%d' % sys.version_info[:2]
    src = join(prefix,'lib')
    lib = join(dest,'lib')

    shutil.rmtree(dest,ignore_errors=True)
    os.makedirs(lib)

    for f in os.listdir(src):
        if f.startswith('lib'+stdlib+'.') and '.tbd' not in f:
            shutil.copy2(join(src,f),join(lib,f),follow_symlinks=False)

    shutil.copytree(join(src,stdlib),join(lib,stdlib),ignore=ignore,symlinks=True)
    os.mkdir(join(lib,stdlib,'site-packages'))

    # compile it now, because it can't be written to once it is installed.  The
    # files don't depend on the dates of the sources, which installers change
    ok = compileall.compile_dir(join(lib,stdlib),quiet=1,stripdir=dest,workers=0,
                                invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)

    return 0 if ok else 1

if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
