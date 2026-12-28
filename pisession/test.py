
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

import inspect
import os
import sys
import traceback
import unittest

import piw

from pi import const,defer,timeout
from pisession import session

class Reader(piw.client):
    """
    Follows one node, addressed by id
    """
    def __init__(self,id):
        piw.client.__init__(self,const.client_sync)
        self.synced = False
        self.anchor = piw.canchor()
        self.anchor.set_client(self)
        self.anchor.set_address_str(id)

    def client_sync(self):
        self.synced = True

class SessionFixture(unittest.TestCase):
    """
    Runs each test in a session of its own.

    A test can be a generator, which yields deferreds to wait for them.
    """

    interval = 20
    tries = 250
    max_error = 16384

    def __init__(self,test='runTest'):
        unittest.TestCase.__init__(self,test)
        self.__method = getattr(self,test)
        self.__open = []
        setattr(self,test,self.__run_test)

    def __run_test(self):
        # A process can only run one session reliably, so each test gets a
        # process of its own. It ends as soon as the test has a result.

        (rfd,wfd) = os.pipe()
        sys.stdout.flush()
        sys.stderr.flush()
        pid = os.fork()

        if pid == 0:
            os.close(rfd)
            self.__run_session(wfd)
            os._exit(1)

        os.close(wfd)

        with os.fdopen(rfd,'rb') as f:
            result = f.read().decode('utf-8','replace')

        (pid,status) = os.waitpid(pid,0)

        if result:
            self.fail(result)

        if status:
            self.fail('test process failed: status %d' % status)

    def __run_session(self,fd):
        def finished(error=''):
            if error:
                os.write(fd,error.encode('utf-8','replace')[:self.max_error])
            os._exit(0)

        def handler(ei):
            finished(''.join(traceback.format_exception(*ei)))

        def main(scaffold):
            try:
                r = self.__method()

                if not inspect.isgenerator(r):
                    finished()

                self.__result = defer.Coroutine(r,handler)
                self.__result.setCallback(finished).setErrback(finished)
            except Exception:
                handler(sys.exc_info())

        try:
            session.run_session(main,name='test',clock=False,rt=False,logger=lambda msg: None)
        except Exception:
            handler(sys.exc_info())

    def run_server(self,name,server):
        piw.tsd_server(name,server)
        self.__open.append(server)

    def open_client(self,id):
        reader = Reader(id)
        self.__open.append(reader)
        return reader

    def wait_for(self,what,condition):
        """
        Returns a deferred which waits for a condition to be true, and fails
        the test if it doesn't happen in time
        """
        def poll():
            for i in range(0,self.tries):
                if condition():
                    yield defer.Coroutine.success()
                yield timeout.Timer(self.interval)
            yield defer.Coroutine.failure()

        return defer.Arg0(defer.Coroutine(poll()),AssertionError,'timed out waiting for %s' % what)

    def atom_check(self,id):
        reader = self.open_client(id)
        return self.wait_for('%s' % id,lambda: reader.synced)

    def __value_check(self,id,value,is_type,get):
        reader = self.open_client(id)

        def check():
            if not reader.open():
                return False
            d = reader.get_data()
            return is_type(d) and get(d)==value

        return self.wait_for('%s=%s' % (id,value),check)

    def bool_check(self,id,value):
        return self.__value_check(id,value,lambda d: d.is_bool(),lambda d: d.as_bool())

    def int_check(self,id,value):
        return self.__value_check(id,value,lambda d: d.is_long(),lambda d: d.as_long())

    def property_check(self,id,name,value):
        """
        Waits for a property of an atom, in its rendered form
        """
        def get(d):
            v = d.as_dict_lookup(name)
            return v.as_string() if v.is_string() else str(v)

        return self.__value_check(id,value,lambda d: d.is_dict(),get)

    def string_check(self,id,value):
        return self.__value_check(id,value,lambda d: d.is_string(),lambda d: d.as_string())
