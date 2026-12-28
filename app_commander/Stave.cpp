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

#include "Stave.h"

Font commander::plainFont(float points)
{
    return Font(FontOptions().withPointHeight(points));
}

Font commander::fixedFont(float points)
{
    return Font(FontOptions(Font::getDefaultMonospacedFontName(),points,Font::plain).withPointHeight(points));
}

float commander::textWidth(const Font &font, const String &text)
{
    return GlyphArrangement::getStringWidth(font,text);
}

String commander::fromUtf8(const std::string &text)
{
    return String::fromUTF8(text.c_str());
}

void commander::paintPanelEdge(Graphics &g, Rectangle<int> area)
{
    g.setColour(colours::panelEdge);
    g.fillRect(area.removeFromLeft(2));
    g.fillRect(area.removeFromBottom(2));
}

commander::Word::Word(const std::string &m, const std::string &e): music(fromUtf8(m).removeCharacters("!")), english(fromUtf8(e)), known(e!="***")
{
    // Something typed which isn't in the dictionary, and so has no notes
    if(!known && !music.containsOnly("12345678"))
    {
        english = music;
        music = String();
    }
}

commander::Stave::Stave(const Font &font, float noteRadius, bool showEnglish):
    font_(font), numberFont_(font.withPointHeight(jmin(0.75f*font.getHeightInPoints(),2.5f*noteRadius+3))), radius_(noteRadius), noteSpacing_(5*noteRadius),
    numbersHeight_(jmax(numberFont_.getHeight(),2.5f*noteRadius)), textHeight_(font.getHeight()), showEnglish_(showEnglish)
{
}

float commander::Stave::getHeight() const
{
    // the stem of note 5 ends 11 radii below the top line
    return numbersHeight_+11*radius_+(showEnglish_? textHeight_: 0);
}

float commander::Stave::getWidth(const Word &word) const
{
    float width = getNotesWidth(word.music);

    if(showEnglish_)
        width = jmax(width,textWidth(font_,word.english)+radius_);

    // a gap of one note between words
    return width+noteSpacing_;
}

float commander::Stave::getWidth(const std::vector<Word> &words) const
{
    float width = 0;

    for(const Word &w: words)
        width += getWidth(w);

    return width;
}

void commander::Stave::drawLines(Graphics &g, float x, float y, float width, Colour colour) const
{
    g.setColour(colour);

    for(int i=0; i<5; i++)
        g.fillRect(x,y+numbersHeight_+2*i*radius_-0.5f,width,1.0f);
}

void commander::Stave::drawNotes(Graphics &g, float x, float y, const String &notes, Colour colour) const
{
    const float top = y+numbersHeight_;
    const float stem = 7*radius_;
    const float thickness = jmax(1.0f,0.25f*radius_);

    g.setColour(colour);

    for(int i=0; i<notes.length(); i++)
    {
        const int note = jlimit(1,8,(int)(notes[i]-'0'));
        const float centre = x+(i+0.5f)*noteSpacing_;

        const float noteY = top+(9-note)*radius_;

        g.fillEllipse(centre-radius_,noteY-radius_,2*radius_,2*radius_);

        if(note>4)
            g.fillRect(centre-radius_,noteY,thickness,stem);
        else
            g.fillRect(centre+radius_-thickness,noteY-stem,thickness,stem);

        // stems go up to the right of the number
        g.setFont(numberFont_);
        g.drawText(notes.substring(i,i+1),Rectangle<float>(centre-2.5f*radius_,top-radius_-numberFont_.getHeight(),3*radius_,numberFont_.getHeight()),Justification::centred,false);
    }
}

void commander::Stave::drawWords(Graphics &g, float x, float y, const std::vector<Word> &words, Colour colour) const
{
    const float textY = y+numbersHeight_+11*radius_;

    for(const Word &w: words)
    {
        const float width = getWidth(w);
        const Colour c = w.known? colour: colours::error;

        drawNotes(g,x,y,w.music,c);

        if(showEnglish_)
        {
            g.setColour(c);
            g.setFont(font_);
            g.drawText(w.english,Rectangle<float>(x+radius_,textY,width+radius_,textHeight_),Justification::centredLeft,false);
        }

        x += width;
    }
}
