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

#include <lib_juce/epython.h>
#include <piagent/pia_scaffold.h>
#include <picross/pic_functor.h>
#include <picross/pic_resources.h>
#include <picross/pic_time.h>
#include <piw/piw_tsd.h>

// The same as the Workbench
static const int TITLE_HEIGHT = 88;
static const int BORDER = 16;
static const int LOGO_HEIGHT = 60;
static const int LOGO_MARGIN = 31;
static const float CORNER = 6;

static const int STATUS_HEIGHT = 30;
static const int LINE_HEIGHT = 120;
static const float LABEL_POINTS = 11;

// From the edge of a panel to what is in it, so as to be inside its corners
static const int INSET = 5;

namespace
{
    // The contents of the window
    class MainView: public Component
    {
        public:
            MainView(): connected_(false), logo_(ImageFileFormat::loadFrom(commander::logo,commander::logoSize))
            {
                setOpaque(true);
                setWantsKeyboardFocus(true);
                addAndMakeVisible(dictionary_);
                addAndMakeVisible(command_);
                addAndMakeVisible(line_);
                addAndMakeVisible(history_);
            }

            void setStatus(const String &status, bool connected)
            {
                status_ = status;
                connected_ = connected;
                repaint();
            }

            void paint(Graphics &g) override;
            void resized() override;

            // Typing always goes to the command line
            void focusGained(FocusChangeType) override { command_.takeFocus(); }

            commander::DictionaryPanel dictionary_;
            commander::CommandPanel command_;
            commander::LinePanel line_;
            commander::HistoryPanel history_;

        private:
            String status_;
            bool connected_;
            Image logo_;
            Rectangle<int> panels_[3];
    };

    class MainWindow: public DocumentWindow, public commander::p2c_t
    {
        public:
            MainWindow();

            void start(commander::c2p_t *backend);
            void stop() { backend_ = 0; }

            void closeButtonPressed() override { JUCEApplication::getInstance()->systemRequestedQuit(); }
            void resized() override;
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
            // The screen, without the parts used by the system or by the
            // edges of the window
            Rectangle<int> getAvailableArea() const;

            MainView view_;
            commander::c2p_t *backend_;

            std::vector<commander::Word> words_;
            std::vector<commander::Word> entries_;
            commander::HistoryItem item_;
            bool by_word_;
    };

    // Runs EigenD's events on the main thread
    class Events: public MessageListener, virtual public pic::tracked_t
    {
        public:
            explicit Events(const pic::f_string_t &logger):
                scaffold_(pic::notify_t::method(this,&Events::service),pic::notify_t::method(this,&Events::gone),logger,pic::f_string_t::method(this,&Events::winch),false,false)
            {
            }

            ~Events() override { tracked_invalidate(); }

            pia::scaffold_gui_t *scaffold() { return &scaffold_; }

            void handleMessage(const Message &) override { scaffold_.process_ctx(); }

        private:
            void service() { postMessage(new Message()); }
            void gone() {}
            void winch(const char *) {}

            pia::scaffold_gui_t scaffold_;
    };

    class CommanderApp: public JUCEApplication, virtual public pic::tracked_t
    {
        public:
            CommanderApp(): backend_(0), logfile_(0) {}
            ~CommanderApp() override { tracked_invalidate(); }

            const String getApplicationName() override { return "EigenCommander"; }
            const String getApplicationVersion() override { return PI_RELEASE; }
            bool moreThanOneInstanceAllowed() override { return false; }

            void initialise(const String &commandLine) override;
            void shutdown() override;
            void anotherInstanceStarted(const String &) override;

        private:
            void log(const char *message);
            void fail(const String &message);

            // These last until the program ends, as other threads can use them
            Events *events_;
            pia::context_t context_;
            epython::PythonInterface *python_;
            epython::PythonBackend *python_backend_;

            commander::c2p_t *backend_;
            std::unique_ptr<LookAndFeel_V4> look_;
            std::unique_ptr<MainWindow> window_;
            FILE *logfile_;
    };
};

void MainView::resized()
{
    Rectangle<int> area = getLocalBounds();
    area.removeFromTop(TITLE_HEIGHT);
    area.removeFromBottom(STATUS_HEIGHT);
    area.reduce(BORDER,0);

    panels_[0] = area.removeFromTop((area.getHeight()-BORDER)*3/5);
    area.removeFromTop(BORDER);
    panels_[1] = area.removeFromLeft((area.getWidth()-BORDER)/2);
    area.removeFromLeft(BORDER);
    panels_[2] = area;

    dictionary_.setBounds(panels_[0].reduced(INSET));
    history_.setBounds(panels_[2].reduced(INSET));

    Rectangle<int> commands = panels_[1].reduced(INSET);
    line_.setBounds(commands.removeFromBottom(jmin(LINE_HEIGHT,commands.getHeight()/2)));
    command_.setBounds(commands);
}

