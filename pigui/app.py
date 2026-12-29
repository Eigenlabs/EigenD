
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
"""
What EigenCommander and EigenBrowser share of the part which talks to EigenD.
window.h has what their windows share.
"""

import piw
import sys

from pi import agent,atom,bundles,domain,logic,node,resource
from pisession import session

MIN_SIZE = (60,80)
MAX_SIZE = (100,100)

class Agent(agent.Agent):
    """
    An agent for a window, which the frontend can set the size and the text of.

    The scrollers are in 25 onwards, and all get what comes into the four inputs.
    """

    def __init__(self,frontend,signature,names,scrollers,ordinal=None):
        agent.Agent.__init__(self,signature=signature,volatile=True,names=names,ordinal=ordinal)

        self.__frontend = frontend

        self.__domain = piw.clockdomain_ctl()
        self.__domain.set_source(piw.makestring('*',0))

        self.__scroll_clone = piw.clone(True)

        for (i,s) in enumerate(scrollers):
            self[25+i] = s
            self.__scroll_clone.set_output(1+i,s.cookie())

        self.__scroll_input = bundles.VectorInput(self.__scroll_clone.cookie(),self.__domain,signals=(1,2,3,4))

        self[28] = atom.Atom(domain=domain.BoundedFloat(-1,1),init=0,names='roll',policy=self.__scroll_input.merge_policy(2,False))
        self[29] = atom.Atom(domain=domain.BoundedFloat(-1,1),init=0,names='yaw',policy=self.__scroll_input.merge_policy(1,False))
        self[30] = atom.Atom(domain=domain.BoundedFloat(-1,1),init=0,names='key',policy=self.__scroll_input.vector_policy(3,False))
        self[31] = atom.Atom(domain=domain.Aniso(),names='controller',policy=self.__scroll_input.merge_policy(4,False))

        self.add_verb2(2,'minimise([],None)',callback=self.__minimise)
        self.add_verb2(3,'maximise([],None)',callback=self.__maximise)

        self[12] = atom.Atom(domain=domain.BoundedInt(5,20,rest=11),names='text',protocols='nostage',policy=atom.default_policy(self.__set_text_size))

        self.__size = node.Server(change=self.__size_changed)
        self.set_private(node.Server())
        self.get_private()[1] = self.__size

        # The window has its own size to start with, and tells us as it opens
        self.window_resized(*MAX_SIZE)

        for s in scrollers:
            s.enable()

    def __set_text_size(self,points):
        self.__frontend.set_text_size(int(points))
        return True

    def __size_changed(self,d):
        if not d.is_string():
            return False

        (width,height) = logic.parse_clause(d.as_string())
        self.__set_window_size((width,height))

    def __set_window_size(self,size):
        self.window_resized(*size)
        self.__frontend.set_window_size(int(size[0]),int(size[1]))

    def window_resized(self,width,height):
        self.__size.set_data(piw.makestring(logic.render_term((width,height)),0))

    def __minimise(self,*args):
        self.__set_window_size(MIN_SIZE)

    def __maximise(self,*args):
        self.__set_window_size(MAX_SIZE)

class Backend:
    """
    The calls from the window which are the same in each program.  Inherit from
    this before the class from the .pip file.
    """

    # The name of the agent, without the angle brackets
    name = None

    def __init__(self):
        self.language = None
        self.agent = None
        self.__stdout = False
        self.__lock = None

    def create(self,frontend):
        """ return the Language and the Agent """
        raise NotImplementedError()

    def mediator(self):
        return self.token()

    def set_args(self,args):
        self.__stdout = '--stdout' in args.split()
        sys.stdout = session.Logger()
        sys.stderr = sys.stdout

    def get_logfile(self):
        return '' if self.__stdout else resource.get_logfile(self.name)

    def initialise(self,frontend):
        self.__lock = resource.LockFile(self.name)

        if not self.__lock.lock():
            print(self.name,'is already running')
            return False

        (self.language,self.agent) = self.create(frontend)
        piw.tsd_server('<%s>' % self.name,self.agent)
        self.agent.advertise('<main>')
        self.language.open()
        return True

    def quit(self):
        if self.language is not None:
            self.language.close()
        if self.agent is not None:
            self.agent.close_server()

    def window_resized(self,width,height):
        self.agent.window_resized(width,height)
