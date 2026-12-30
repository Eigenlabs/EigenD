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

#ifndef __COMMANDER_HISTORYPANEL__
#define __COMMANDER_HISTORYPANEL__

#include "Stave.h"

namespace commander
{
    struct HistoryItem
    {
        HistoryItem(): id(0) {}

        bool failed() const { return status=="failed" || status=="err_msg"; }
        bool message() const { return status=="message"; }

        int id;
        String status;
        std::vector<Word> words;    // if empty, the item is only text
        String text;
        String feedback;
    };

    // What has been played or typed, and EigenD's answers, with the latest at
    // the bottom
    class HistoryPanel: public Component
    {
        public:
            HistoryPanel();

            void add(const HistoryItem &item);
            void clear();
            void setTextSize(float points);
            void setPosition(float position);

            void paint(Graphics &g) override;
            void resized() override;

        private:
            class Content: public Component
            {
                public:
                    Content(): points_(11) { setOpaque(true); }

                    void layout(int width, int minimumHeight);
                    void paint(Graphics &g) override;

                    std::vector<HistoryItem> items_;
                    float points_;

                private:
                    struct Row { float x, y; std::vector<Word> words; };

                    struct Layout
                    {
                        float y, height;
                        std::vector<Row> rows;
                        TextLayout text;
                        float textX, textY;
                    };

                    std::vector<Layout> layouts_;
            };

            // From the end of what can be seen to the latest item.  This stays
            // the same when the size of the panel or the text changes.
            int getHeightBelow() const;
            void update(int below);

            Content content_;
            Viewport viewport_;
    };
};

#endif