void MainView::paint(Graphics &g)
{
    using namespace commander;

    g.fillAll(colours::window);

    for(const Rectangle<int> &p: panels_)
    {
        const Rectangle<float> edge = p.toFloat().reduced(1.5f);
        g.setColour(colours::background);
        g.fillRoundedRectangle(edge,CORNER);
        g.setColour(colours::panelEdge);
        g.drawRoundedRectangle(edge,CORNER,3);
    }

    // The picture is twice the size, for screens which can show it
    const int logoWidth = LOGO_HEIGHT*logo_.getWidth()/logo_.getHeight();
    g.setOpacity(1);
    g.drawImage(logo_,Rectangle<int>(getWidth()-LOGO_MARGIN-logoWidth,(TITLE_HEIGHT-LOGO_HEIGHT)/2,logoWidth,LOGO_HEIGHT).toFloat());

    const Font font = plainFont(LABEL_POINTS);
    g.setColour(colours::windowText);
    g.setFont(font);
    g.drawText("Belcanto dictionary",Rectangle<int>(BORDER+INSET,TITLE_HEIGHT-26,200,20),Justification::centredLeft,true);

    const Rectangle<int> label = getLocalBounds().removeFromBottom(STATUS_HEIGHT).withTrimmedRight(BORDER+INSET);
    g.drawText(status_,label,Justification::centredRight,true);

    const Rectangle<float> light = Rectangle<float>(12,12).withCentre(Point<float>(label.getRight()-textWidth(font,status_)-16,(float)label.getCentreY()));
    g.setColour(connected_? Colour(40,190,60): Colour(210,40,40));
    g.fillEllipse(light);
}

MainWindow::MainWindow(): DocumentWindow("EigenCommander",commander::colours::window,DocumentWindow::allButtons,true), backend_(0), by_word_(true)
{
    view_.command_.onCommand = [this](const String &command)
    {
        return backend_ && backend_->execute(command.toStdString());
    };

    setUsingNativeTitleBar(true);
    setContentNonOwned(&view_,false);
    setResizable(true,false);
    setBounds(getAvailableArea());
    setResizeLimits(600,450,10000,10000);
}

void MainWindow::start(commander::c2p_t *backend)
{
    setVisible(true);
    backend_ = backend;
}

Rectangle<int> MainWindow::getAvailableArea() const
{
    const Displays::Display *display = Desktop::getInstance().getDisplays().getDisplayForRect(getScreenBounds());

    if(!display)
        return Rectangle<int>(50,50,1000,700);

    Rectangle<int> area = display->userArea;

    const ComponentPeer *peer = getPeer();
    const ComponentPeer::OptionalBorderSize frame = peer? peer->getFrameSizeIfPresent(): ComponentPeer::OptionalBorderSize();

    // Linux doesn't know the size of the edges until the window has opened, and
    // until then the position is that of the edges
    (frame? *frame: BorderSize<int>(0,0,35,10)).subtractFrom(area);

    return area;
}

void MainWindow::set_window_size(int width, int height)
{
    const Rectangle<int> area = getAvailableArea();
    const Rectangle<int> size = area.withSize(area.getWidth()*jlimit(1,100,width)/100,area.getHeight()*jlimit(1,100,height)/100);

    if(isFullScreen())
        setFullScreen(false);


    setBounds(size.withPosition(getPosition()).constrainedWithin(area));
}

void MainWindow::resized()
{
    DocumentWindow::resized();

    if(backend_ && !isMinimised())
    {
        const Rectangle<int> area = getAvailableArea();
        backend_->window_resized(jlimit(1,100,roundToInt(100.0*getWidth()/jmax(1,area.getWidth()))),jlimit(1,100,roundToInt(100.0*getHeight()/jmax(1,area.getHeight()))));
    }
}

void MainWindow::status_changed(const std::string &text, bool connected)
{
    view_.setStatus(commander::fromUtf8(text),connected);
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

void CommanderApp::fail(const String &message)
{
    log(message.toRawUTF8());
    AlertWindow::showMessageBox(MessageBoxIconType::WarningIcon,"EigenCommander can't start",message);
    setApplicationReturnValue(1);
    quit();
}

void CommanderApp::initialise(const String &commandLine)
{
    look_.reset(new LookAndFeel_V4(LookAndFeel_V4::getLightColourScheme()));
    look_->setColour(ScrollBar::thumbColourId,commander::colours::scrollBar);
    LookAndFeel::setDefaultLookAndFeel(look_.get());

    pic_init_time();

    const pic::f_string_t logger = pic::f_string_t::method(this,&CommanderApp::log);

    events_ = new Events(logger);
    context_ = events_->scaffold()->context("main",pic::status_t(),logger,"eigencommander");
    piw::tsd_setcontext(context_.entity());

    python_ = new epython::PythonInterface();

    if(!python_->py_startup())
    {
        fail(python_->last_error());
        return;
    }

    python_backend_ = new epython::PythonBackend();

    if(!python_backend_->init_python("app_commander.backend","main"))
    {
        fail(python_backend_->last_error());
        return;
    }

    backend_ = (commander::c2p_t *)python_backend_->mediator();

    if(!backend_)
    {
        fail(python_backend_->last_error());
        return;
    }

    backend_->set_args(commandLine.toRawUTF8());

    const std::string logfile = backend_->get_logfile();

    if(!logfile.empty())
        logfile_ = pic::fopen(logfile,"w");

    window_.reset(new MainWindow());

    if(!backend_->initialise(window_.get()))
    {
        // An EigenCommander that JUCE didn't find
        setApplicationReturnValue(1);
        quit();
        return;
    }

    window_->start(backend_);
}

void CommanderApp::shutdown()
{
    if(window_)
    {
        window_->stop();
        backend_->quit();
        window_.reset();
    }

    LookAndFeel::setDefaultLookAndFeel(nullptr);
    look_.reset();
}

void CommanderApp::anotherInstanceStarted(const String &)
{
    if(window_)
    {
        window_->setMinimised(false);
        window_->toFront(true);
    }
}

void CommanderApp::log(const char *message)
{
    FILE *f = logfile_? logfile_: stdout;
    fprintf(f,"%s\n",message);
    fflush(f);
}

START_JUCE_APPLICATION(CommanderApp)
