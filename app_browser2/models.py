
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
What the window shows: what is being browsed, and what was last said.
"""

import piw

from pi import compat,defer,logic,paths,proxy,rpc
from pigui import language

# The same as in browser.h
ITEM_FILE = 0
ITEM_FOLDER = 1
ITEM_UP = 2

TOP_LEVEL = 'Top level'

def display(text):
    """ the names of factory folders, and some others, start with a # """
    text = compat.text(text)
    return text[1:] if text.startswith('#') else text

class Language(language.Language):
    def __init__(self,frontend):
        language.Language.__init__(self,frontend)
        self.__frontend = frontend

    def items_changed(self,last,get_item):
        item = get_item(last) if last else None
        words = item[0].split() if item else []

        # Messages to the player start with a *
        if words and words[0]!='*':
            self.__frontend.set_words(' '.join(self.__translate(w) for w in words))

    def __translate(self,word):
        if not word.startswith('!'):
            return word
        english = self.get_english(word[1:])
        return word[1:] if english==language.UNKNOWN else english

class Target(proxy.AtomProxy):
    """
    Something which can be browsed: an atom with the protocol 'browse'.

    It has folders and files.  A file has a cookie, a description and perhaps a
    name.  It may also have details, which are pairs of a name and a value.
    When any of this changes it changes its timestamp.

    changed(target,moved) is called when there is something new to show, and
    removed(target) if the agent goes away.
    """

    monitor = set(['timestamp'])

    # What there is to do, each including the ones before it
    REFRESH = 1     # something has changed
    MOVE = 2        # open the folder which path now has

    def __init__(self,id,changed,removed):
        proxy.AtomProxy.__init__(self)

        self.target_id = id
        self.title = ''
        self.path = []
        self.folders = []
        self.files = []
        self.current = None
        self.details_id = None
        self.details = []

        self.__changed = changed
        self.__removed = removed
        self.__counts = None
        self.__available = False
        self.__loading = False
        self.__todo = 0

        self.__anchor = piw.canchor()
        self.__anchor.set_slow_client(self)

    def open_target(self):
        self.__anchor.set_address_str(self.target_id)

    def close_target(self):
        self.__available = False
        self.__changed = None
        self.__removed = None
        self.__anchor.set_address_str('')

    def node_ready(self):
        if 'browse' not in self.protocols():
            print(self.target_id,'does not say that it can be browsed')
        self.__available = True
        self.__load(self.MOVE)

    def node_changed(self,parts):
        self.__load(self.REFRESH)

    def node_removed(self):
        self.__available = False
        if self.__removed:
            self.__removed(self)

    def move(self,path):
        """ open another folder, or the same one from the start """
        self.path = list(path)
        self.__load(self.MOVE)

    def invoke(self,name,arg=None):
        return rpc.invoke_rpc(self.target_id,name,'' if arg is None else logic.render_term(arg))

    def __load(self,todo):
        self.__todo = max(self.__todo,todo)
        if not self.__loading:
            self.__loading = True
            self.__load_all()

    @defer.coroutine('internal error')
    def __load_all(self):
        # More can change while waiting for answers about the last change
        try:
            while self.__todo and self.__available:
                todo = self.__todo
                self.__todo = 0

                r = (yield self.__read(todo==self.MOVE))

                if not self.__available:
                    break

                if self.__todo==self.MOVE:
                    continue

                if r.status():
                    self.__changed(self,todo==self.MOVE)
                    continue

                print('failed to browse',self.target_id,self.path,r.args())

                # The folder may have gone
                if self.path:
                    self.path = []
                    self.__todo = self.MOVE
        finally:
            self.__loading = False

    @defer.coroutine('internal error')
    def __read(self,moved):
        path = tuple(self.path)

        r = (yield self.invoke('enumerate',path))

        if not r.status():
            yield defer.Coroutine.failure('enumerate failed',*r.args())

        counts = tuple(logic.parse_clause(r.args()[0]))
        (nfiles,nfolders) = counts
        folders = self.folders
        title = self.title

        if moved:
            r = (yield self.invoke('displayname'))
            title = r.args()[0] if r.status() else ' '.join(self.names())

        # Asking for the folders isn't harmless: a script which is ready to run
        # then isn't.  So don't unless they might have changed.
        if moved or counts!=self.__counts:
            r = (yield self.__read_list('cinfo',path,nfolders))

            if not r.status():
                yield defer.Coroutine.failure(*r.args())

            folders = sorted(compat.text(f) for f in r.args()[0])

        r = (yield self.__read_list('finfo',path,nfiles))

        if not r.status():
            yield defer.Coroutine.failure(*r.args())

        files = r.args()[0]

        # Not everything has these two
        r = (yield self.invoke('current'))
        current = self.__parse(self.__parse_current,r)

        r = (yield self.invoke('dinfo',path))
        (details_id,details) = self.__parse(self.__parse_details,r) or (None,[])

        # Opened another folder in the meantime
        if self.__todo==self.MOVE:
            yield defer.Coroutine.failure('moved')

        self.title = title
        self.__counts = counts
        self.folders = folders
        self.files = files
        self.current = current
        self.details_id = details_id
        self.details = details

        yield defer.Coroutine.success()

    @defer.coroutine('internal error')
    def __read_list(self,name,path,count):
        """ each answer has as many as fit in a message """
        items = []

        while len(items)<count:
            r = (yield self.invoke(name,(path,len(items))))

            if not r.status():
                yield defer.Coroutine.failure('%s failed' % name,*r.args())

            more = logic.parse_clause(r.args()[0])

            if not more:
                break

            items.extend(more)

        yield defer.Coroutine.success(items[:count])

    def __parse(self,parser,r):
        if not r.status():
            return None

        try:
            return parser(r.args()[0])
        except Exception as e:
            print('unexpected answer from',self.target_id,r.args(),e)
            return None

    def __parse_current(self,answer):
        current = logic.parse_clause(answer,paths.make_subst(self.target_id))

        # Each has a cookie and the folders it is in
        if current and logic.is_list(current[0]):
            return current[0][0]

    def __parse_details(self,answer):
        # Some have nothing to say
        if not answer or answer=='None':
            return None

        term = logic.parse_term(answer)

        if not logic.is_pred(term,'keyval') or not term.args[0]:
            return None

        # The first pair is the name for all of this
        pairs = term.args[0]
        return (pairs[0][1],[(compat.text(k),compat.text(v)) for (k,v) in pairs[1:]])

