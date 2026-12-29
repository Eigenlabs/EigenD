/*
 Copyright 2009 Eigenlabs Ltd.  http://www.eigenlabs.com

 This file is part of EigenD.

 EigenD is free software: you can redistribute it and/or modify
 it under the terms of the GNU General Public License as published by
 the Free Software Foundation, either version 3 of the License, or
 (at your option) any later version.

 EigenD is distributed in the hope that it will be useful,
 but WITHOUT ANY WARRANTY; without even the implied warranty of
 MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 GNU General Public License for more details.

 You should have received a copy of the GNU General Public License
 along with EigenD.  If not, see <http://www.gnu.org/licenses/>.
*/

#ifndef __EIGENBROWSER__
#define __EIGENBROWSER__

#include <string>

// How the window (C++) and the agent which talks to EigenD (backend.py) talk
// to each other.  All of these calls are made on the main thread.
//
// Something which can be browsed has a list of items, which can be in folders.
// It can also have details, which are names with values.  Items in the list and
// folders in the path are numbered from 0.

namespace browser
{
    enum
    {
        ITEM_FILE = 0,
        ITEM_FOLDER = 1,
        ITEM_UP = 2         // goes to the folder above
    };

    // Python to C++
    struct p2c_t
    {
        virtual ~p2c_t() { }

        virtual void status_changed(const std::string &text, bool connected) = 0;

        // What is being browsed, or empty
        virtual void set_title(const std::string &title) = 0;

        // The folders to the open one, starting with the top level.  Empty if
        // there is nothing to list.
        virtual void path_begin() = 0;
        virtual void path_folder(const std::string &name) = 0;
        virtual void path_end() = 0;

        // The current item is the one being used, such as the scale being
        // played.  keep is true if this is the same list, with changes.
        virtual void list_begin() = 0;
        virtual void list_item(int kind, const std::string &description, const std::string &name, bool current) = 0;
        virtual void list_end(bool keep) = 0;

        // keep is true if these are the same details, with changes
        virtual void details_begin() = 0;
        virtual void details_item(const std::string &name, const std::string &value) = 0;
        virtual void details_end(bool keep) = 0;

        // What was last said in Belcanto, in English
        virtual void set_words(const std::string &words) = 0;

        // From the instrument.  Positions are from 0 to 1.
        virtual void move_selection(int step) = 0;
        virtual void activate_selection() = 0;
        virtual void scroll_details(float position) = 0;
        virtual void scroll_path(float position) = 0;
        virtual void activate_path() = 0;

        virtual void set_text_size(int points) = 0;

        // Percentages of the screen
        virtual void set_window_size(int width, int height) = 0;
    };

    // C++ to Python
    struct c2p_t
    {
        c2p_t() { }
        virtual ~c2p_t() { }

        virtual void set_args(const char *args) = 0;

        // Empty to log to the standard output
        virtual std::string get_logfile() = 0;

        // False if another EigenBrowser is running
        virtual bool initialise(p2c_t *) = 0;
        virtual void quit() = 0;

        // The selection has stayed on an item for a moment
        virtual void item_selected(int item) = 0;

        // Use an item, or open a folder
        virtual void item_activated(int item) = 0;

        virtual void path_selected(int folder) = 0;
        virtual void path_activated(int folder) = 0;

        virtual void window_resized(int width, int height) = 0;
    };
};

#endif
