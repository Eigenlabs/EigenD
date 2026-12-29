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

#ifndef __BROWSER_PATHPANEL__
#define __BROWSER_PATHPANEL__

#include "ListPanel.h"

namespace browser
{
    // The folders to the one which is open.  Moving the mouse selects one, and
    // clicking opens it.
    class PathPanel: public Component
    {
        public:
            PathPanel(): points_(11), selected_(0) { setOpaque(true); }

            std::function<void(int)> onSelect;
            std::function<void(int)> onActivate;

            void setFolders(const StringArray &folders);
            void setTextSize(float points);
            void setPosition(float position);
            void activateSelection();

            void paint(Graphics &g) override;
            void mouseMove(const MouseEvent &e) override;
            void mouseUp(const MouseEvent &e) override;

        private:
            std::vector<Rectangle<float>> getBoxes() const;
            int getFolder(Point<float> p) const;

            StringArray folders_;
            float points_;
            int selected_;
    };

    // What was last said in Belcanto
    class WordsPanel: public Component
    {
        public:
            WordsPanel(): points_(11) { setOpaque(true); }

            void setWords(const String &words) { words_ = words; repaint(); }
            void setTextSize(float points) { points_ = points; repaint(); }

            void paint(Graphics &g) override;

        private:
            String words_;
            float points_;
    };
};

#endif
