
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

from pi import atom,defer,errors
from pigui import app,scroller

from app_commander import models,upgrade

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

class Agent(app.Agent):
    def __init__(self,frontend,language):
        self.__frontend = frontend

        dictionary = scroller.Scroller(self.__scroll_dictionary,None,names='scroller',ordinal=1)
        history = scroller.Scroller(self.__scroll_history,None,names='scroller',ordinal=2)

        app.Agent.__init__(self,frontend,upgrade.Signature(),'eigencommander',(dictionary,history),ordinal=1)

        self[9] = DictionaryAgent(self,language.dictionary)

        dictionary.reset(1,-1)
        history.reset(-1,1)

    # The scrollers go from -1 to 1 the opposite way to the window

    def __scroll_dictionary(self,h,v):
        picross.display_active()
        self.__frontend.scroll_dictionary((1-h)/2)

    def __scroll_history(self,h,v):
        picross.display_active()
        self.__frontend.scroll_history((1+v)/2)

class Backend(app.Backend,commander_native.c2p):
    name = 'eigencommander1'

    def __init__(self):
        commander_native.c2p.__init__(self)
        app.Backend.__init__(self)

    def create(self,frontend):
        language = models.Language(frontend)
        return (language,Agent(frontend,language))

    def execute(self,command):
        return self.language.inject(command)

def main():
    return Backend()
