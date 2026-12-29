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

#ifndef __COMMANDER_STAVE__
#define __COMMANDER_STAVE__

#include <pigui/look.h>
#include <vector>

namespace commander
{
    using pigui::fromUtf8;
    using pigui::plainFont;
    using pigui::textWidth;

    namespace colours
    {
        using namespace pigui::colours;

        const Colour letter(62,114,190);
        const Colour note(44,44,44);
        const Colour staveLine(60,60,60);
        const Colour errorLine(204,60,60);
        const Colour message(56,117,215);
        const Colour messageLine(103,150,215);
    };

    Font fixedFont(float points);

    struct Word
    {
        Word(const std::string &m, const std::string &e);

        String music;
        String english;
        bool known;
    };

    // Draws Belcanto words as notes on a stave, with the number of each note
    // above it and perhaps the English for each word below
    class Stave
    {
        public:
            // noteRadius is half of the distance between two lines
            Stave(const Font &font, float noteRadius, bool showEnglish);

            float getHeight() const;
            float getLinesY() const { return numbersHeight_; }
            float getLinesHeight() const { return 8*radius_; }
            float getWidth(const Word &word) const;
            float getWidth(const std::vector<Word> &words) const;
            float getNotesWidth(const String &notes) const { return notes.length()*noteSpacing_; }

            void drawLines(Graphics &g, float x, float y, float width, Colour colour) const;
            void drawWords(Graphics &g, float x, float y, const std::vector<Word> &words, Colour colour) const;
            void drawNotes(Graphics &g, float x, float y, const String &notes, Colour colour) const;

        private:
            Font font_, numberFont_;
            float radius_, noteSpacing_, numbersHeight_, textHeight_;
            bool showEnglish_;
    };
};

#endif
