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

#ifndef __COMMANDER_COMMANDPANEL__
#define __COMMANDER_COMMANDPANEL__

#include "Stave.h"
#include <functional>

namespace commander
{
    // Where commands are typed.  Those already sent are above the one being
    // typed, and the up and down keys bring them back.
    class CommandPanel: public Component
    {
        public:
            CommandPanel();

            // Sends a command, and returns false if that isn't possible
            std::function<bool(const String &)> onCommand;

            void print(const String &line);
            void takeFocus() { input_.grabKeyboardFocus(); }

            void paint(Graphics &g) override;
            void resized() override;

        private:
            class Input: public TextEditor
            {
                public:
                    explicit Input(CommandPanel &panel): panel_(panel) {}
                    bool keyPressed(const KeyPress &key) override;

                private:
                    CommandPanel &panel_;
            };

            class Output: public TextEditor
            {
                public:
                    explicit Output(CommandPanel &panel): panel_(panel) {}
                    bool keyPressed(const KeyPress &key) override;

                private:
                    CommandPanel &panel_;
            };

            void setup(TextEditor &editor);
            void send();
            void recall(int step);

            Output output_;
            Input input_;
            StringArray lines_;
            StringArray commands_;
            String pending_;
            int recalled_;
    };

    // The line being played, as notes
    class LinePanel: public Component
    {
        public:
            LinePanel(): possible_(true) { setOpaque(true); }

            void setLine(const std::vector<Word> &words, const String &notes, bool possible);

            void paint(Graphics &g) override;

        private:
            std::vector<Word> words_;
            String notes_;
            bool possible_;
    };
};

#endif
