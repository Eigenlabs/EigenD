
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

import os
import sys

def load_resource(loader,module,name):
    """
    Read a file which sits next to a module, on disk or in a zip file,
    returning bytes
    """
    return loader.get_data(os.path.join(os.path.dirname(module),name))

def get_resource(name,level=1):
    try:
        raise RuntimeError
    except RuntimeError:
        e,b,t = sys.exc_info()
        f = t.tb_frame
        while level>0:
            f = f.f_back
            level = level-1
        caller_globals = f.f_globals

    return load_resource(caller_globals['__loader__'],caller_globals['__file__'],name)


def get_pkg_resource(pkg,name):
    p = __import__(pkg)

    return load_resource(p.__loader__,p.__file__,name)
