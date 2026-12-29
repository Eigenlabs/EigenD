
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
The connection to EigenD's Belcanto interpreter, for the programs with windows.
"""

import piw
import picross

from pi import langproxy,utils

UNKNOWN='***'

class LanguageIndex(piw.index):
    """ The Belcanto interpreters which are running. """

    def __init__(self,callback):
        piw.index.__init__(self)
        self.__callback = callback

    def index_opened(self):
        self.__changed()

    def index_changed(self):
        self.__changed()

    def __changed(self):
        names = [self.member_name(i).as_string() for i in range(self.member_count())]
        utils.safe(self.__callback,names)

class Language:
    """
    The connection to a Belcanto interpreter, and the delegate of its LanguageProxy.

    The state of the connection goes to the window, through
    frontend.status_changed(text,connected).  Replace the functions at the end
    for the rest.
    """

    def __init__(self,frontend):
        self.__frontend = frontend
        self.__proxy = None
        self.__name = None
        self.__ready = False
        self.__index = LanguageIndex(self.__index_changed)

    def open(self):
        self.__frontend.status_changed('Connecting...',False)
        piw.tsd_index('<language>',self.__index)

    def close(self):
        self.__index.close_index()
        self.__disconnect()

    def __index_changed(self,names):
        if self.__name in names:
            return

        self.__disconnect()

        if names:
            print('connecting to',names[0])
            self.__frontend.status_changed('Connecting...',False)
            self.__name = names[0]
            self.__proxy = langproxy.LanguageProxy(self.__name,delegate=self)
        else:
            self.__frontend.status_changed('No Belcanto Interpreter',False)

    def __disconnect(self):
        proxy = self.__proxy
        self.__proxy = None
        self.__name = None
        self.__ready = False
        if proxy is not None:
            proxy.close_client()

    def inject(self,msg):
        if not self.__ready:
            return False
        self.__proxy.inject(msg)
        return True

    def get_lexicon(self):
        return self.__proxy.get_lexicon() if self.__proxy else {}

    def get_reverse_lexicon(self):
        return self.__proxy.get_reverse_lexicon() if self.__proxy else {}

    def get_english(self,music):
        """ the English for some notes, which don't have a ! in front """
        word = self.get_reverse_lexicon().get(music)
        return word[0] if word else UNKNOWN

    def get_music(self,english):
        word = self.get_lexicon().get(english)
        return '!'+word[0] if word else ''

    # Called by LanguageProxy

    def language_ready(self):
        if self.__proxy is None:
            return
        self.__ready = True
        self.__frontend.status_changed('Belcanto Interpreter connected',True)
        self.connected()
        self.__proxy.flush()

    def language_gone(self):
        self.__ready = False
        self.__frontend.status_changed('Belcanto Interpreter disconnected',False)

    def cmdline_changed(self):
        if self.__proxy:
            picross.display_active()
            self.line_changed(self.__proxy.get_cmdline())

    def history_changed(self,last):
        if self.__proxy:
            picross.display_active()
            self.items_changed(last,self.__proxy.get_history)

    # To be replaced

    def connected(self):
        pass

    def lexicon_changed(self):
        pass

    def line_changed(self,cmdline):
        pass

    def items_changed(self,last,get_item):
        pass

    def context_changed(self,name,listeners,lurkers):
        pass
