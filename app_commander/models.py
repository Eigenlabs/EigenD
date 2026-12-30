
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
What the window shows: the line being played, the dictionary and the history.

Each class sends what it has to the window through the frontend, a
commander_native.p2c.
"""

from pigui import language

class Language(language.Language):
    def __init__(self,frontend):
        language.Language.__init__(self,frontend)
        self.line = Line(self,frontend)
        self.dictionary = Dictionary(self,frontend)
        self.history = History(self,frontend)

    def can_start_word(self,notes):
        return any(m.startswith(notes) and m!=notes for m in self.get_reverse_lexicon())

    def connected(self):
        self.dictionary.update()
        self.history.clear()

    def lexicon_changed(self):
        # The agents' own words are in the line and history as well
        self.dictionary.update()
        self.cmdline_changed()
        self.history.refresh()

    def line_changed(self,cmdline):
        self.line.update(cmdline)

    def items_changed(self,last,get_item):
        self.history.update(last,get_item)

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
