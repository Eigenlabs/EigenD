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

#ifndef __PIGUI_LOOK__
#define __PIGUI_LOOK__

#include <lib_juce/juce.h>
#include <string>

// The colours and text of EigenCommander and EigenBrowser

namespace pigui
{
    namespace colours
    {
        const Colour window(0,0,0);
        const Colour windowText(255,255,255);
        const Colour background(255,255,255);
        const Colour panelEdge(219,219,219);
        const Colour scrollBar(174,174,174);
        const Colour divider(204,204,204);
        const Colour text(0,0,0);
        const Colour selection(183,215,255);
        const Colour error(204,33,33);
        const Colour connected(40,190,60);
        const Colour disconnected(210,40,40);
    };

    inline Font plainFont(float points)
    {
        return Font(FontOptions().withPointHeight(points));
    }

    inline float textWidth(const Font &font, const String &text)
    {
        return GlyphArrangement::getStringWidth(font,text);
    }

    inline String fromUtf8(const std::string &text)
    {
        return String::fromUTF8(text.c_str());
    }
};

#endif
