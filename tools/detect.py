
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
import sysconfig
import os.path

cv = sysconfig.get_config_vars()

def do_win32():
    executable = sys.executable
    incpath = sysconfig.get_path('include')
    libpath = os.path.join(sys.base_prefix,'libs')
    library = 'python'+cv['py_version_nodot']
    return (executable,incpath,libpath,library,'',sys.base_prefix,'')

def do_nonframework():
    executable = sys.executable
    incpath = sysconfig.get_path('include')
    library = 'python'+cv['LDVERSION']
    # without a shared libpython, the static one lives in LIBPL
    libpath = cv['LIBDIR'] if cv['Py_ENABLE_SHARED'] else cv['LIBPL']
    relocatable = ''
    if cv['LIBDIR'] == '/install/lib':
        # a python-build-standalone Python, which works from any directory
        libpath = os.path.join(sys.base_prefix,'lib')
        relocatable = 'relocatable'
    return (executable,incpath,libpath,library,'',sys.base_prefix,relocatable)

def do_framework():
    executable = sys.executable
    framework = os.path.join(cv['PYTHONFRAMEWORKPREFIX'],cv['PYTHONFRAMEWORKDIR'],'Versions',cv['VERSION'])
    incpath = sysconfig.get_path('include')
    library = ''
    libpath = ''
    link = os.path.join(framework,cv['PYTHONFRAMEWORK'])
    return (executable,incpath,libpath,library,link,sys.base_prefix,'')

def do_detect():
    if sys.platform == 'win32':
        return do_win32()

    if cv.get('PYTHONFRAMEWORK'):
        return do_framework()

    return do_nonframework()

print(';'.join(do_detect()))
