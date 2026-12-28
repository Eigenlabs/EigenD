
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
What the window shows: the state of the connection to EigenD's Belcanto
interpreter, the line being played, the dictionary and the history.

Each class sends what it has to the window through the frontend, a
commander_native.p2c.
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
    """ The connection to a Belcanto interpreter, and the delegate of its LanguageProxy. """

    def __init__(self,frontend):
        self.__frontend = frontend
        self.__proxy = None
        self.__name = None
        self.__ready = False
        self.__index = LanguageIndex(self.__index_changed)
        self.line = Line(self,frontend)
        self.dictionary = Dictionary(self,frontend)
        self.history = History(self,frontend)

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

    def get_english(self,music):
        """ the English for some notes, which don't have a ! in front """
        if self.__proxy:
            word = self.__proxy.get_reverse_lexicon().get(music)
            if word:
                return word[0]
        return UNKNOWN

    def get_music(self,english):
        word = self.get_lexicon().get(english)
        return '!'+word[0] if word else ''

    def can_start_word(self,notes):
        if not self.__proxy:
            return False
        return any(m.startswith(notes) and m!=notes for m in self.__proxy.get_reverse_lexicon())

    # Called by LanguageProxy

    def language_ready(self):
        if self.__proxy is None:
            return
        self.__ready = True
        self.__frontend.status_changed('Belcanto Interpreter connected',True)
        self.dictionary.update()
        self.history.clear()
        self.__proxy.flush()

    def language_gone(self):
        self.__ready = False
        self.__frontend.status_changed('Belcanto Interpreter disconnected',False)

    def lexicon_changed(self):
        # The agents' own words are in the line and history as well
        self.dictionary.update()
        self.cmdline_changed()
        self.history.refresh()

    def cmdline_changed(self):
        if self.__proxy:
            picross.display_active()
            self.line.update(self.__proxy.get_cmdline())

    def history_changed(self,last):
        if self.__proxy:
            picross.display_active()
            self.history.update(last,self.__proxy.get_history)

    def context_changed(self,name,listeners,lurkers):
        pass

class Line:
    """ The line being played. """

    def __init__(self,language,frontend):
        self.__language = language
        self.__frontend = frontend

    def update(self,cmdline):
        self.__frontend.line_begin()

        for word in cmdline[0].split():
            self.__frontend.line_word(word,self.__language.get_english(word[1:]))

        notes = cmdline[1].replace('!','')
        self.__frontend.line_end(notes,not notes or self.__language.can_start_word(notes))

class Dictionary:
    def __init__(self,language,frontend):
        self.__language = language
        self.__frontend = frontend
        self.__by_word = True

    def set_by_word(self,by_word):
        """ sort by word or by note. returns False if it is already """
        if self.__by_word == by_word:
            return False
        self.__by_word = by_word
        self.update()
        return True

    def update(self):
        entries = [(m,e) for (e,(m,c)) in self.__language.get_lexicon().items() if m and e]
        entries.sort(key = lambda x: (x[1],x[0]) if self.__by_word else x)

        self.__frontend.dictionary_begin(self.__by_word)
        for (music,english) in entries:
            self.__frontend.dictionary_entry('!'+music,english)
        self.__frontend.dictionary_end()

class History:
    """
    What has been played, and what EigenD said about it.

    The interpreter keeps the last 50 items, numbered from 1.  They can change
    after they have been added: 'again' adds to the last one.
    """

    length = 50

    def __init__(self,language,frontend):
        self.__language = language
        self.__frontend = frontend
        self.__items = {}

    def clear(self):
        self.__items = {}
        self.__frontend.history_clear()

    def refresh(self):
        for k in sorted(self.__items):
            self.__show(k,self.__items[k])

    def update(self,last,get_item):
        if self.__items and last<max(self.__items):
            self.clear()

        for k in range(max(1,last-self.length+1),last+1):
            item = get_item(k)
            if item and item != self.__items.get(k):
                self.__items[k] = item
                self.__show(k,item)

        for k in [k for k in self.__items if k<=max(self.__items)-self.length]:
            del self.__items[k]

    def __show(self,k,item):
        (line,status,feedback,speaker) = item
        words = line.split()

        if not words:
            return

        self.__frontend.history_begin(k,status)

        # A message to the player is in English, after a *
        if words[0]=='*':
            text = ' '.join(words[1:])
            if speaker:
                text = '%s:   %s' % (speaker,text)
            self.__frontend.history_end(text,feedback)
            return

        for word in speaker.split():
            self.__frontend.history_word(self.__language.get_music(word),word)

        for word in words:
            if word.startswith('!'):
                self.__frontend.history_word(word,self.__language.get_english(word[1:]))
            else:
                self.__frontend.history_word('',word)

        self.__frontend.history_end('',feedback)
