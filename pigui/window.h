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

#ifndef __PIGUI_WINDOW__
#define __PIGUI_WINDOW__

#include "look.h"

#include <lib_juce/epython.h>
#include <piagent/pia_scaffold.h>
#include <picross/pic_functor.h>
#include <picross/pic_resources.h>
#include <picross/pic_time.h>
#include <piw/piw_tsd.h>

#include <functional>
#include <memory>
#include <vector>

// What EigenCommander and EigenBrowser share: how their windows look, and how
// they start the Python which talks to EigenD.  app.py and language.py have the
// other side.  Each program has one source file which uses this.

namespace pigui
{
    // The same as the Workbench
    const int TITLE_HEIGHT = 88;
    const int BORDER = 16;
    const int LOGO_HEIGHT = 60;
    const int LOGO_MARGIN = 31;
    const float CORNER = 6;

    const int STATUS_HEIGHT = 30;
    const float LABEL_POINTS = 11;

    // From the edge of a panel to what is in it, so as to be inside its corners
    const int INSET = 5;

    // The size a window opens with, unless the setup has one for it
    const int DEFAULT_WIDTH = 1000;
    const int DEFAULT_HEIGHT = 700;

    // The contents of a window: a black border with the logo at the top and the
    // status at the bottom, and white panels with rounded corners
    class WindowView: public Component
    {
        public:
            WindowView(const void *logo, int logoSize): connected_(false), logo_(ImageFileFormat::loadFrom(logo,(size_t)logoSize))
            {
                setOpaque(true);
                setWantsKeyboardFocus(true);
            }

            void setStatus(const String &status, bool connected)
            {
                status_ = status;
                connected_ = connected;
                repaint();
            }

            // What is written above the panels
            void setLabel(const String &label)
            {
                label_ = label;
                repaint();
            }

            void resized() override
            {
                Rectangle<int> area = getLocalBounds();
                area.removeFromTop(TITLE_HEIGHT);
                area.removeFromBottom(STATUS_HEIGHT);
                area.reduce(BORDER,0);

                panels_.clear();
                layoutPanels(area);
            }

            void paint(Graphics &g) override
            {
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
                const Rectangle<int> logo(getWidth()-LOGO_MARGIN-logoWidth,(TITLE_HEIGHT-LOGO_HEIGHT)/2,logoWidth,LOGO_HEIGHT);
                g.setOpacity(1);
                g.drawImage(logo_,logo.toFloat());

                const Font font = plainFont(LABEL_POINTS);
                g.setColour(colours::windowText);
                g.setFont(font);
                g.drawText(label_,Rectangle<int>(BORDER+INSET,TITLE_HEIGHT-26,jmax(0,logo.getX()-2*BORDER),20),Justification::centredLeft,true);

                const Rectangle<int> status = getLocalBounds().removeFromBottom(STATUS_HEIGHT).withTrimmedRight(BORDER+INSET);
                g.drawText(status_,status,Justification::centredRight,true);

                const Rectangle<float> light = Rectangle<float>(12,12).withCentre(Point<float>(status.getRight()-textWidth(font,status_)-16,(float)status.getCentreY()));
                g.setColour(connected_? colours::connected: colours::disconnected);
                g.fillEllipse(light);
            }

        protected:
            virtual void layoutPanels(Rectangle<int> area) = 0;

            // Add a panel, and get the part of it to put things in
            Rectangle<int> addPanel(const Rectangle<int> &panel)
            {
                panels_.push_back(panel);
                return panel.reduced(INSET);
            }

        private:
            String status_;
            String label_;
            bool connected_;
            Image logo_;
            std::vector<Rectangle<int>> panels_;
    };

    class AppWindow: public DocumentWindow
    {
        public:
            explicit AppWindow(const String &name): DocumentWindow(name,colours::window,DocumentWindow::allButtons,true) {}

            void closeButtonPressed() override { JUCEApplication::getInstance()->systemRequestedQuit(); }

            void resized() override
            {
                DocumentWindow::resized();
                reportSize();
            }

        protected:
            void setup(WindowView &view)
            {
                setUsingNativeTitleBar(true);
                setContentNonOwned(&view,false);
                setResizable(true,false);
                const Rectangle<int> area = getAvailableArea();
                setBounds(area.withSizeKeepingCentre(DEFAULT_WIDTH,DEFAULT_HEIGHT).constrainedWithin(area));
                setResizeLimits(600,450,10000,10000);
            }

            void reportSize()
            {
                if(onResize && !isMinimised())
                {
                    const Rectangle<int> area = getAvailableArea();
                    onResize(jlimit(1,100,roundToInt(100.0*getWidth()/jmax(1,area.getWidth()))),jlimit(1,100,roundToInt(100.0*getHeight()/jmax(1,area.getHeight()))));
                }
            }

