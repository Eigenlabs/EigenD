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

#include "PathPanel.h"

static const float MARGIN = 8;
static const float LINK = 14;

void browser::PathPanel::setFolders(const StringArray &folders)
{
    folders_ = folders;
    selected_ = jmax(0,folders.size()-1);
    repaint();
}

void browser::PathPanel::setTextSize(float points)
{
    points_ = points;
    repaint();
}

void browser::PathPanel::setPosition(float position)
{
    selected_ = jlimit(0,jmax(0,folders_.size()-1),roundToInt(position*(folders_.size()-1)));
    repaint();
}

void browser::PathPanel::activateSelection()
{
    if(!folders_.isEmpty() && onActivate)
        onActivate(selected_);
}

std::vector<Rectangle<float>> browser::PathPanel::getBoxes() const
{
    // Bold text is the widest
    const Font font = pigui::plainFont(points_).boldened();
    const float height = jmin(getHeight()-4.0f,1.9f*font.getHeight());
    std::vector<Rectangle<float>> boxes;
    float x = MARGIN;

    for(const String &f: folders_)
    {
        const float width = pigui::textWidth(font,f)+font.getHeight()+2.5f*MARGIN;
        boxes.push_back(Rectangle<float>(x,0.5f*(getHeight()-height),width,height));
        x += width+LINK;
    }

    // If there isn't room for them all, show the end or as far as the selection
    const float extra = x-LINK+MARGIN-getWidth();

    if(extra>0)
    {
        const float move = jmin(extra,jmax(0.0f,boxes[selected_].getX()-MARGIN));
        for(Rectangle<float> &b: boxes)
            b.translate(-move,0);
    }

    return boxes;
}

int browser::PathPanel::getFolder(Point<float> p) const
{
    const std::vector<Rectangle<float>> boxes = getBoxes();

    for(size_t i=0; i<boxes.size(); i++)
        if(boxes[i].contains(p))
            return (int)i;

    return -1;
}

void browser::PathPanel::mouseMove(const MouseEvent &e)
{
    const int folder = getFolder(e.position);

    if(folder>=0 && folder!=selected_)
    {
        selected_ = folder;
        repaint();
        if(onSelect)
            onSelect(folder);
    }
}

void browser::PathPanel::mouseUp(const MouseEvent &e)
{
    const int folder = getFolder(e.position);

    if(folder<0 || !e.mods.isLeftButtonDown())
        return;

    selected_ = folder;
    repaint();
    activateSelection();
}

void browser::PathPanel::paint(Graphics &g)
{
    g.fillAll(colours::background);

    const Font font = pigui::plainFont(points_);
    const std::vector<Rectangle<float>> boxes = getBoxes();

    for(size_t i=0; i<boxes.size(); i++)
    {
        const Rectangle<float> &b = boxes[i];
        const bool open = i+1==boxes.size();
        const bool selected = (int)i==selected_;

        if(!open)
        {
            g.setColour(colours::divider);
            g.fillRect(b.getRight(),b.getCentreY()-1,LINK,2.0f);
        }

        g.setColour(selected? colours::selection: colours::background);
        g.fillRoundedRectangle(b,4);
        g.setColour(colours::scrollBar);
        g.drawRoundedRectangle(b.reduced(0.5f),4,1);

        drawLight(g,b.getX()+MARGIN,b.getCentreY(),0.75f*font.getHeight(),open? colours::active: selected? colours::chosen: colours::available);

        g.setColour(colours::text);
        g.setFont(selected? font.boldened(): font);
        g.drawText(folders_[(int)i],b.withLeft(b.getX()+1.5f*MARGIN+0.75f*font.getHeight()),Justification::centredLeft,false);
    }
}

void browser::WordsPanel::paint(Graphics &g)
{
    g.fillAll(colours::background);
    g.setColour(colours::text);
    g.setFont(pigui::plainFont(points_));
    g.drawFittedText(words_,getLocalBounds().reduced((int)MARGIN,2),Justification::centredLeft,3);
}
