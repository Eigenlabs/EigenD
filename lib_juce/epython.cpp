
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


#ifdef _WIN32  
#ifdef _DEBUG
#define __REDEF_DEBUG__
#undef _DEBUG
#pragma message ("Undef _DEBUG") 
#endif
#endif

#define PY_SSIZE_T_CLEAN
#include <Python.h>

#ifdef __REDEF_DEBUG__
#define _DEBUG
#undef __REDEF_DEBUG__
#pragma message ("redefine _DEBUG")
#endif

#include "epython.h"
#include <picross/pic_resources.h>
#include <picross/pic_thread.h>
#include <iostream>

namespace
{
    // holds the interpreter lock, on any thread
    struct lock_t
    {
        lock_t(): state_(PyGILState_Ensure()) {}
        ~lock_t() { PyGILState_Release(state_); }
        PyGILState_STATE state_;
    };

    // owns a reference
    struct ref_t
    {
        ref_t(PyObject *o): object_(o) {}
        ~ref_t() { Py_XDECREF(object_); }
        operator PyObject *() const { return object_; }
        PyObject *give() { PyObject *o = object_; object_ = 0; return o; }

        private:
            ref_t(const ref_t &);
            ref_t &operator=(const ref_t &);
            PyObject *object_;
    };

    // Clear the current exception, and return it with its traceback.  This is
    // not PyErr_Print, which would exit the program for a SystemExit
    std::string take_error()
    {
        ref_t exception(PyErr_GetRaisedException());

        if(!exception)
        {
            return "unknown Python error";
        }

        ref_t module(PyImport_ImportModule("traceback"));
        ref_t lines(module ? PyObject_CallMethod(module,"format_exception","O",(PyObject *)exception) : 0);
        ref_t empty(lines ? PyUnicode_FromString("") : 0);
        ref_t text(empty ? PyUnicode_Join(empty,lines) : 0);
        ref_t bytes(text ? PyUnicode_AsEncodedString(text,"utf-8","backslashreplace") : 0);
        std::string error = Py_TYPE((PyObject *)exception)->tp_name;

        if(bytes)
        {
            error = PyBytes_AsString(bytes);
        }

        PyErr_Clear();
        return error;
    }

    bool add_path(const std::string &dir)
    {
        PyObject *path = PySys_GetObject("path"); // borrowed
        ref_t entry(PyUnicode_DecodeFSDefault(dir.c_str()));
        return path && entry && PyList_Insert(path,0,entry)==0;
    }

    PyStatus configure(PyConfig *config, int argc, char **argv)
    {
        PyStatus status;
        std::string home = pic::python_prefix_dir();

        // work out nothing from the user's environment: Python's library is in
        // home, whatever other versions of Python there are
        if(PyStatus_Exception(status = PyConfig_SetBytesString(config,&config->home,home.c_str()))) return status;
        if(PyStatus_Exception(status = PyConfig_SetString(config,&config->executable,L""))) return status;

        if(argc)
        {
            if(PyStatus_Exception(status = PyConfig_SetBytesArgv(config,argc,argv))) return status;
        }

        // as Py_Initialize does.  EigenD needs Python to ignore SIGPIPE
        config->install_signal_handlers = 1;

        // don't write in the application
        config->write_bytecode = 0;

        // the apps don't shut Python down, so nothing would write a buffer
        // which isn't full.  The programs do, and may write a lot
        config->configure_c_stdio = argc ? 1 : 0;
        config->buffered_stdio = argc ? 1 : 0;

        return Py_InitializeFromConfig(config);
    }

    // On success, this thread holds the interpreter lock
    bool start(int argc, char **argv, std::string &error)
    {
        pic_init_dll_path();

        // Use UTF-8 whatever the locale is.  There is no locale in the
        // environment of an app which is started from the Finder
        PyPreConfig preconfig;
        PyPreConfig_InitIsolatedConfig(&preconfig);
        preconfig.utf8_mode = 1;

        PyStatus status = Py_PreInitialize(&preconfig);

        if(!PyStatus_Exception(status))
        {
            PyConfig config;
            PyConfig_InitIsolatedConfig(&config);
            status = configure(&config,argc,argv);
            PyConfig_Clear(&config);
        }

        if(PyStatus_Exception(status))
        {
            error = "Can't start Python " PY_VERSION " from ";
            error += pic::python_prefix_dir();

            if(status.err_msg)
            {
                error += ": ";
                error += status.err_msg;
            }

            return false;
        }

        std::string root = pic::release_root_dir()+pic::platform_seperator();

        if(!add_path(root+"modules") || !add_path(root+"bin"))
        {
            error = take_error();
            return false;
        }

        return true;
    }

    PyObject *call(const char *module, const char *method)
    {
        ref_t m(PyImport_ImportModule(module));
        return m ? PyObject_CallMethod(m,method,NULL) : 0;
    }
}

bool epython::PythonInterface::py_startup()
{
    if(!start(0,0,last_error_))
    {
        std::cerr << last_error_ << std::endl;
        return false;
    }

    thread_ = PyEval_SaveThread();
    return true;
}

void epython::PythonInterface::py_shutdown()
{
    if(!thread_)
        return;

    PyEval_RestoreThread((PyThreadState *)thread_);
    thread_ = 0;
    Py_FinalizeEx();
}

epython::PythonBackend::~PythonBackend()
{
    if(object_ && Py_IsInitialized())
    {
        lock_t lock;
        Py_DECREF((PyObject *)object_);
    }
}

bool epython::PythonBackend::init_python(const char *module, const char *method)
{
    if(!Py_IsInitialized())
        return false;

    lock_t lock;
    ref_t object(call(module,method));

    if(!object)
    {
        last_error_ = take_error();
        std::cerr << last_error_ << std::endl;
        return false;
    }

    Py_XDECREF((PyObject *)object_);
    object_ = object.give();
    return true;
}

void *epython::PythonBackend::mediator()
{
    if(!object_ || !Py_IsInitialized())
        return 0;

    lock_t lock;
    ref_t capsule(PyObject_CallMethod((PyObject *)object_,"mediator",NULL));
    void *m = capsule ? PyCapsule_GetPointer(capsule,"mediator") : 0;

    if(!m)
    {
        last_error_ = take_error();
        std::cerr << last_error_ << std::endl;
    }

    return m;
}

int epython::run(int argc, char **argv, const char *module, const char *method)
{
    std::string error;

    if(!start(argc,argv,error))
    {
        std::cerr << error << std::endl;
        return 1;
    }

    int status = 0;

    {
        ref_t result(call(module,method));

        if(!result)
        {
            // this exits, with the right status, if the program called sys.exit
            PyErr_Print();
            status = 1;
        }
    }

    if(Py_FinalizeEx()<0 && !status)
    {
        status = 120; // as python does
    }

    return status;
}
