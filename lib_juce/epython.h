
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

#ifndef __EPYTHON__
#define __EPYTHON__

#include <string>

#include "epython_exports.h"

namespace epython
{
    // The Python interpreter.  There is one of these in a program.
    class EPYTHON_DECLSPEC_CLASS PythonInterface
    {
        public:
            PythonInterface(): thread_(0) {}

            // Start Python, and let any thread use it.  If this fails, last_error() says why
            bool py_startup();
            void py_shutdown();

            std::string last_error() { return last_error_; }

        private:
            PythonInterface(const PythonInterface &);
            PythonInterface &operator=(const PythonInterface &);

            void *thread_;
            std::string last_error_;
    };

    // A Python object which implements the C++ interface that mediator() returns
    class EPYTHON_DECLSPEC_CLASS PythonBackend
    {
        public:
            PythonBackend(): object_(0) {}
            ~PythonBackend();

            // Create the object, by calling method in module
            bool init_python(const char *module,const char *method);
            void *mediator();

            std::string last_error() { return last_error_; }

        private:
            PythonBackend(const PythonBackend &);
            PythonBackend &operator=(const PythonBackend &);

            void *object_;
            std::string last_error_;
    };

    // The whole of a program written in Python: calls method in module, and
    // returns the exit status
    EPYTHON_DECLSPEC_FUNC(int) run(int argc, char **argv, const char *module, const char *method);
};

#endif
