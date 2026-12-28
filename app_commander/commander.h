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

#ifndef __EIGENCOMMANDER__
#define __EIGENCOMMANDER__

#include <string>

// How the window (C++) and the agent which talks to EigenD (backend.py) talk
// to each other.  All of these calls are made on the main thread.
//
// Music is a string of notes with a ! at the front, such as "!734".  A word
// which isn't in the Belcanto dictionary has "***" for its English, and if it
// was typed, what was typed is where its music would be.

namespace commander
{
    // Python to C++
    struct p2c_t
    {
        virtual ~p2c_t() { }

        virtual void status_changed(const std::string &text, bool connected) = 0;

        // The line being played: its words, then the notes of the next word.
        // possible is false if no word starts with those notes.
        virtual void line_begin() = 0;
        virtual void line_word(const std::string &music, const std::string &english) = 0;
        virtual void line_end(const std::string &notes, bool possible) = 0;

        virtual void dictionary_begin(bool by_word) = 0;
        virtual void dictionary_entry(const std::string &music, const std::string &english) = 0;
        virtual void dictionary_end() = 0;

        // An item of the history: words, or text if there are none.  An item
        // with the same id as an earlier one replaces it.
        virtual void history_begin(int id, const std::string &status) = 0;
        virtual void history_word(const std::string &music, const std::string &english) = 0;
        virtual void history_end(const std::string &text, const std::string &feedback) = 0;
        virtual void history_clear() = 0;

        // Positions are from 0 (left or top) to 1 (right or bottom)
        virtual void scroll_dictionary(float position) = 0;
        virtual void scroll_history(float position) = 0;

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

        // False if another EigenCommander is running
        virtual bool initialise(p2c_t *) = 0;
        virtual void quit() = 0;

        // Send a command to EigenD.  False if not connected to it.
        virtual bool execute(const std::string &command) = 0;

        virtual void window_resized(int width, int height) = 0;
    };
};

#endif
