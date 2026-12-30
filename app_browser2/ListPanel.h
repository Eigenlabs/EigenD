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

#ifndef __BROWSER_LISTPANEL__
#define __BROWSER_LISTPANEL__

#include "browser.h"

#include <pigui/look.h>
#include <functional>
#include <vector>

namespace browser
{
    namespace colours
    {
        using namespace pigui::colours;

        // The lights are those of the instrument
        const Colour available(205,60,55);
        const Colour chosen(235,185,30);
        const Colour active(40,170,60);

        const Colour quiet(120,120,120);
        const Colour activated(56,117,215);
        const Colour folder(120,160,205);
    };

    void drawLight(Graphics &g, float x, float centreY, float size, Colour colour);

    struct Item
    {
        int kind;
        String description;
        String name;
        bool current;
    };

    // The folders and files.  Moving the mouse selects one, and clicking uses it.
    class ListPanel: public Component
    {
        public:
            ListPanel();

            // The selection has stayed on an item for a moment
            std::function<void(int)> onSelect;
            std::function<void(int)> onActivate;

            // message is shown if there aren't any items
            void setItems(const std::vector<Item> &items, bool keep);
            void setMessage(const String &message);
            void setTextSize(float points);

            void moveSelection(int step);
            void activateSelection();

            void paint(Graphics &g) override;
            void resized() override;
            bool keyPressed(const KeyPress &key) override;

        private:
            class Content: public Component, public TooltipClient
            {
                public:
                    explicit Content(ListPanel &panel): panel_(panel), points_(11), selected_(0), chosen_(-1), activated_(-1) { setOpaque(true); }

                    float getRowHeight() const;
                    int getRow(float y) const;

                    void paint(Graphics &g) override;
                    void mouseMove(const MouseEvent &e) override;
                    void mouseDrag(const MouseEvent &e) override { mouseMove(e); }
                    void mouseUp(const MouseEvent &e) override;
                    String getTooltip() override;

                    ListPanel &panel_;
                    std::vector<Item> items_;
                    String message_;
                    float points_;
                    int selected_;
                    int chosen_;        // the one which was selected for a moment
                    int activated_;     // the one just used, or -1

                private:
                    struct Columns { float light, folder, description, name, right; };

                    Columns getColumns() const;

                    Point<float> mouse_;
            };

            void layout();
            void select(int item, bool show);
            void settled();
            void flashed();

            Content content_;
            Viewport viewport_;
            TimedCallback settledTimer_;
            TimedCallback flashedTimer_;
    };
};

#endif
