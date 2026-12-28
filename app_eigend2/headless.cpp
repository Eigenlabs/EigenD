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

/*
 * EigenD without its window, its audio or its MIDI: everything in the app
 * except what needs JUCE.  It starts Python and the backend as the app does,
 * loads a setup, and quits.  The exit status is 0 if that worked.  The audio,
 * MIDI and plugin host agents need JUCE, so there is an alert about them if the
 * setup has any and JUCE was not built.  Large setups take a few minutes.
 *
 *   eigend_headless [setup]
 *
 * It uses an empty home directory of its own, so it doesn't touch your setups.
 */

#include <picross/pic_functor.h>
#include <picross/pic_log.h>
#include <picross/pic_resources.h>
#include <picross/pic_thread.h>
#include <picross/pic_time.h>
#include <piw/piw_tsd.h>

#include <lib_juce/epython.h>

#include "eigend.h"

#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string>

namespace
{
    const unsigned long long second = 1000000ULL;

    struct logger_t
    {
        logger_t(const char *prefix): prefix_(prefix) {}
        bool operator==(const logger_t &o) const { return prefix_==o.prefix_; }
        void operator()(const char *msg) const { printf("%s: %s\n",prefix_.c_str(),msg); fflush(stdout); }
        static pic::f_string_t create(const char *prefix) { return pic::f_string_t::callable(logger_t(prefix)); }
        std::string prefix_;
    };

    struct frontend_t: eigend::p2c_t, virtual pic::tracked_t
    {
        frontend_t(): loads_started_(0), loads_ended_(0), alerts_(0) {}
        ~frontend_t() { tracked_invalidate(); }

        // called on another thread, when there is work for this one
        void service() { work_.up(); }
        void gone() {}
        void winch(const char *msg) { printf("winch: %s\n",msg); }

        void load_started(const char *setup) { ++loads_started_; printf("load started: %s\n",setup); }
        void load_status(const char *msg, unsigned progress) { printf("load status: %s %u\n",msg,progress); }
        void load_ended() { ++loads_ended_; printf("load ended\n"); }
        void setups_changed(const char *file) { printf("setups changed: %s\n",file); }
        void set_latest_release(const char *release) { printf("latest release: %s\n",release); }
        void alert_dialog(const char *klass, const char *label, const char *text) { ++alerts_; printf("alert: %s\n%s\n",label,text); }
        void info_dialog(const char *klass, const char *label, const char *text) { printf("info: %s\n%s\n",label,text); }
        pic::f_string_t make_logger(const char *prefix) { return logger_t::create(prefix); }

        // what the app's message loop does, until a load has ended or the time is up
        bool run(pia::scaffold_gui_t *scaffold, unsigned loads, unsigned seconds)
        {
            unsigned long long end = pic_microtime()+seconds*second;

            while(pic_microtime()<end)
            {
                if(loads && loads_ended_>=loads)
                {
                    return true;
                }

                if(work_.timeddown(second/10))
                {
                    scaffold->process_ctx();
                    fflush(stdout);
                }
            }

            return false;
        }

        pic::semaphore_t work_;
        unsigned loads_started_;
        unsigned loads_ended_;
        unsigned alerts_;
    };

    int fail(const char *what, const std::string &why)
    {
        fprintf(stderr,"FAILED: %s\n%s\n",what,why.c_str());
        return 1;
    }
}

int main(int argc, char **argv)
{
    // the backend only takes a full path
    char setup[PATH_MAX] = "";

    if(argc>1 && !realpath(argv[1],setup))
    {
        return fail("there is no such setup",argv[1]);
    }

    char home[] = "/tmp/eigend-headless-XXXXXX";

    if(!mkdtemp(home) || setenv("HOME",home,1))
    {
        return fail("making a home directory",home);
    }

    pic::mkdir(std::string(home)+"/Library");
    setenv("USER","eigend",0);
    setenv("PI_NOCHECK","1",1); // don't look for new releases

    pic_init_time();
    printf("release root: %s\npython: %s\nhome: %s\n",pic::release_root_dir().c_str(),pic::python_prefix_dir().c_str(),home);

    static frontend_t frontend;
    pia::scaffold_gui_t *scaffold = new pia::scaffold_gui_t(
        pic::notify_t::method(&frontend,&frontend_t::service),
        pic::notify_t::method(&frontend,&frontend_t::gone),
        logger_t::create("eigend"),
        pic::f_string_t::method(&frontend,&frontend_t::winch),
        false,false);

    pia::context_t context = scaffold->context("main",pic::status_t(),logger_t::create("eigend"),"eigend");
    piw::tsd_setcontext(context.entity());

    static epython::PythonInterface python;

    if(!python.py_startup())
    {
        return fail("starting Python",python.last_error());
    }

    // an error must come back as one, not end the program
    epython::PythonBackend missing;

    if(missing.init_python("app_eigend2.no_such_module","main") || missing.last_error().find("ModuleNotFoundError")==std::string::npos)
    {
        return fail("reporting a Python error",missing.last_error());
    }

    // never deleted, because the app doesn't
    epython::PythonBackend *python_backend = new epython::PythonBackend();
    eigend::c2p_t *backend = 0;

    if(python_backend->init_python("app_eigend2.backend","main"))
    {
        backend = (eigend::c2p_t *)python_backend->mediator();
    }

    if(!backend)
    {
        return fail("starting the backend",python_backend->last_error());
    }

    backend->set_args("--noauto --noredirect");
    backend->upgrade_setups();
    backend->initialise(&frontend,scaffold,"","");
    frontend.run(scaffold,0,3);

    piw::term_t setups = backend->get_setups();
    printf("setup groups: %u\n",setups.arity());

    if(setup[0])
    {
        backend->load_setup(setup,false);

        if(!frontend.run(scaffold,1,600))
        {
            return fail("loading a setup",setup);
        }

        // let the setup run for a while
        frontend.run(scaffold,0,5);
    }

    if(!backend->prepare_quit())
    {
        return fail("quitting","a save is in progress");
    }

    backend->quit();
    frontend.run(scaffold,0,1);
    scaffold->shutdown();

    if(frontend.alerts_)
    {
        printf("OK, apart from the alerts above\n");
    }
    else
    {
        printf("OK\n");
    }

    fflush(stdout);
    return 0;
}
