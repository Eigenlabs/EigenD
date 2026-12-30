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

#ifndef __BROWSER_DETAILSPANEL__
#define __BROWSER_DETAILSPANEL__

#include "ListPanel.h"

namespace browser
{
    struct Detail
    {
        String name;
        String value;
    };

    // Names and values
    class DetailsPanel: public Component
    {
        public:
            DetailsPanel();

            void setDetails(const std::vector<Detail> &details, bool keep);
            void setTextSize(float points);
            void setPosition(float position);

            void paint(Graphics &g) override;
            void resized() override;

        private:
            class Content: public Component
            {
                public:
                    Content(): points_(11), divider_(0) { setOpaque(true); }

                    void layout(int width, int minimumHeight);
                    void paint(Graphics &g) override;

                    std::vector<Detail> details_;
                    float points_;

                private:
                    struct Row { float y, height; TextLayout name, value; };

                    std::vector<Row> rows_;
                    float divider_;
            };

            void layout();

            Content content_;
            Viewport viewport_;
    };
};

#endif
