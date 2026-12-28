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

#ifndef __COMMANDER_DICTIONARYPANEL__
#define __COMMANDER_DICTIONARYPANEL__

#include "Stave.h"

namespace commander
{
    // The Belcanto dictionary, in columns
    class DictionaryPanel: public Component
    {
        public:
            DictionaryPanel();

            void setEntries(const std::vector<Word> &entries, bool byWord);
            void setTextSize(float points);
            void setPosition(float position);

            void paint(Graphics &g) override;
            void resized() override;

        private:
            class Content: public Component
            {
                public:
                    Content(): byWord_(true), points_(11), staveWidth_(0) { setOpaque(true); }

                    void layout(int height, int minimumWidth);
                    void paint(Graphics &g) override;

                    std::vector<Word> entries_;
                    bool byWord_;
                    float points_;

                private:
                    // A letter if entry is negative
                    struct Item { int entry; String letter; float x, y; };

                    std::vector<Item> items_;
                    std::vector<float> dividers_;
                    float staveWidth_;
            };

            void update();

            Content content_;
            Viewport viewport_;
    };
};

#endif
