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

#include "commander.h"
#include "CommandPanel.h"
#include "DictionaryPanel.h"
#include "HistoryPanel.h"
#include "Logo.h"

#include <pigui/window.h>

static const int LINE_HEIGHT = 120;

namespace
{
    // The contents of the window
    class MainView: public pigui::WindowView
    {
        public:
            MainView(): pigui::WindowView(commander::logo,commander::logoSize)
            {
                setLabel("Belcanto dictionary");
                addAndMakeVisible(dictionary_);
                addAndMakeVisible(command_);
                addAndMakeVisible(line_);
                addAndMakeVisible(history_);
            }

            // Typing always goes to the command line
            void focusGained(FocusChangeType) override { command_.takeFocus(); }

            commander::DictionaryPanel dictionary_;
            commander::CommandPanel command_;
            commander::LinePanel line_;
            commander::HistoryPanel history_;

        protected:
            void layoutPanels(Rectangle<int> area) override;
    };

    class MainWindow: public pigui::AppWindow, public commander::p2c_t
    {
        public:
            MainWindow();

            void start(commander::c2p_t *backend);
            void stop();

            void focusGained(FocusChangeType) override { view_.command_.takeFocus(); }

            void status_changed(const std::string &text, bool connected) override;
            void line_begin() override;
            void line_word(const std::string &music, const std::string &english) override;
            void line_end(const std::string &notes, bool possible) override;
            void dictionary_begin(bool by_word) override;
            void dictionary_entry(const std::string &music, const std::string &english) override;
            void dictionary_end() override;
            void history_begin(int id, const std::string &status) override;
            void history_word(const std::string &music, const std::string &english) override;
            void history_end(const std::string &text, const std::string &feedback) override;
            void history_clear() override;
            void scroll_dictionary(float position) override;
            void scroll_history(float position) override;
            void set_text_size(int points) override;
            void set_window_size(int width, int height) override;

        private:
            MainView view_;
            commander::c2p_t *backend_;

            std::vector<commander::Word> words_;
            std::vector<commander::Word> entries_;
            commander::HistoryItem item_;
            bool by_word_;
    };

    class CommanderApp: public pigui::App<commander::c2p_t,MainWindow>
    {
        public:
            CommanderApp(): App("EigenCommander","app_commander.backend") {}
    };
};

void MainView::layoutPanels(Rectangle<int> area)
{
    dictionary_.setBounds(addPanel(area.removeFromTop((area.getHeight()-pigui::BORDER)*3/5)));
    area.removeFromTop(pigui::BORDER);

    Rectangle<int> commands = addPanel(area.removeFromLeft((area.getWidth()-pigui::BORDER)/2));
    line_.setBounds(commands.removeFromBottom(jmin(LINE_HEIGHT,commands.getHeight()/2)));
    command_.setBounds(commands);

    area.removeFromLeft(pigui::BORDER);
    history_.setBounds(addPanel(area));
}

MainWindow::MainWindow(): pigui::AppWindow("EigenCommander"), backend_(0), by_word_(true)
{
    view_.command_.onCommand = [this](const String &command)
    {
        return backend_ && backend_->execute(command.toStdString());
    };

    setup(view_);
}

void MainWindow::start(commander::c2p_t *backend)
{
    setVisible(true);
    backend_ = backend;
    onResize = [this](int width, int height) { backend_->window_resized(width,height); };
    reportSize();
}

void MainWindow::stop()
{
    onResize = nullptr;
    backend_ = 0;
}

void MainWindow::set_window_size(int width, int height)
{
    setSizeOnScreen(width,height);
}

void MainWindow::status_changed(const std::string &text, bool connected)
{
    view_.setStatus(pigui::fromUtf8(text),connected);
}

void MainWindow::line_begin()
{
    words_.clear();
}

void MainWindow::line_word(const std::string &music, const std::string &english)
{
    words_.push_back(commander::Word(music,english));
}

void MainWindow::line_end(const std::string &notes, bool possible)
{
    view_.line_.setLine(words_,commander::fromUtf8(notes),possible);
}

void MainWindow::dictionary_begin(bool by_word)
{
    by_word_ = by_word;
    entries_.clear();
}

void MainWindow::dictionary_entry(const std::string &music, const std::string &english)
{
    entries_.push_back(commander::Word(music,english));
}

void MainWindow::dictionary_end()
{
    view_.dictionary_.setEntries(entries_,by_word_);
}

void MainWindow::history_begin(int id, const std::string &status)
{
    item_ = commander::HistoryItem();
    item_.id = id;
    item_.status = commander::fromUtf8(status);
}

void MainWindow::history_word(const std::string &music, const std::string &english)
{
    item_.words.push_back(commander::Word(music,english));
}

void MainWindow::history_end(const std::string &text, const std::string &feedback)
{
    item_.text = commander::fromUtf8(text);
    item_.feedback = commander::fromUtf8(feedback);
    view_.history_.add(item_);
}

void MainWindow::history_clear()
{
    view_.history_.clear();
}

void MainWindow::scroll_dictionary(float position)
{
    view_.dictionary_.setPosition(position);
}

void MainWindow::scroll_history(float position)
{
    view_.history_.setPosition(position);
}

void MainWindow::set_text_size(int points)
{
    view_.dictionary_.setTextSize((float)points);
    view_.history_.setTextSize((float)points);
}

START_JUCE_APPLICATION(CommanderApp)