            // Percentages of the screen
            void setSizeOnScreen(int width, int height)
            {
                const Rectangle<int> area = getAvailableArea();
                const Rectangle<int> size = area.withSize(area.getWidth()*jlimit(1,100,width)/100,area.getHeight()*jlimit(1,100,height)/100);

                if(isFullScreen())
                    setFullScreen(false);

                setBounds(size.withPosition(getPosition()).constrainedWithin(area));
            }

            // Called with the new size, as percentages of the screen
            std::function<void(int,int)> onResize;

        private:
            // The screen, without the parts used by the system or by the
            // edges of the window
            Rectangle<int> getAvailableArea() const
            {
                const Displays::Display *display = Desktop::getInstance().getDisplays().getDisplayForRect(getScreenBounds());

                if(!display)
                    return Rectangle<int>(50,50,1000,700);

                Rectangle<int> area = display->userArea;

                const ComponentPeer *peer = getPeer();
                const ComponentPeer::OptionalBorderSize frame = peer? peer->getFrameSizeIfPresent(): ComponentPeer::OptionalBorderSize();

                // Linux doesn't know the size of the edges until the window has
                // opened, and until then the position is that of the edges
                (frame? *frame: BorderSize<int>(0,0,35,10)).subtractFrom(area);

                return area;
            }
    };

    // Runs EigenD's events on the main thread
    class Events: public MessageListener, virtual public pic::tracked_t
    {
        public:
            Events(const pic::f_string_t &logger):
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

    // The program.  BACKEND is the calls from C++ to Python, and WINDOW is an
    // AppWindow which has start(BACKEND *) and stop(), and the calls from Python.
    template <class BACKEND, class WINDOW> class App: public JUCEApplication, virtual public pic::tracked_t
    {
        public:
            // module is the Python module, whose main() returns the BACKEND
            App(const char *name, const char *module): name_(name), module_(module), events_(0), python_(0), python_backend_(0), backend_(0), logfile_(0) {}
            ~App() override { tracked_invalidate(); }

            const String getApplicationName() override { return name_; }
            const String getApplicationVersion() override { return PI_RELEASE; }
            bool moreThanOneInstanceAllowed() override { return false; }

            void initialise(const String &commandLine) override
            {
                look_.reset(new LookAndFeel_V4(LookAndFeel_V4::getLightColourScheme()));
                look_->setColour(ScrollBar::thumbColourId,colours::scrollBar);
                LookAndFeel::setDefaultLookAndFeel(look_.get());

                pic_init_time();

                const pic::f_string_t logger = pic::f_string_t::method(this,&App::log);

                events_ = new Events(logger);
                context_ = events_->scaffold()->context("main",pic::status_t(),logger,name_.toLowerCase().toRawUTF8());
                piw::tsd_setcontext(context_.entity());

                python_ = new epython::PythonInterface();

                if(!python_->py_startup())
                {
                    fail(python_->last_error());
                    return;
                }

                python_backend_ = new epython::PythonBackend();

                if(!python_backend_->init_python(module_,"main"))
                {
                    fail(python_backend_->last_error());
                    return;
                }

                backend_ = (BACKEND *)python_backend_->mediator();

                if(!backend_)
                {
                    fail(python_backend_->last_error());
                    return;
                }

                backend_->set_args(commandLine.toRawUTF8());

                const std::string logfile = backend_->get_logfile();

                if(!logfile.empty())
                    logfile_ = pic::fopen(logfile,"w");

                window_.reset(new WINDOW());

                if(!backend_->initialise(window_.get()))
                {
                    // One is already running, which JUCE didn't find
                    setApplicationReturnValue(1);
                    quit();
                    return;
                }

                window_->start(backend_);
            }

            void shutdown() override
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

            void anotherInstanceStarted(const String &) override
            {
                if(window_)
                {
                    window_->setMinimised(false);
                    window_->toFront(true);
                }
            }

        private:
            void log(const char *message)
            {
                FILE *f = logfile_? logfile_: stdout;
                fprintf(f,"%s\n",message);
                fflush(f);
            }

            void fail(const String &message)
            {
                log(message.toRawUTF8());
                AlertWindow::showMessageBox(MessageBoxIconType::WarningIcon,name_+" can't start",message);
                setApplicationReturnValue(1);
                quit();
            }

            const String name_;
            const char *module_;

            // These last until the program ends, as other threads can use them
            Events *events_;
            pia::context_t context_;
            epython::PythonInterface *python_;
            epython::PythonBackend *python_backend_;

            BACKEND *backend_;
            std::unique_ptr<LookAndFeel_V4> look_;
            std::unique_ptr<WINDOW> window_;
            FILE *logfile_;
    };
};

#endif