class Browser:
    """ What is being browsed, and the messages about it to the window and from it. """

    def __init__(self,frontend):
        self.__frontend = frontend
        self.__agent = None
        self.__target = None
        self.__next = None
        self.__shown = False
        self.__details_id = None
        self.__selected = None

    def open(self,agent):
        self.__agent = agent
        self.__show_nothing()

    def close(self):
        for t in (self.__target,self.__next):
            if t is not None:
                t.close_target()
        self.__target = None
        self.__next = None

    def browse(self,id):
        """ keeps what there is until it knows that the next can be browsed """
        if self.__next is not None:
            self.__next.close_target()
            self.__next = None

        if not id:
            return

        if self.__target is not None and self.__target.target_id==id:
            self.__target.move([])
            return

        print('browsing',id)
        self.__next = Target(id,self.__changed,self.__removed)
        self.__next.open_target()

    def clear(self):
        self.close()
        self.__agent.save_target('')
        self.__show_nothing()

    def __changed(self,target,moved):
        if target is self.__next:
            old = self.__target
            self.__target = target
            self.__next = None
            self.__agent.save_target(target.target_id)
            if old is not None:
                old.close_target()

        # moved is also true the first time, and when an agent comes back
        if moved:
            self.__selected = None

        self.__show(moved)

    def __removed(self,target):
        if target is self.__target:
            print(target.target_id,'has gone')
            self.__show_nothing()

    def __show_nothing(self):
        self.__shown = False
        self.__selected = None
        f = self.__frontend
        f.set_title('')
        f.path_begin()
        f.path_end()
        f.list_begin()
        f.list_end(False)
        f.details_begin()
        f.details_end(False)

    def __show(self,moved):
        t = self.__target
        f = self.__frontend
        self.__shown = True

        if moved:
            f.set_title(display(t.title))

            f.path_begin()
            if t.path or t.folders or t.files:
                f.path_folder(TOP_LEVEL)
            for p in t.path:
                f.path_folder(display(p))
            f.path_end()

            self.__agent.reset_path(1)

        f.list_begin()
        if t.path:
            f.list_item(ITEM_UP,'Up one level','',False)
        for name in t.folders:
            f.list_item(ITEM_FOLDER,display(name),'',False)
        for file in t.files:
            (description,name) = self.__describe(file)
            f.list_item(ITEM_FILE,description,name,t.current is not None and file[0]==t.current)
        f.list_end(not moved)

        same = (t.details_id==self.__details_id) and not moved
        self.__details_id = t.details_id

        f.details_begin()
        for (k,v) in t.details:
            f.details_item(k,v)
        f.details_end(same)

        if not same:
            self.__agent.reset_details()

    def __describe(self,file):
        description = display(file[1]) if len(file)>1 else ''
        name = file[2] if len(file)>2 else None

        if name is None:
            return (description,'')

        name = compat.text(name)

        if name.startswith('!'):
            name = name[1:]

        return (description,'' if name=='None' else name)

    def count_folders(self):
        """ including the one to go up """
        if not self.__shown:
            return 0
        return len(self.__target.folders)+(1 if self.__target.path else 0)

    def __get_file(self,item):
        """ the number of a file from its number in the list, or None """
        file = item-self.count_folders()
        return file if self.__shown and 0<=file<len(self.__target.files) else None

    def __file_arg(self,file):
        return (tuple(self.__target.path),self.__target.files[file][0])

    def go_up(self):
        return self.__shown and self.go_to(len(self.__target.path)-1)

    def go_to(self,depth):
        """ open a folder in the path.  returns False if it is already open """
        if not self.__shown or depth<0 or depth>=len(self.__target.path):
            return False
        self.__target.move(self.__target.path[:depth])
        return True

    def path_position(self,depth):
        """ from 0 at the top level to 1 for the open folder """
        length = len(self.__target.path) if self.__shown else 0
        return min(1.0,depth/length) if length else 1.0

    def select(self,item):
        self.__selected = self.__get_file(item)

        if self.__selected is not None:
            self.__target.invoke('setselected',self.__file_arg(self.__selected))

    def activate(self,item):
        if not self.__shown:
            return

        t = self.__target
        file = self.__get_file(item)

        if file is not None:
            self.__activate_file(t,self.__file_arg(file))
        elif 0<=item<self.count_folders():
            if t.path and item==0:
                self.go_up()
            else:
                t.move(t.path+[t.folders[item-(1 if t.path else 0)]])

    @defer.coroutine('internal error')
    def __activate_file(self,target,arg):
        r = (yield target.invoke('activated',arg))

        if not r.status():
            print('activate failed',target.target_id,arg,r.args())
            yield defer.Coroutine.failure(*r.args())

        # The answer can be something else to browse
        if r.args()[0]:
            (view,id) = logic.parse_clause(r.args()[0])
            if view=='browseview':
                self.browse(id)

    @defer.coroutine('internal error')
    def resolve(self,arg):
        """
        The ideal of a file, for a Belcanto phrase such as 'selection' or
        'selection 3'.  Without a number it is the one selected in the window.
        """
        (words,number) = logic.parse_clause(arg)

        if words or not self.__shown:
            yield defer.Coroutine.success('[]')

        file = int(number)-1 if number else self.__selected
        target = self.__target

        if file is None or not 0<=file<len(target.files):
            yield defer.Coroutine.success('[]')

        r = (yield target.invoke('fideal',self.__file_arg(file)))

        if not r.status():
            yield defer.Coroutine.failure(*r.args())

        ideal = logic.parse_clause(r.args()[0],paths.make_subst(target.target_id))
        yield defer.Coroutine.success(logic.render_term((ideal,)))
