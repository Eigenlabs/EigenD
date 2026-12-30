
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
The part of EigenBrowser which talks to EigenD.  The window is in C++, and
browser.h says how the two talk to each other.
"""

import browser_native
import picross
import piw

from pi import action,atom,defer,errors,node,paths
from pigui import app,scroller

from app_browser2 import models,upgrade

# What Scroller2 sends
SCROLL_DOWN = 4
SCROLL_UP = 8
SCROLL_TAP = 16

class SelectionAgent(atom.Atom):
    """ Stands for the selected file, so that other agents can be told to use it. """

    def __init__(self,browser):
        atom.Atom.__init__(self,names='selection',protocols='virtual')
        self.__browser = browser

    def rpc_resolve(self,arg):
        return self.__browser.resolve(arg)

class BrowseAgent(atom.Null):
    """ Opens folders, and saves what is being browsed in the setup. """

    def __init__(self,parent,browser):
        atom.Null.__init__(self,names=None,container=(None,'browse',parent.verb_container()))
        self.set_property_long('volatile',1)
        self.__browser = browser

        self[1] = SelectionAgent(browser)

        self.add_verb2(1,'show([],None,role(None,[abstract]))',callback=self.__show)
        self.add_verb2(2,'cancel([],None)',callback=self.__top)
        self.add_verb2(3,'show([un],None)',callback=self.__up)
        self.add_verb2(4,'clear([],None)',callback=self.__clear)

        self.__target = node.Server(change=self.__target_changed)
        self.set_private(node.Server())
        self.get_private()[1] = self.__target
        self.save_target('')

    def save_target(self,id):
        self.__target.set_data(piw.makestring(id,0))

    def __target_changed(self,d):
        if not d.is_string():
            return False

        # A setup which has just been loaded
        id = d.as_string()

        if id:
            self.save_target(id)
            self.__browser.browse(id)
        else:
            self.__browser.clear()

    def __show(self,subject,arg):
        # Other agents have verbs like 'show dictionary'
        try:
            number = int(action.abstract_string(arg))
        except ValueError:
            return None

        folders = self.__browser.count_folders()

        if number<1 or number>folders:
            return defer.success(errors.out_of_range('1 to %d' % folders,'show'))

        self.__browser.activate(number-1)

    def __up(self,*args):
        if not self.__browser.go_up():
            return defer.success(errors.nothing_to_do('show'))

    def __top(self,*args):
        if not self.__browser.go_to(0):
            return defer.success(errors.nothing_to_do('cancel'))

    def __clear(self,*args):
        self.__browser.clear()

class Agent(app.Agent):
    def __init__(self,frontend,browser):
        self.__frontend = frontend
        self.__browser = browser

        self.__list_scroller = scroller.Scroller2(self.__scroll_list,names='scroller',ordinal=1)
        self.__details_scroller = scroller.Scroller(self.__scroll_details,None,names='scroller',ordinal=2)
        self.__path_scroller = scroller.Scroller(self.__scroll_path,self.__tap_path,names='scroller',ordinal=3)

        app.Agent.__init__(self,frontend,upgrade.Signature(),'eigenbrowser',(self.__list_scroller,self.__details_scroller,self.__path_scroller))

        self[8] = BrowseAgent(self,browser)

        self.add_verb2(1,'browse([],None,role(None,[or([proto(browse)],[proto(oldbrowse)]),singular]))',callback=self.__browse)
        self.add_verb2(4,'cancel([],None,role(from,[concrete,proto(talker),singular]))',self.__cancel_from)

        self.reset_details()
        self.reset_path(1)

    def save_target(self,id):
        self[8].save_target(id)

    def __browse(self,subject,arg):
        target = action.arg_objects(arg)[0]

        if action.is_virtual(target):
            self.__browser.browse(action.crack_virtual(target))
        elif action.is_concrete(target):
            self.__browser.browse(action.crack_concrete(target))

    def __cancel_from(self,subject,arg):
        """ stop doing something when the talker's keys are pressed """
        talker = action.concrete_object(arg)

        for (k,v) in list(self[252].items()):
            masters = set(x.args[2] for x in v.get_property_termlist('master'))
            if any(paths.id2server(m)==talker for m in masters):
                print('cancelling',k,v.args)
                v.rpc_cancel(None)

        return action.nosync_return()

    # The instrument.  Scroller 1 moves the selection, 2 the details and 3 the
    # path.  2 goes from -1 at the top to 1 at the bottom, and 3 from -1 on the
    # left to 1 on the right.

    def __playing(self):
        picross.display_active()
        picross.to_front()

    def __scroll_list(self,d):
        if not d.is_long():
            return

        self.__playing()
        actions = d.as_long()

        if actions&SCROLL_DOWN:
            self.__frontend.move_selection(1)
        if actions&SCROLL_UP:
            self.__frontend.move_selection(-1)
        if actions&SCROLL_TAP:
            self.__frontend.activate_selection()

    def __scroll_details(self,h,v):
        self.__playing()
        self.__frontend.scroll_details((1+v)/2)

    def __scroll_path(self,h,v):
        self.__playing()
        self.__frontend.scroll_path((1+h)/2)

    def __tap_path(self):
        self.__playing()
        self.__frontend.activate_path()

    def reset_details(self):
        self.__details_scroller.reset(1,-1)

    def reset_path(self,position):
        self.__path_scroller.reset(2*position-1,-1)

class Backend(app.Backend,browser_native.c2p):
    name = 'eigenbrowser1'

    def __init__(self):
        browser_native.c2p.__init__(self)
        app.Backend.__init__(self)
        self.__browser = None

    def create(self,frontend):
        self.__browser = models.Browser(frontend)
        agent = Agent(frontend,self.__browser)
        self.__browser.open(agent)
        return (models.Language(frontend),agent)

    def quit(self):
        if self.__browser is not None:
            self.__browser.close()
        app.Backend.quit(self)

    def item_selected(self,item):
        self.__browser.select(item)

    def item_activated(self,item):
        self.__browser.activate(item)

    def path_selected(self,folder):
        self.agent.reset_path(self.__browser.path_position(folder))

    def path_activated(self,folder):
        self.__browser.go_to(folder)

def main():
    return Backend()
