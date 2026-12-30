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

#include "DetailsPanel.h"

static const float MARGIN = 8;

static TextLayout wrap(const String &text, const Font &font, Justification justification, float width)
{
    AttributedString s;
    s.append(text,font,browser::colours::text);
    s.setJustification(justification);

    TextLayout layout;
    layout.createLayout(s,width);
    return layout;
}

browser::DetailsPanel::DetailsPanel()
{
    setOpaque(true);
    viewport_.setViewedComponent(&content_,false);
    viewport_.setScrollBarsShown(true,false);
    viewport_.setWantsKeyboardFocus(false);
    addAndMakeVisible(viewport_);
}

void browser::DetailsPanel::setDetails(const std::vector<Detail> &details, bool keep)
{
    content_.details_ = details;

    if(!keep)
        viewport_.setViewPosition(0,0);

    layout();
}

void browser::DetailsPanel::setTextSize(float points)
{
    content_.points_ = points;
    layout();
}

void browser::DetailsPanel::setPosition(float position)
{
    viewport_.setViewPositionProportionately(0,position);
}

void browser::DetailsPanel::layout()
{
    content_.layout(viewport_.getWidth()-viewport_.getScrollBarThickness(),viewport_.getHeight());
    content_.repaint();
}

void browser::DetailsPanel::paint(Graphics &g)
{
    g.fillAll(colours::background);
}

void browser::DetailsPanel::resized()
{
    viewport_.setBounds(getLocalBounds());
    layout();
}

void browser::DetailsPanel::Content::layout(int width, int minimumHeight)
{
    rows_.clear();

    const Font font = pigui::plainFont(points_);
    const float gap = 0.35f*font.getHeight();
    float nameWidth = 0;

    for(const Detail &d: details_)
        nameWidth = jmax(nameWidth,pigui::textWidth(font,d.name));

    // A little extra, as the width of a line is rounded
    nameWidth = jmin(nameWidth+2,jmax(20.0f,0.5f*width-2*MARGIN));
    divider_ = nameWidth+2*MARGIN;

    float y = 0;

    for(const Detail &d: details_)
    {
        Row r;
        r.y = y;
        r.name = wrap(d.name,font,Justification::topRight,nameWidth);
        r.value = wrap(d.value,font,Justification::topLeft,jmax(20.0f,width-divider_-2*MARGIN));
        r.height = jmax(font.getHeight(),r.name.getHeight(),r.value.getHeight())+2*gap;
        y += r.height;
        rows_.push_back(r);
    }

    setSize(jmax(1,width),jmax(1,minimumHeight,(int)std::ceil(y)));
}

void browser::DetailsPanel::Content::paint(Graphics &g)
{
    g.fillAll(colours::background);

    const Rectangle<int> clip = g.getClipBounds();
    const float gap = 0.35f*pigui::plainFont(points_).getHeight();

    for(const Row &r: rows_)
    {
        if(r.y>clip.getBottom() || r.y+r.height<clip.getY())
            continue;

        g.setColour(colours::divider.withAlpha(0.6f));
        g.fillRect(0.0f,r.y+r.height-1,(float)getWidth(),1.0f);
        g.fillRect(divider_,r.y,1.0f,r.height);

        r.name.draw(g,Rectangle<float>(MARGIN,r.y+gap,divider_-2*MARGIN,r.height));
        r.value.draw(g,Rectangle<float>(divider_+MARGIN,r.y+gap,getWidth()-divider_-MARGIN,r.height));
    }
}
