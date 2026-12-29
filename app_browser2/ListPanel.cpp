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

#include "ListPanel.h"

static const float MARGIN = 8;
static const int SETTLE_TIME = 500;
static const int FLASH_TIME = 500;

void browser::drawLight(Graphics &g, float x, float centreY, float size, Colour colour)
{
    const Rectangle<float> light(x,centreY-0.5f*size,size,size);
    g.setColour(colour);
    g.fillEllipse(light);
}

static void drawFolder(Graphics &g, const Rectangle<float> &area, bool up)
{
    const float tab = 0.2f*area.getHeight();

    Path p;
    p.addRoundedRectangle(area.withTrimmedTop(tab),1.5f);
    p.addRoundedRectangle(area.withWidth(0.45f*area.getWidth()).withHeight(2.5f*tab),1.5f);
    g.setColour(browser::colours::folder);
    g.fillPath(p);

    if(up)
    {
        const Rectangle<float> a = area.withTrimmedTop(tab);
        g.setColour(browser::colours::background);
        g.drawArrow(Line<float>(a.getCentreX(),a.getBottom()-1.5f,a.getCentreX(),a.getY()+1.5f),1.5f,6,0.45f*a.getHeight());
    }
}

browser::ListPanel::ListPanel(): content_(*this), settledTimer_([this] { settled(); }), flashedTimer_([this] { flashed(); })
{
    setOpaque(true);
    setWantsKeyboardFocus(true);

    viewport_.setViewedComponent(&content_,false);
    viewport_.setScrollBarsShown(true,false);
    viewport_.setWantsKeyboardFocus(false);
    addAndMakeVisible(viewport_);
}

void browser::ListPanel::setItems(const std::vector<Item> &items, bool keep)
{
    content_.items_ = items;

    if(!keep)
    {
        content_.selected_ = 0;
        content_.chosen_ = -1;
        content_.activated_ = -1;
        viewport_.setViewPosition(0,0);
    }

    content_.selected_ = jlimit(0,jmax(0,(int)items.size()-1),content_.selected_);
    layout();

    if(!items.empty())
        settledTimer_.startTimer(SETTLE_TIME);
    else
        settledTimer_.stopTimer();
}

void browser::ListPanel::setMessage(const String &message)
{
    content_.message_ = message;
    content_.repaint();
}

void browser::ListPanel::setTextSize(float points)
{
    content_.points_ = points;
    layout();
}

void browser::ListPanel::select(int item, bool show)
{
    if(item<0 || item>=(int)content_.items_.size())
        return;

    if(item!=content_.selected_)
    {
        content_.selected_ = item;
        content_.repaint();
        settledTimer_.startTimer(SETTLE_TIME);
    }

    if(show)
    {
        const float height = content_.getRowHeight();
        const int top = (int)(item*height);
        const int bottom = (int)std::ceil((item+1)*height);
        const int y = viewport_.getViewPositionY();

        if(top<y)
            viewport_.setViewPosition(0,top);
        else if(bottom>y+viewport_.getHeight())
            viewport_.setViewPosition(0,bottom-viewport_.getHeight());
    }
}

void browser::ListPanel::moveSelection(int step)
{
    if(!content_.items_.empty())
        select(jlimit(0,(int)content_.items_.size()-1,content_.selected_+step),true);
}

void browser::ListPanel::activateSelection()
{
    if(content_.items_.empty())
        return;

    if(content_.items_[content_.selected_].kind==ITEM_FILE)
    {
        content_.activated_ = content_.selected_;
        content_.repaint();
        flashedTimer_.startTimer(FLASH_TIME);
    }

    if(onActivate)
        onActivate(content_.selected_);
}

void browser::ListPanel::settled()
{
    settledTimer_.stopTimer();
    content_.chosen_ = content_.selected_;
    content_.repaint();

    if(onSelect)
        onSelect(content_.selected_);
}

void browser::ListPanel::flashed()
{
    flashedTimer_.stopTimer();
    content_.activated_ = -1;
    content_.repaint();
}

bool browser::ListPanel::keyPressed(const KeyPress &key)
{
    const int page = jmax(1,(int)(viewport_.getHeight()/content_.getRowHeight())-1);
    const int all = (int)content_.items_.size();

    if(key==KeyPress::returnKey)
        activateSelection();
    else if(key==KeyPress::upKey)
        moveSelection(-1);
    else if(key==KeyPress::downKey)
        moveSelection(1);
    else if(key==KeyPress::pageUpKey)
        moveSelection(-page);
    else if(key==KeyPress::pageDownKey)
        moveSelection(page);
    else if(key==KeyPress::homeKey)
        moveSelection(-all);
    else if(key==KeyPress::endKey)
        moveSelection(all);
    else
        return false;

    return true;
}

