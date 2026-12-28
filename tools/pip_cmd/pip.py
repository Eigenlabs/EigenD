#!/usr/bin/python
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


import sys
import os.path

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pip_cmd import process,expand
from pip_cmd.error import PipError

def get_template():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'template'),encoding='utf-8') as template:
        return template.read()

def generate(module, ifile, ofile, path):
    tree=process.process(path,module,ifile)
    text=expand.expand(get_template(),tree)

    with open(ofile,"w",encoding="utf-8") as output:
        output.write(text)

def cli():
    if len(sys.argv) < 4:
        print("usage: pip module in-file out-file [includes]")
        sys.exit(-1)

    try:
        generate(sys.argv[1],sys.argv[2],sys.argv[3],sys.argv[4:])
        sys.exit(0)
    except PipError as e:
        print(e)

    sys.exit(-1)
        
if __name__ == '__main__':
    cli()
