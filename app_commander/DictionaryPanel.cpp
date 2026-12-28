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

#include "DictionaryPanel.h"

static const float MARGIN = 8;

static float staveRadius(const Font &font)
{
    return 0.16f*font.getHeight();
}

commander::DictionaryPanel::DictionaryPanel()
{
    setOpaque(true);
    viewport_.setViewedComponent(&content_,false);
    viewport_.setScrollBarsShown(false,true);
    viewport_.setWantsKeyboardFocus(false);
    addAndMakeVisible(viewport_);
}

void commander::DictionaryPanel::setEntries(const std::vector<Word> &entries, bool byWord)
{
    if(byWord!=content_.byWord_)
        viewport_.setViewPosition(0,0);

    content_.entries_ = entries;
    content_.byWord_ = byWord;
    update();
}

void commander::DictionaryPanel::setTextSize(float points)
{
    content_.points_ = points;
    update();
}

void commander::DictionaryPanel::setPosition(float position)
{
    viewport_.setViewPositionProportionately(position,0);
}

void commander::DictionaryPanel::update()
{
    content_.layout(viewport_.getHeight()-viewport_.getScrollBarThickness(),viewport_.getWidth());
    content_.repaint();
}

void commander::DictionaryPanel::paint(Graphics &g)
{
    g.fillAll(colours::background);
    paintPanelEdge(g,getLocalBounds());
}

void commander::DictionaryPanel::resized()
{
    viewport_.setBounds(getLocalBounds().withTrimmedLeft(2).withTrimmedBottom(2));
    update();
}

void commander::DictionaryPanel::Content::layout(int height, int minimumWidth)
{
    items_.clear();
    dividers_.clear();

    const Font font = plainFont(points_);
    const Stave stave(font,staveRadius(font),false);
    const float rowHeight = stave.getHeight()+0.3f*font.getHeight();

    // The same for all of the words, so that the English lines up, unless some
    // are very long
    int notes = 3;
    for(const Word &w: entries_)
        notes = jmax(notes,w.music.length());
    staveWidth_ = stave.getNotesWidth(String::repeatedString("1",jmin(notes,6)));

    float x = MARGIN, y = MARGIN, columnWidth = 0;
    String letter;

    const auto newColumn = [&]
    {
        if(y<=MARGIN)
            return;

        x += columnWidth+MARGIN;
        dividers_.push_back(x);
        x += MARGIN;
        y = MARGIN;
        columnWidth = 0;
    };

    for(size_t i=0; i<entries_.size(); i++)
    {
        const Word &w = entries_[i];
        const String first = w.english.substring(0,1).toLowerCase();
        const bool newLetter = byWord_ && first!=letter && CharacterFunctions::isLetter(first[0]);

        // Keep a letter with its first word
        if(y+rowHeight*(newLetter? 2: 1)>height)
            newColumn();

        if(newLetter)
        {
            letter = first;
            items_.push_back({-1,letter,x,y});
            y += rowHeight;
        }

        items_.push_back({(int)i,String(),x,y});
        columnWidth = jmax(columnWidth,jmax(staveWidth_,stave.getNotesWidth(w.music))+MARGIN+textWidth(font,w.english));
        y += rowHeight;
    }

    newColumn();
    setSize(jmax(minimumWidth,roundToInt(x)),jmax(1,height));
}

void commander::DictionaryPanel::Content::paint(Graphics &g)
{
    g.fillAll(colours::background);

    const Rectangle<float> clip = g.getClipBounds().toFloat();
    const Font font = plainFont(points_);
    const Font letterFont = plainFont(2.5f*points_);
    const Stave stave(font,staveRadius(font),false);
    const float rowHeight = stave.getHeight()+0.3f*font.getHeight();

    g.setColour(colours::divider);
    for(float d: dividers_)
        g.fillRect(d,0.0f,1.0f,(float)getHeight());

    for(size_t i=0; i<items_.size(); i++)
    {
        const Item &item = items_[i];

        if(item.x>clip.getRight())
            break;

        if(item.entry<0)
        {
            g.setColour(colours::letter);
            g.setFont(letterFont);
            g.drawText(item.letter,Rectangle<float>(item.x,item.y,100,rowHeight),Justification::centredLeft,false);
            continue;
        }

        const Word &w = entries_[item.entry];
        const float width = jmax(staveWidth_,stave.getNotesWidth(w.music));
        const float textX = item.x+width+MARGIN;

        if(textX+textWidth(font,w.english)<clip.getX())
            continue;

        stave.drawLines(g,item.x,item.y,width,colours::staveLine);
        stave.drawNotes(g,item.x,item.y,w.music,colours::note);

        g.setColour(colours::text);
        g.setFont(font);
        g.drawText(w.english,Rectangle<float>(textX,item.y+stave.getLinesY(),1000,stave.getLinesHeight()),Justification::centredLeft,false);
    }
}