void browser::ListPanel::layout()
{
    const int height = (int)std::ceil(content_.items_.size()*content_.getRowHeight());
    const int bar = height>viewport_.getHeight()? viewport_.getScrollBarThickness(): 0;
    content_.setSize(jmax(1,viewport_.getWidth()-bar),jmax(1,viewport_.getHeight(),height));
    content_.repaint();
}

void browser::ListPanel::paint(Graphics &g)
{
    g.fillAll(colours::background);
}

void browser::ListPanel::resized()
{
    viewport_.setBounds(getLocalBounds());
    layout();
}

float browser::ListPanel::Content::getRowHeight() const
{
    return 1.7f*pigui::plainFont(points_).getHeight();
}

int browser::ListPanel::Content::getRow(float y) const
{
    const int row = (int)std::floor(y/getRowHeight());
    return row<(int)items_.size()? row: -1;
}

browser::ListPanel::Content::Columns browser::ListPanel::Content::getColumns() const
{
    const Font font = pigui::plainFont(points_);
    const float height = font.getHeight();
    const bool folders = std::any_of(items_.begin(),items_.end(),[](const Item &i) { return i.kind!=ITEM_FILE; });
    const bool names = std::any_of(items_.begin(),items_.end(),[](const Item &i) { return i.name.isNotEmpty(); });

    Columns c;
    c.light = MARGIN+pigui::textWidth(font,String::repeatedString("9",jmax(2,String(items_.size()).length())))+MARGIN;
    c.folder = c.light+height+MARGIN;
    c.description = c.folder+(folders? 1.4f*height+MARGIN: 0);
    c.right = getWidth()-MARGIN;
    c.name = names? c.description+0.65f*(c.right-c.description): c.right+MARGIN;
    return c;
}

void browser::ListPanel::Content::paint(Graphics &g)
{
    g.fillAll(colours::background);

    const Font font = pigui::plainFont(points_);

    if(items_.empty())
    {
        g.setColour(colours::quiet);
        g.setFont(font);
        g.drawFittedText(message_,getLocalBounds().reduced(20),Justification::centred,8);
        return;
    }

    const Columns c = getColumns();
    const float height = getRowHeight();
    const float textHeight = font.getHeight();
    const Rectangle<int> clip = g.getClipBounds();
    const int first = jmax(0,(int)(clip.getY()/height));
    const int last = jmin((int)items_.size()-1,(int)(clip.getBottom()/height));

    for(int i=first; i<=last; i++)
    {
        const Item &item = items_[i];
        const Rectangle<float> row(0,i*height,(float)getWidth(),height);
        const bool activated = i==activated_;
        const Colour text = activated? colours::background: colours::text;

        if(activated || i==selected_)
        {
            g.setColour(activated? colours::activated: colours::selection);
            g.fillRect(row);
        }

        g.setColour(colours::divider.withAlpha(0.6f));
        g.fillRect(row.withTop(row.getBottom()-1));

        g.setFont(i==selected_? font.boldened(): font);
        g.setColour(activated? text: colours::quiet);
        g.drawText(String(i+1),row.withWidth(c.light-MARGIN),Justification::centredRight,false);

        if(item.kind!=ITEM_UP)
            drawLight(g,c.light,row.getCentreY(),0.75f*textHeight,item.current? colours::active: i==chosen_? colours::chosen: colours::available);

        if(item.kind!=ITEM_FILE)
            drawFolder(g,Rectangle<float>(c.folder,row.getCentreY()-0.5f*textHeight,1.3f*textHeight,textHeight),item.kind==ITEM_UP);

        g.setColour(text);
        g.drawText(item.description,row.withLeft(c.description).withRight(c.name-MARGIN),Justification::centredLeft,true);
        g.drawText(item.name,row.withLeft(jmin(c.name,c.right)).withRight(c.right),Justification::centredLeft,true);
    }
}

void browser::ListPanel::Content::mouseMove(const MouseEvent &e)
{
    // The list can also move under the mouse
    if(e.getScreenPosition().toFloat()==mouse_)
        return;

    mouse_ = e.getScreenPosition().toFloat();
    panel_.select(getRow(e.position.y),false);
}

void browser::ListPanel::Content::mouseUp(const MouseEvent &e)
{
    const int row = getRow(e.position.y);

    if(row<0 || !getLocalBounds().contains(e.getPosition()) || !e.mods.isLeftButtonDown())
        return;

    panel_.grabKeyboardFocus();
    panel_.select(row,false);
    panel_.activateSelection();
}

String browser::ListPanel::Content::getTooltip()
{
    const Point<float> p = getMouseXYRelative().toFloat();
    const int row = getRow(p.y);

    if(row<0)
        return String();

    const Columns c = getColumns();
    const Font font = pigui::plainFont(points_).boldened();
    const bool name = p.x>=c.name;
    const String text = name? items_[row].name: items_[row].description;
    const float width = name? c.right-c.name: c.name-MARGIN-c.description;

    return pigui::textWidth(font,text)>width? text: String();
}
