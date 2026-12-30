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

#include "browser.h"
#include "DetailsPanel.h"
#include "ListPanel.h"
#include "Logo.h"
#include "PathPanel.h"

#include <pigui/window.h>

static const float DEFAULT_POINTS = 11;

namespace
{
    // The contents of the window
    class MainView: public pigui::WindowView
    {
        public:
            MainView(): pigui::WindowView(browser::logo,browser::logoSize), points_(DEFAULT_POINTS)
            {
                addAndMakeVisible(list_);
                addAndMakeVisible(details_);
                addAndMakeVisible(path_);
                addAndMakeVisible(words_);
            }

            void setTextSize(float points)
            {
                points_ = points;
                list_.setTextSize(points);
                details_.setTextSize(points);
                path_.setTextSize(points);
                words_.setTextSize(points);
                resized();
                repaint();
            }

            void focusGained(FocusChangeType) override { list_.grabKeyboardFocus(); }

            browser::ListPanel list_;
            browser::DetailsPanel details_;
            browser::PathPanel path_;
            browser::WordsPanel words_;

        protected:
            void layoutPanels(Rectangle<int> area) override;

        private:
            float points_;
            TooltipWindow tooltips_ { this };
    };

    class MainWindow: public pigui::AppWindow, public browser::p2c_t
    {
        public:
            MainWindow();

            void start(browser::c2p_t *backend);
            void stop();

            void focusGained(FocusChangeType) override { view_.list_.grabKeyboardFocus(); }

            void status_changed(const std::string &text, bool connected) override;
            void set_title(const std::string &title) override;
            void path_begin() override;
            void path_folder(const std::string &name) override;
            void path_end() override;
            void list_begin() override;
            void list_item(int kind, const std::string &description, const std::string &name, bool current) override;
            void list_end(bool keep) override;
            void details_begin() override;
            void details_item(const std::string &name, const std::string &value) override;
            void details_end(bool keep) override;
            void set_words(const std::string &words) override;
            void move_selection(int step) override;
            void activate_selection() override;
            void scroll_details(float position) override;
            void scroll_path(float position) override;
            void activate_path() override;
            void set_text_size(int points) override;
            void set_window_size(int width, int height) override;

        private:
            MainView view_;
            browser::c2p_t *backend_;

            StringArray folders_;
            std::vector<browser::Item> items_;
            std::vector<browser::Detail> details_;
    };

    class BrowserApp: public pigui::App<browser::c2p_t,MainWindow>
    {
        public:
            BrowserApp(): App("EigenBrowser","app_browser2.backend") {}
    };
};

void MainView::layoutPanels(Rectangle<int> area)
{
    // Room for three lines of words
    const int bottom = roundToInt(3.2f*pigui::plainFont(points_).getHeight())+2*pigui::INSET;

    Rectangle<int> lower = area.removeFromBottom(jmin(bottom,area.getHeight()/2));
    area.removeFromBottom(pigui::BORDER);

    const int width = (area.getWidth()-pigui::BORDER)/2;

    list_.setBounds(addPanel(area.removeFromLeft(width)));
    details_.setBounds(addPanel(area.withTrimmedLeft(pigui::BORDER)));
    path_.setBounds(addPanel(lower.removeFromLeft(width)));
    words_.setBounds(addPanel(lower.withTrimmedLeft(pigui::BORDER)));
}

MainWindow::MainWindow(): pigui::AppWindow("EigenBrowser"), backend_(0)
{
    view_.list_.onSelect = [this](int item) { if(backend_) backend_->item_selected(item); };
    view_.list_.onActivate = [this](int item) { if(backend_) backend_->item_activated(item); };
    view_.path_.onSelect = [this](int folder) { if(backend_) backend_->path_selected(folder); };
    view_.path_.onActivate = [this](int folder) { if(backend_) backend_->path_activated(folder); };

    setup(view_);
}

void MainWindow::start(browser::c2p_t *backend)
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

void MainWindow::status_changed(const std::string &text, bool connected)
{
    view_.setStatus(pigui::fromUtf8(text),connected);
}

void MainWindow::set_title(const std::string &title)
{
    view_.setLabel(title.empty()? String(): "Browsing "+pigui::fromUtf8(title));
    view_.list_.setMessage(title.empty()? "Nothing is being browsed.\n\nTo browse something, play or type a phrase such as\neigenbrowser hey scale manager scale browse": "There is nothing to choose here.");
}

void MainWindow::path_begin()
{
    folders_.clear();
}

void MainWindow::path_folder(const std::string &name)
{
    folders_.add(pigui::fromUtf8(name));
}

void MainWindow::path_end()
{
    view_.path_.setFolders(folders_);
}

void MainWindow::list_begin()
{
    items_.clear();
}

void MainWindow::list_item(int kind, const std::string &description, const std::string &name, bool current)
{
    items_.push_back({kind,pigui::fromUtf8(description),pigui::fromUtf8(name),current});
}

void MainWindow::list_end(bool keep)
{
    view_.list_.setItems(items_,keep);
}

void MainWindow::details_begin()
{
    details_.clear();
}

void MainWindow::details_item(const std::string &name, const std::string &value)
{
    details_.push_back({pigui::fromUtf8(name),pigui::fromUtf8(value)});
}

void MainWindow::details_end(bool keep)
{
    view_.details_.setDetails(details_,keep);
}

void MainWindow::set_words(const std::string &words)
{
    view_.words_.setWords(pigui::fromUtf8(words));
}

void MainWindow::move_selection(int step)
{
    view_.list_.moveSelection(step);
}

void MainWindow::activate_selection()
{
    view_.list_.activateSelection();
}

void MainWindow::scroll_details(float position)
{
    view_.details_.setPosition(position);
}

void MainWindow::scroll_path(float position)
{
    view_.path_.setPosition(position);
}

void MainWindow::activate_path()
{
    view_.path_.activateSelection();
}

void MainWindow::set_text_size(int points)
{
    view_.setTextSize((float)points);
}

void MainWindow::set_window_size(int width, int height)
{
    setSizeOnScreen(width,height);
}

START_JUCE_APPLICATION(BrowserApp)
