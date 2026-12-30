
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
The part of EigenCommander which talks to EigenD.  The window is in C++, and
commander.h says how the two talk to each other.
"""

import commander_native
import picross
import piw
import sys

from pi import action,agent,atom,bundles,defer,domain,errors,logic,node,resource
from pigui import scroller
from pisession import session

from app_commander import models,upgrade

NAME = 'eigencommander1'

MIN_SIZE = (60,80)
MAX_SIZE = (100,100)

class DictionaryAgent(atom.Null):
    def __init__(self,parent,dictionary):
        atom.Null.__init__(self,names='dictionary',container=(None,'dict',parent.verb_container()))
        self.__dictionary = dictionary
        self.add_verb2(1,'show([],None,role(by,[abstract,matches([word])]))',callback=self.__show_by_word)
        self.add_verb2(2,'show([],None,role(by,[abstract,matches([note])]))',callback=self.__show_by_note)

    def __show_by_word(self,*args):
        return self.__show(True)

    def __show_by_note(self,*args):
        return self.__show(False)

    def __show(self,by_word):
        if not self.__dictionary.set_by_word(by_word):
            return defer.success(errors.nothing_to_do('show'))

class Agent(agent.Agent):
    def __init__(self,frontend,language):
        agent.Agent.__init__(self,signature=upgrade.Signature(),volatile=True,names='eigencommander',ordinal=1)

        self.__frontend = frontend

        self.__domain = piw.clockdomain_ctl()
        self.__domain.set_source(piw.makestring('*',0))

        self[25] = scroller.Scroller(self.__scroll_dictionary,None,names='scroller',ordinal=1)
        self[26] = scroller.Scroller(self.__scroll_history,None,names='scroller',ordinal=2)

        self.__scroll_clone = piw.clone(True)
        self.__scroll_clone.set_output(1,self[25].cookie())
        self.__scroll_clone.set_output(2,self[26].cookie())

        self.__scroll_input = bundles.VectorInput(self.__scroll_clone.cookie(),self.__domain,signals=(1,2,3,4))

        self[28] = atom.Atom(domain=domain.BoundedFloat(-1,1),init=0,names='roll',policy=self.__scroll_input.merge_policy(2,False))
        self[29] = atom.Atom(domain=domain.BoundedFloat(-1,1),init=0,names='yaw',policy=self.__scroll_input.merge_policy(1,False))
        self[30] = atom.Atom(domain=domain.BoundedFloat(-1,1),init=0,names='key',policy=self.__scroll_input.vector_policy(3,False))
        self[31] = atom.Atom(domain=domain.Aniso(),names='controller',policy=self.__scroll_input.merge_policy(4,False))

        self[9] = DictionaryAgent(self,language.dictionary)

        self.add_verb2(2,'minimise([],None)',callback=self.__minimise)
        self.add_verb2(3,'maximise([],None)',callback=self.__maximise)

        self[12] = atom.Atom(domain=domain.BoundedInt(5,20,rest=11),names='text',protocols='nostage',policy=atom.default_policy(self.__set_text_size))

        self.__size = node.Server(change=self.__size_changed)
        self.set_private(node.Server())
        self.get_private()[1] = self.__size
        self.__set_window_size(MAX_SIZE)

        self[25].reset(1,-1)
        self[26].reset(-1,1)
        self[25].enable()
        self[26].enable()

    # The scrollers go from -1 to 1 the opposite way to the window

    def __scroll_dictionary(self,h,v):
        picross.display_active()
        self.__frontend.scroll_dictionary((1-h)/2)

    def __scroll_history(self,h,v):
        picross.display_active()
        self.__frontend.scroll_history((1+v)/2)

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

class Backend(commander_native.c2p):
    def __init__(self):
        commander_native.c2p.__init__(self)
        self.__stdout = False
        self.__lock = None
        self.__language = None
        self.__agent = None

    def mediator(self):
        return self.token()

    def set_args(self,args):
        self.__stdout = '--stdout' in args.split()
        sys.stdout = session.Logger()
        sys.stderr = sys.stdout

    def get_logfile(self):
        return '' if self.__stdout else resource.get_logfile(NAME)

    def initialise(self,frontend):
        self.__lock = resource.LockFile(NAME)

        if not self.__lock.lock():
            print('another EigenCommander is running')
            return False

        self.__language = models.Language(frontend)
        self.__agent = Agent(frontend,self.__language)
        piw.tsd_server('<%s>' % NAME,self.__agent)
        self.__agent.advertise('<main>')
        self.__language.open()
        return True

    def quit(self):
        if self.__language is not None:
            self.__language.close()
        if self.__agent is not None:
            self.__agent.close_server()

    def execute(self,command):
        return self.__language.inject(command)

    def window_resized(self,width,height):
        self.__agent.window_resized(width,height)

def main():
    return Backend()
