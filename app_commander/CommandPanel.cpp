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

#include "CommandPanel.h"

static const float COMMAND_POINTS = 13;
static const float LINE_POINTS = 16;
static const float LINE_RADIUS = 5;     // smaller if there isn't room
static const int MAX_LINES = 500;

commander::CommandPanel::CommandPanel(): output_(*this), input_(*this), recalled_(0)
{
    setOpaque(true);

    setup(output_);
    output_.setMultiLine(true,true);
    output_.setReadOnly(true);
    output_.setCaretVisible(false);

    setup(input_);
    input_.setTitle("Command");

    print("eigencommander command line");
}

void commander::CommandPanel::setup(TextEditor &editor)
{
    editor.setFont(fixedFont(COMMAND_POINTS));
    editor.setColour(TextEditor::backgroundColourId,Colours::transparentBlack);
    editor.setColour(TextEditor::outlineColourId,Colours::transparentBlack);
    editor.setColour(TextEditor::focusedOutlineColourId,Colours::transparentBlack);
    editor.setColour(TextEditor::textColourId,colours::text);
    editor.setColour(TextEditor::highlightColourId,colours::selection);
    editor.setColour(TextEditor::highlightedTextColourId,colours::text);
    editor.setColour(CaretComponent::caretColourId,colours::text);
    editor.setBorder(BorderSize<int>(0));
    editor.setIndents(0,2);
    addAndMakeVisible(editor);
}

void commander::CommandPanel::print(const String &line)
{
    lines_.add(line);

    if(lines_.size()>MAX_LINES)
        lines_.removeRange(0,lines_.size()-MAX_LINES);

    output_.setText(lines_.joinIntoString("\n"),false);
    resized();
}

void commander::CommandPanel::send()
{
    const String command = input_.getText().trim();

    if(command.isEmpty())
        return;

    commands_.add(command);
    recalled_ = 0;
    input_.clear();
    print("> "+command);

    if(onCommand && !onCommand(command))
        print("not connected to a Belcanto Interpreter");
}

void commander::CommandPanel::recall(int step)
{
    // 0 is the line being typed, and 1 the last command
    const int which = jlimit(0,commands_.size(),recalled_+step);

    if(which==recalled_)
        return;

    if(recalled_==0)
        pending_ = input_.getText();

    recalled_ = which;
    input_.setText(which==0? pending_: commands_[commands_.size()-which],false);
    input_.moveCaretToEnd();
}

bool commander::CommandPanel::Input::keyPressed(const KeyPress &key)
{
    if(key==KeyPress::returnKey)
    {
        panel_.send();
        return true;
    }

    if(key==KeyPress::escapeKey)
    {
        clear();
        panel_.recalled_ = 0;
        return true;
    }

    if(key==KeyPress::upKey || key==KeyPress::downKey)
    {
        panel_.recall(key==KeyPress::upKey? 1: -1);
        return true;
    }

    return TextEditor::keyPressed(key);
}

bool commander::CommandPanel::Output::keyPressed(const KeyPress &key)
{
    if(TextEditor::keyPressed(key))
        return true;

    // Type into the command line even if the text above it was clicked last
    if(key.getTextCharacter()>=' ' || key==KeyPress::returnKey || key==KeyPress::upKey || key==KeyPress::downKey)
    {
        panel_.input_.grabKeyboardFocus();
        return panel_.input_.keyPressed(key);
    }

    return false;
}

void commander::CommandPanel::paint(Graphics &g)
{
    g.fillAll(colours::background);

    g.setColour(colours::text);
    g.setFont(input_.getFont());
    g.drawText(">",input_.getBounds().withX(8).withWidth(20),Justification::centredLeft,false);
}

void commander::CommandPanel::resized()
{
    Rectangle<int> area = getLocalBounds().reduced(8,4);

    if(area.isEmpty())
        return;

    const int lineHeight = roundToInt(input_.getFont().getHeight())+4;

    input_.setBounds(area.removeFromBottom(lineHeight).withTrimmedLeft(roundToInt(textWidth(input_.getFont(),"> "))));

    // The text sits on top of the command line until it fills the panel
    output_.setBounds(area.withHeight(1));
    output_.setBounds(area.removeFromBottom(jmin(area.getHeight(),output_.getTextHeight()+4)));

    // Only a caret which moves makes it scroll
    output_.setCaretPosition(0);
    output_.moveCaretToEnd();
}

void commander::LinePanel::setLine(const std::vector<Word> &words, const String &notes, bool possible)
{
    words_ = words;
    notes_ = notes;
    possible_ = possible;
    repaint();
}

void commander::LinePanel::paint(Graphics &g)
{
    g.fillAll(colours::background);

    const float scale = jlimit(0.5f,1.0f,getHeight()/Stave(plainFont(LINE_POINTS),LINE_RADIUS,true).getHeight());
    const Stave stave(plainFont(LINE_POINTS*scale),LINE_RADIUS*scale,true);
    const float wordsWidth = stave.getWidth(words_);
    const float width = wordsWidth+stave.getNotesWidth(notes_);
    const float y = jmax(0.0f,0.5f*(getHeight()-stave.getHeight()));

    // Show the end of a line which is too long
    const float x = jmin(10.0f,0.9f*getWidth()-width);

    stave.drawLines(g,0,y,getWidth(),colours::staveLine);
    stave.drawWords(g,x,y,words_,colours::note);
    stave.drawNotes(g,x+wordsWidth,y,notes_,possible_? colours::note: colours::error);

    // between this and the command line above
    g.setColour(colours::panelEdge);
    g.fillRect(0,0,getWidth(),2);
}
