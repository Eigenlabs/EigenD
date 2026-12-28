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

#include "HistoryPanel.h"

static const size_t MAX_ITEMS = 50;
static const float MARGIN = 10;
static const float INDENT = 25;

static commander::Stave historyStave(const Font &font)
{
    return commander::Stave(font,0.2f*font.getHeight(),true);
}

static TextLayout wrap(const String &text, const Font &font, Colour colour, float width)
{
    AttributedString s;
    s.append(text,font,colour);

    TextLayout layout;
    layout.createLayout(s,width);
    return layout;
}

commander::HistoryPanel::HistoryPanel()
{
    setOpaque(true);
    viewport_.setViewedComponent(&content_,false);
    viewport_.setScrollBarsShown(true,false);
    viewport_.setWantsKeyboardFocus(false);
    addAndMakeVisible(viewport_);
}

void commander::HistoryPanel::add(const HistoryItem &item)
{
    std::vector<HistoryItem> &items = content_.items_;

    for(HistoryItem &i: items)
    {
        if(i.id==item.id)
        {
            i = item;
            update(false);
            return;
        }
    }

    items.push_back(item);

    if(items.size()>MAX_ITEMS)
        items.erase(items.begin());

    update(true);
}

void commander::HistoryPanel::clear()
{
    content_.items_.clear();
    update(true);
}

void commander::HistoryPanel::setTextSize(float points)
{
    content_.points_ = points;
    update(false);
}

void commander::HistoryPanel::setPosition(float position)
{
    viewport_.setViewPositionProportionately(0,position);
}

void commander::HistoryPanel::update(bool showLatest)
{
    // Stay at the same distance from the latest item
    const int below = showLatest? 0: jmax(0,content_.getHeight()-viewport_.getViewPositionY()-viewport_.getHeight());

    content_.layout(viewport_.getWidth()-viewport_.getScrollBarThickness(),viewport_.getHeight());
    content_.repaint();
    viewport_.setViewPosition(0,content_.getHeight()-viewport_.getHeight()-below);
}

void commander::HistoryPanel::paint(Graphics &g)
{
    g.fillAll(colours::background);
    paintPanelEdge(g,getLocalBounds());
}

void commander::HistoryPanel::resized()
{
    viewport_.setBounds(getLocalBounds().withTrimmedLeft(2).withTrimmedBottom(2));
    update(false);
}

void commander::HistoryPanel::Content::layout(int width, int minimumHeight)
{
    layouts_.clear();

    const Font font = plainFont(points_);
    const Stave stave = historyStave(font);
    const float gap = 0.5f*font.getHeight();
    const float available = jmax(50.0f,width-2*MARGIN);
    float total = MARGIN;

    for(const HistoryItem &item: items_)
    {
        Layout l;
        l.y = total;

        float y = total;

        if(!item.words.empty())
        {
            // Leave space for the status, which follows the last word
            const float statusWidth = textWidth(font,item.status)+MARGIN;
            Row row { MARGIN, y, {} };
            float x = row.x;

            for(const Word &w: item.words)
            {
                const float wordWidth = stave.getWidth(w);

                if(!row.words.empty() && x+wordWidth+statusWidth>MARGIN+available)
                {
                    l.rows.push_back(row);
                    y += stave.getHeight();
                    row = Row { MARGIN+INDENT, y, {} };
                    x = row.x;
                }

                row.words.push_back(w);
                x += wordWidth;
            }

            l.rows.push_back(row);
            y += stave.getHeight();
        }

        const String text = item.words.empty()? (item.feedback.isEmpty()? item.text: item.text+"\n"+item.feedback): item.feedback;

        l.textX = MARGIN;
        l.textY = y;

        if(text.isNotEmpty())
        {
            const Colour colour = item.words.empty() && item.failed()? colours::error: colours::text;
            l.text = wrap(text,font,colour,available);
            y += l.text.getHeight();
        }

        l.height = y-l.y;
        total = y+gap;
        layouts_.push_back(l);
    }

    // The latest item is at the bottom even if there are only a few
    const int height = jmax(minimumHeight,roundToInt(total));

    for(Layout &l: layouts_)
    {
        const float move = height-total;
        l.y += move;
        l.textY += move;
        for(Row &r: l.rows)
            r.y += move;
    }

    setSize(jmax(1,width),jmax(1,height));
}

void commander::HistoryPanel::Content::paint(Graphics &g)
{
    g.fillAll(colours::background);

    const Rectangle<int> clip = g.getClipBounds();
    const Font font = plainFont(points_);
    const Stave stave = historyStave(font);

    for(size_t i=0; i<layouts_.size(); i++)
    {
        const HistoryItem &item = items_[i];
        const Layout &l = layouts_[i];

        if(l.y>clip.getBottom() || l.y+l.height<clip.getY())
            continue;

        const Colour noteColour = item.failed()? colours::error: item.message()? colours::message: colours::note;
        const Colour lineColour = item.failed()? colours::errorLine: item.message()? colours::messageLine: colours::staveLine;

        for(const Row &r: l.rows)
        {
            const float width = stave.getWidth(r.words);
            stave.drawLines(g,r.x,r.y,width,lineColour);
            stave.drawWords(g,r.x,r.y,r.words,noteColour);

            if(&r==&l.rows.back() && item.status!="err_msg")
            {
                g.setColour(item.failed()? colours::error: colours::text);
                g.setFont(font);
                g.drawText(item.status,Rectangle<float>(r.x+width+MARGIN,r.y+stave.getLinesY(),200,stave.getLinesHeight()),Justification::centredLeft,false);
            }
        }

        l.text.draw(g,Rectangle<float>(l.textX,l.textY,l.text.getWidth(),l.text.getHeight()));
    }
}
