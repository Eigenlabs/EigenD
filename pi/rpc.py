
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

import piw
from pi import defer,paths

def encode(value):
    """
    Make the data for an rpc argument or result from text or bytes
    """
    if isinstance(value,str):
        value = value.encode('utf-8','replace')

    return piw.makestring_bytes(value,0)

def decode(value):
    """
    Get the text of an rpc argument or result
    """
    return value.as_stdbytes().decode('utf-8','replace')

class RpcInvocation(defer.Deferred,piw.rpcclient):
    def __init__(self,id,path,name,arg,timeout=30000,raw=False):
        defer.Deferred.__init__(self)
        piw.rpcclient.__init__(self)
        self.__raw = raw
        arg = encode(arg)
        name = piw.makestring(name,0)
        piw.tsd_rpcclient(self,id.as_string(),path.make_normal(),name,arg,timeout)
        self.py_lock()

    def rpcclient_complete(self,status,val):
        self.py_unlock()

        if status==0:
            self.failed('timeout/internal error')
            return

        if status<0:
            self.failed(decode(val))
            return

        self.succeeded(val.as_stdbytes() if self.__raw else decode(val))

def invoke_rpc(id,name,arg,timeout=30000,raw=False):
    """
    Invoke an rpc.  The argument is text, or bytes which are sent as they
    are.  The result is text, or bytes if raw is set.
    """
    (addr,path) = paths.breakid(id)
    return RpcInvocation(addr,path,name,arg,timeout,raw)

def invoke_async_rpc(id,name,arg,timeout=30000):
    (addr,path) = paths.breakid(id)
    arg = encode(arg)
    name = piw.makestring(name,0)
    piw.tsd_rpcasync(addr.as_string(),path.make_normal(),name,arg,timeout)

