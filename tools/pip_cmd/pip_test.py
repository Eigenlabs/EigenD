#!/usr/bin/env python3
#
# Copyright 2009 Eigenlabs Ltd.  http://www.eigenlabs.com
#
# This file is part of EigenD.
#
# EigenD is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# EigenD is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with EigenD.  If not, see <http://www.gnu.org/licenses/>.
#


import contextlib
import gc
import importlib.util
import io
import os
import shlex
import subprocess
import sys
import sysconfig
import tempfile
import threading
import time
import unittest

sys.path.insert(0,os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pip_cmd import pip

test_spec = """
    {{{
    #include <iostream>
    #include <string>
    #include <sstream>
    #include <cstring>

    struct Msg
    {
        Msg() { rep<<std::fixed; rep.precision(5); }
        Msg &operator<<(void (*manipulator)(const Msg &)) { manipulator(*this); return *this; }
        template <class D> Msg &operator<<(const D &d) { rep<<d; return *this; }
        template <class D> Msg &operator<<(D &d) { rep<<d; return *this; }

        std::ostringstream rep;
    };

    struct Reporter
    {
        virtual ~Reporter() {}
        virtual void report(const std::string &msg) { std::cout << "reporter default report: " << msg << std::endl; }
    };

    static Reporter *reporter__;
    static void set_reporter(Reporter *r) { reporter__ = r; }
    static Reporter *get_reporter() { return reporter__; }
    static void report(const std::string &msg) { if(reporter__) reporter__->report(msg); }
    inline void msg_report(const Msg &m) { report(m.rep.str()); }

    static short function_s(short arg) { Msg()<<arg<<msg_report; return arg; }
    static int function_i(int arg) { Msg()<<arg<<msg_report; return arg; }
    static long function_l(long arg) { Msg()<<arg<<msg_report; return arg; }
    static long long function_ll(long long arg) { Msg()<<arg<<msg_report; return arg; }
    static unsigned short function_us(unsigned short arg) { Msg()<<arg<<msg_report; return arg; }
    static unsigned int function_ui(unsigned int arg) { Msg()<<arg<<msg_report; return arg; }
    static unsigned long function_ul(unsigned long arg) { Msg()<<arg<<msg_report; return arg; }
    static unsigned long long function_ull(unsigned long long arg) { Msg()<<arg<<msg_report; return arg; }
    static unsigned function_u(unsigned arg) { Msg()<<arg<<msg_report; return arg; }
    static bool function_b(bool arg) { Msg()<<arg<<msg_report; return arg; }
    static double function_d(double arg) { Msg()<<arg<<msg_report; return arg; }
    static float function_f(float arg) { Msg()<<arg<<msg_report; return arg; }
    static std::string function_stdstr1(std::string arg) { Msg()<<arg<<msg_report; return arg; }
    static std::string function_stdstr2(const std::string &arg) { Msg()<<arg<<msg_report; return arg; }
    static std::string function_bytes1(std::string arg) { Msg()<<arg.size()<<msg_report; return arg; }
    static std::string function_bytes2(const std::string &arg) { Msg()<<arg.size()<<msg_report; return arg; }
    static unsigned function_length(const std::string &arg) { return arg.size(); }
    static std::string function_badtext() { return "\\xff\\xfe"; }
    static const char *function_cstr(const char *arg) { Msg()<<arg<<msg_report; return strdup(arg); }

    struct TestClass1
    {
        TestClass1(int v): value_(v) {}

        std::string __repr__() { return "TestClass1 repr"; }
        const char *__str__() { return "TestClass1 str"; }
        long __hash__() { return value_; }
        int __cmp__(TestClass1 *t) { return value_-t->value_; }
        int __call__(int v) { return v+1; }

        short function_s(short arg) { Msg()<<arg<<msg_report; return arg; }
        int function_i(int arg) { Msg()<<arg<<msg_report; return arg; }
        long function_l(long arg) { Msg()<<arg<<msg_report; return arg; }
        long long function_ll(long long arg) { Msg()<<arg<<msg_report; return arg; }
        unsigned short function_us(unsigned short arg) { Msg()<<arg<<msg_report; return arg; }
        unsigned int function_ui(unsigned int arg) { Msg()<<arg<<msg_report; return arg; }
        unsigned long function_ul(unsigned long arg) { Msg()<<arg<<msg_report; return arg; }
        unsigned long long function_ull(unsigned long long arg) { Msg()<<arg<<msg_report; return arg; }
        unsigned function_u(unsigned arg) { Msg()<<arg<<msg_report; return arg; }
        bool function_b(bool arg) { Msg()<<arg<<msg_report; return arg; }
        double function_d(double arg) { Msg()<<arg<<msg_report; return arg; }
        float function_f(float arg) { Msg()<<arg<<msg_report; return arg; }
        std::string function_stdstr1(std::string arg) { Msg()<<arg<<msg_report; return arg; }
        std::string function_stdstr2(const std::string &arg) { Msg()<<arg<<msg_report; return arg; }
        const char *function_cstr(const char *arg) { Msg()<<arg<<msg_report; return strdup(arg); }

        int value_;
    };

    struct TestClass2
    {
        TestClass2(int v): value_(v) {}
        virtual ~TestClass2() {}

        std::string myrepr() { return "TestClass2 repr"; }
        const char *mystr() { return "TestClass2 str"; }
        long myhash() { return value_; }
        int mycmp(const TestClass2 &t) { return value_-t.value_; }
        float mycall(float v1,float v2) { return v1+v2; }

        virtual short vfunction_s(short arg) { Msg()<<arg<<msg_report; return arg; }
        virtual int vfunction_i(int arg) { Msg()<<arg<<msg_report; return arg; }
        virtual long vfunction_l(long arg) { Msg()<<arg<<msg_report; return arg; }
        virtual long long vfunction_ll(long long arg) { Msg()<<arg<<msg_report; return arg; }
        virtual unsigned short vfunction_us(unsigned short arg) { Msg()<<arg<<msg_report; return arg; }
        virtual unsigned int vfunction_ui(unsigned int arg) { Msg()<<arg<<msg_report; return arg; }
        virtual unsigned long vfunction_ul(unsigned long arg) { Msg()<<arg<<msg_report; return arg; }
        virtual unsigned long long vfunction_ull(unsigned long long arg) { Msg()<<arg<<msg_report; return arg; }
        virtual unsigned vfunction_u(unsigned arg) { Msg()<<arg<<msg_report; return arg; }
        virtual bool vfunction_b(bool arg) { Msg()<<arg<<msg_report; return arg; }
        virtual double vfunction_d(double arg) { Msg()<<arg<<msg_report; return arg; }
        virtual float vfunction_f(float arg) { Msg()<<arg<<msg_report; return arg; }
        virtual std::string vfunction_stdstr1(std::string arg) { Msg()<<arg<<msg_report; return arg; }
        virtual std::string vfunction_stdstr2(const std::string &arg) { Msg()<<arg<<msg_report; return arg; }
        virtual const char *vfunction_cstr(const char *arg) { Msg()<<arg<<msg_report; return strdup(arg); }

        short function_s(short arg) { return vfunction_s(arg); }
        int function_i(int arg) { return vfunction_i(arg); }
        long function_l(long arg) { return vfunction_l(arg); }
        long long function_ll(long long arg) { return vfunction_ll(arg); }
        unsigned short function_us(unsigned short arg) { return vfunction_us(arg); }
        unsigned int function_ui(unsigned int arg) { return vfunction_ui(arg); }
        unsigned long function_ul(unsigned long arg) { return vfunction_ul(arg); }
        unsigned long long function_ull(unsigned long long arg) { return vfunction_ull(arg); }
        unsigned function_u(unsigned arg) { return vfunction_u(arg); }
        bool function_b(bool arg) { return vfunction_b(arg); }
        double function_d(double arg) { return vfunction_d(arg); }
        float function_f(float arg) { return vfunction_f(arg); }
        std::string function_stdstr1(std::string arg) { return vfunction_stdstr1(arg); }
        std::string function_stdstr2(const std::string &arg) { return vfunction_stdstr2(arg); }
        const char *function_cstr(const char *arg) { return vfunction_cstr(arg); }

        int value_;
    };

    struct TestClass3
    {
        TestClass3() {}
        virtual ~TestClass3() {}
        const char *func() { return "TestClass3::func"; }
        virtual const char *vfunc() { return "TestClass3::vfunc"; }
        virtual const char *pvfunc() = 0;

        const char *call_func() { return func(); }
        const char *call_vfunc() { return vfunc(); }
        const char *call_pvfunc() { return pvfunc(); }
    };

    struct TestClass4: TestClass3
    {
        TestClass4() {}
    };

    struct TestClass5: TestClass3
    {
        TestClass5() {}

        const char *func() { return "TestClass5::func"; }
        virtual const char *vfunc() { return "TestClass5::vfunc"; }
        virtual const char *pvfunc() { return "TestClass5::pvfunc"; }
    };

    struct TestFactory
    {
        TestClass3 *create() { return new TestClass5(); }
    };

    }}}

    \""" Module Documentation \"""

    class Reporter
        \""" Reporter Class Documentation \"""
    {
        Reporter()
        virtual void report(const stdstr &)
        \""" Report Function \"""
    }

    void set_reporter(Reporter *)
    Reporter *get_reporter()
    void report(const stdstr &)

    short function_s(short) \""" Short Function Test \"""
    int function_i(int) \""" Int Function Test \"""
    long function_l(long) \""" Long Function Test \"""
    long long function_ll(long long) \""" Long Long Function Test \"""
    unsigned short function_us(unsigned short) \""" Unsigned Short Function Test \"""
    unsigned int function_ui(unsigned int) \""" Unsigned Int Function Test \"""
    unsigned long function_ul(unsigned long) \""" Unsigned Long Function Test \"""
    unsigned long long function_ull(unsigned long long) \""" Unsigned Long Long Function Test \"""
    unsigned function_u(unsigned) \""" Unsigned Function Test \"""
    bool function_b(bool) \""" Bool Function Test \"""
    double function_d(double) \""" Double Function Test \"""
    float function_f(float) \""" Float Function Test \"""
    stdstr function_stdstr1(stdstr) \""" stdstr1 Function Test \"""
    stdstr function_stdstr2(const stdstr &) \""" stdstr2 Function Test \"""
    stdbytes function_bytes1(stdbytes)
    stdbytes function_bytes2(const stdbytes &)
    unsigned function_length(const stdstr &)
    stdstr function_badtext()
    const char *function_cstr(const char *) \""" cstr Function Test \"""

    class TestClass1
        \""" TestClass1 Dokmuentation \"""
    {
        TestClass1(int)
        const char * __str__()
        stdstr __repr__()
        long __hash__()
        int __cmp__(TestClass1 *)
        int __call__(int)

        short function_s(short) \""" Short Function Test \"""
        int function_i(int) \""" Int Function Test \"""
        long function_l(long) \""" Long Function Test \"""
        long long function_ll(long long) \""" Long Long Function Test \"""
        unsigned short function_us(unsigned short) \""" Unsigned Short Function Test \"""
        unsigned int function_ui(unsigned int) \""" Unsigned Int Function Test \"""
        unsigned long function_ul(unsigned long) \""" Unsigned Long Function Test \"""
        unsigned long long function_ull(unsigned long long) \""" Unsigned Long Long Function Test \"""
        unsigned function_u(unsigned) \""" Unsigned Function Test \"""
        bool function_b(bool) \""" Bool Function Test \"""
        double function_d(double) \""" Double Function Test \"""
        float function_f(float) \""" Float Function Test \"""
        stdstr function_stdstr1(stdstr) \""" stdstr1 Function Test \"""
        stdstr function_stdstr2(const stdstr &) \""" stdstr2 Function Test \"""
        const char *function_cstr(const char *) \""" cstr Function Test \"""
    }

    class TestClass2
        \""" TestClass2 Dokmuentation \"""
    {
        TestClass2(int)
        const char * __str__[mystr]()
        stdstr __repr__[myrepr]()
        long __hash__[myhash]()
        int __cmp__[mycmp](const TestClass2 &)
        float __call__[mycall](float,float)

        virtual short vfunction_s(short) \""" Short Function Test \"""
        virtual int vfunction_i(int) \""" Int Function Test \"""
        virtual long vfunction_l(long) \""" Long Function Test \"""
        virtual long long vfunction_ll(long long) \""" Long Long Function Test \"""
        virtual unsigned short vfunction_us(unsigned short) \""" Unsigned Short Function Test \"""
        virtual unsigned int vfunction_ui(unsigned int) \""" Unsigned Int Function Test \"""
        virtual unsigned long vfunction_ul(unsigned long) \""" Unsigned Long Function Test \"""
        virtual unsigned long long vfunction_ull(unsigned long long) \""" Unsigned Long Long Function Test \"""
        virtual unsigned vfunction_u(unsigned) \""" Unsigned Function Test \"""
        virtual bool vfunction_b(bool) \""" Bool Function Test \"""
        virtual double vfunction_d(double) \""" Double Function Test \"""
        virtual float vfunction_f(float) \""" Float Function Test \"""
        virtual stdstr vfunction_stdstr1(stdstr) \""" stdstr1 Function Test \"""
        virtual stdstr vfunction_stdstr2(const stdstr &) \""" stdstr2 Function Test \"""

        short function_s(short) \""" Short Function Test \"""
        int function_i(int) \""" Int Function Test \"""
        long function_l(long) \""" Long Function Test \"""
        long long function_ll(long long) \""" Long Long Function Test \"""
        unsigned short function_us(unsigned short) \""" Unsigned Short Function Test \"""
        unsigned int function_ui(unsigned int) \""" Unsigned Int Function Test \"""
        unsigned long function_ul(unsigned long) \""" Unsigned Long Function Test \"""
        unsigned long long function_ull(unsigned long long) \""" Unsigned Long Long Function Test \"""
        unsigned function_u(unsigned) \""" Unsigned Function Test \"""
        bool function_b(bool) \""" Bool Function Test \"""
        double function_d(double) \""" Double Function Test \"""
        float function_f(float) \""" Float Function Test \"""
        stdstr function_stdstr1(stdstr) \""" stdstr1 Function Test \"""
        stdstr function_stdstr2(const stdstr &) \""" stdstr2 Function Test \"""
        const char *function_cstr(const char *) \""" cstr Function Test \"""
    }

    class TestClass3 \""" TestClass3 Dokmuentation \"""
    {
        TestClass3()

        virtual const char *vfunc() \"""TestClass3::vfunc\"""
        virtual const char *pvfunc() = 0 \"""TestClass3::pvfunc\"""
        const char *func() \"""TestClass3::func\"""

        const char *call_func()
        const char *call_vfunc()
        const char *call_pvfunc()
    }

    class TestClass4: TestClass3 \""" TestClass4 Dokmuentation \"""
    {
        TestClass4()
    }

    class TestClass5: TestClass3 \""" TestClass5 Dokmuentation \"""
    {
        TestClass5()

        virtual const char *vfunc() \"""TestClass5::vfunc\"""
        virtual const char *pvfunc() \"""TestClass5::pvfunc\"""
        const char *func() \"""TestClass5::func\"""
    }

    class TestFactory
    {
        TestFactory()
        TestClass3 *create()
    }


"""

# calls into python from c++ threads
thread_spec = """
    {{{
    #include <atomic>
    #include <thread>
    #include <vector>

    struct Caller
    {
        virtual ~Caller() {}
        virtual int called(int arg) = 0;

        int call(int arg) { return called(arg); }

        unsigned run_threads(unsigned threads, unsigned calls)
        {
            std::atomic<unsigned> good(0);
            std::vector<std::thread> running;

            for(unsigned t=0; t<threads; ++t)
            {
                running.push_back(std::thread([this,calls,&good]()
                {
                    for(unsigned c=0; c<calls; ++c)
                    {
                        try
                        {
                            if(called(c)==(int)c+1) ++good;
                        }
                        catch(std::exception &)
                        {
                        }
                    }
                }));
            }

            for(auto &t: running) t.join();
            return good;
        }
    };

    struct Guard
    {
        Guard(Caller *c): caller_(c) {}
        ~Guard() { caller_->call(99); }
        Caller *caller_;
    };

    static Caller *shared__;
    static void set_shared(Caller *c) { shared__ = c; }
    static int call_shared(int arg) { return shared__->call(arg); }
    static unsigned run_shared(unsigned threads, unsigned calls) { return shared__->run_threads(threads,calls); }
    }}}

    class Caller
    {
        Caller()
        virtual int called(int) = 0
        int call(int)
        unsigned run_threads(unsigned,unsigned)
    }

    class Guard
    {
        Guard(Caller *)
    }

    void set_shared(Caller *)
    int call_shared(int)
    unsigned run_shared(unsigned,unsigned)

    inline run_other_interpreter(args)
    <<<
        const char *script;
        if(!PyArg_ParseTuple(args,"s",&script)) return 0;

        PyThreadState *main = PyThreadState_Get();
        PyThreadState *other = Py_NewInterpreter();

        if(!other)
        {
            PyThreadState_Swap(main);
            PyErr_SetString(PyExc_RuntimeError,"can't create interpreter");
            return 0;
        }

        int status = PyRun_SimpleString(script);
        Py_EndInterpreter(other);
        PyThreadState_Swap(main);
        return PyLong_FromLong(status);
    >>>
"""

# run in an interpreter of its own by test_other_interpreter
other_script = """
import importlib.util, sys, types
sys.modules['only_in_other'] = types.ModuleType('only_in_other')
spec = importlib.util.spec_from_file_location('pip_thread_test_native',%(path)r)
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)

class Caller(native.Caller):
    count = 0
    def called(self,arg):
        assert 'only_in_other' in sys.modules
        self.count += 1
        return arg+1

c = Caller()
assert c.call(1)==2
assert c.run_threads(4,500)==4*500
assert c.count==1+4*500

# an object which belongs to the main interpreter
assert native.call_shared(1)==2
assert native.run_shared(4,500)==4*500
"""

def compile_module(module,specification,include_path=[]):
    """
    Generate, compile and import a binding.  The compiler is $CXX or
    the c++ compiler which python was built with.
    """

    cfg = sysconfig.get_config_var
    compiler = shlex.split(os.environ.get('CXX') or cfg('CXX') or 'c++')
    flags = ['-g','-Wall','-Wno-unused-function','-Werror','-std=gnu++14','-fPIC','-pthread','-I'+sysconfig.get_path('include')]

    if sys.platform == 'darwin':
        flags.extend(['-bundle','-undefined','dynamic_lookup'])
    else:
        flags.append('-shared')

    build_dir = tempfile.TemporaryDirectory(prefix='pip_test_')
    unittest.addModuleCleanup(build_dir.cleanup)

    spec_file = os.path.join(build_dir.name,module+'.pip')
    code_file = os.path.join(build_dir.name,module+'.cpp')
    bin_file = os.path.join(build_dir.name,module+cfg('EXT_SUFFIX'))

    with open(spec_file,'w',encoding='utf-8') as spec:
        spec.write(specification)

    pip.generate(module,spec_file,code_file,include_path)
    subprocess.check_call(compiler+flags+[code_file,'-o',bin_file])

    import_spec = importlib.util.spec_from_file_location(module,bin_file)
    binding = importlib.util.module_from_spec(import_spec)
    import_spec.loader.exec_module(binding)
    return binding


def install_module():
    global test_module, test_reporter

    if test_module is not None: return

    test_module=compile_module('pip_test_native',test_spec)

    class Reporter(test_module.Reporter):
        def __init__(self):
            test_module.Reporter.__init__(self)
            self.reports=[]
        def report(self,msg):
            self.last_report=msg
            self.reports.append(msg)
        def clear_reports(self):
            self.last_report=None
            self.reports=[]

    test_reporter = Reporter()
    test_module.set_reporter(test_reporter)

test_module=None
test_reporter=None
thread_module=None

def setUpModule():
    global thread_module
    install_module()
    thread_module=compile_module('pip_thread_test_native',thread_spec)

class pip_test(unittest.TestCase):

    def check_function(self,name,doc=None):
        self.assertTrue(hasattr(test_module,name))
        obj=getattr(test_module,name)
        if doc:
            self.assertTrue(hasattr(obj,'__doc__'))
            self.assertTrue(doc in obj.__doc__)

    def check_namespace(self,obj,doc,**kwds):
        self.assertTrue(hasattr(obj,'__doc__'))
        self.assertTrue(doc in obj.__doc__)
        for (mname,mdoc) in kwds.items():
            self.assertTrue(hasattr(obj,mname))
            method=getattr(obj,mname)
            if mdoc != None:
                self.assertTrue(hasattr(method,'__doc__'))
                self.assertTrue(mdoc in method.__doc__)
        self.assertTrue(hasattr(test_module.Reporter,'__init__'))

    def check_arith(self,func,tipe,conv=None,valid=(),invalid=()):
        conv=conv or tipe
        for (i,o) in valid:
            try:
                test_reporter.clear_reports()
                self.assertEqual(tipe(o),func(i),"arg: %s" % i)
                self.assertEqual(conv(o), test_reporter.last_report)
            except: self.fail("arg: %s threw %s: %s" % (i,sys.exc_info()[0],sys.exc_info()[1]))
        for v in invalid:
            try: r=func(v)
            except (OverflowError,TypeError): continue
            except: self.fail("arg: %s threw %s: %s" % (v,sys.exc_info()[0],sys.exc_info()[1]))
            self.fail("arg: %s returns %s" % (v,r))

    def check_simple_set(self,namespace, conv=str):
        self.check_arith(namespace.function_s,int,conv,valid=((-2.0,-2),(-1,-1),(-1,-1),(0,0),(1,1),(1,1),(2.0,2),(32767,32767),(-32768,-32768),(True,1),(False,0)),invalid=("hello",))
        self.check_arith(namespace.function_i,int,conv,valid=((-2.0,-2),(-1,-1),(-1,-1),(0,0),(1,1),(1,1),(2.0,2),(32767,32767),(-32768,-32768),(True,1),(False,0)),invalid=("hello",))
        self.check_arith(namespace.function_l,int,conv,valid=((-2.0,-2),(-1,-1),(-1,-1),(0,0),(1,1),(1,1),(2.0,2),(2147483647,2147483647),(-2147483648,-2147483648),(True,1),(False,0)),invalid=("hello",))
        self.check_arith(namespace.function_ll,int,conv,valid=((-2.0,-2),(-1,-1),(-1,-1),(0,0),(1,1),(1,1),(2.0,2),(9223372036854775807,9223372036854775807),(-9223372036854775808,-9223372036854775808),(True,1),(False,0)),invalid=("hello",))
        self.check_arith(namespace.function_us,int,conv,valid=((0,0),(1,1),(1,1),(2.0,2),(65535,65535),(True,1),(False,0)),invalid=(-1,-1,-2.0,"hello"))
        self.check_arith(namespace.function_ui,int,conv,valid=((0,0),(1,1),(1,1),(2.0,2),(65535,65535),(True,1),(False,0)),invalid=(-1,-1,-2.0,"hello"))
        self.check_arith(namespace.function_u,int,conv,valid=((0,0),(1,1),(1,1),(2.0,2),(65535,65535),(True,1),(False,0)),invalid=(-1,-1,-2.0,"hello"))
        self.check_arith(namespace.function_ul,int,conv,valid=((0,0),(1,1),(1,1),(2.0,2),(4294967295,4294967295),(True,1),(False,0)),invalid=(-1,-1,-2.0,"hello"))
        self.check_arith(namespace.function_ull,int,conv,valid=((0,0),(1,1),(1,1),(2.0,2),(18446744073709551615,18446744073709551615),(True,1),(False,0)),invalid=(-1,-1,-2.0,"hello"))
        self.check_arith(namespace.function_f,float,conv,valid=((0,'0.00000'),(1,'1.00000'),(1,'1.00000'),(2.0,'2.00000'),(True,'1.00000'),(False,'0.00000')),invalid=("hello",))
        self.check_arith(namespace.function_d,float,conv,valid=((0,'0.00000'),(1,'1.00000'),(1,'1.00000'),(2.0,'2.00000'),(True,'1.00000'),(False,'0.00000')),invalid=("hello",))
        self.check_arith(namespace.function_b,lambda s: bool(int(s)),conv,valid=((True,'1'),(False,'0')),invalid=("hello",1,1,1.0,-1,-1,-1.0))
        self.check_arith(namespace.function_stdstr1,str,conv,valid=(('he\0llo','he\0llo'),),invalid=(0,1,-1,1,-1,0.0))
        self.check_arith(namespace.function_stdstr2,str,conv,valid=(('hello','hello'),),invalid=(0,1,-1,1,-1,0.0))
        self.check_arith(namespace.function_cstr,str,conv,valid=(('hello','hello'),),invalid=(0,1,-1,1,-1,0.0))

    def test_text(self):
        for text in ('','hello','caf\u00e9','\u266f\u266d','\U0001d11e'):
            self.assertEqual(text,test_module.function_stdstr1(text))
            self.assertEqual(text,test_module.function_stdstr2(text))
            self.assertEqual(text,test_module.function_cstr(text))
            self.assertEqual(len(text.encode('utf-8')),test_module.function_length(text))

        self.assertRaises(TypeError,test_module.function_stdstr1,b'hello')
        self.assertRaises(TypeError,test_module.function_stdstr2,b'hello')
        self.assertRaises(TypeError,test_module.function_cstr,b'hello')
        self.assertRaises(UnicodeDecodeError,test_module.function_badtext)

    def test_bytes(self):
        everything = bytes(range(256))

        for data in (b'',b'hello',b'he\0llo',everything):
            self.assertEqual(data,test_module.function_bytes1(data))
            self.assertEqual(data,test_module.function_bytes2(data))

        self.assertRaises(TypeError,test_module.function_bytes1,'hello')
        self.assertRaises(TypeError,test_module.function_bytes2,'hello')

    def test_reporter_function(self):
        self.assertTrue(hasattr(test_module,'set_reporter'))
        self.assertTrue(hasattr(test_module,'get_reporter'))
        self.assertTrue(hasattr(test_module,'report'))

        self.assertTrue(test_module.get_reporter()==test_reporter)

        test_reporter.clear_reports()
        self.assertEqual(0,len(test_reporter.reports))
        self.assertEqual(None,test_reporter.last_report)
        test_module.report('hello')
        self.assertEqual('hello',test_reporter.last_report)
        self.assertEqual(1,len(test_reporter.reports))
        self.assertEqual('hello',test_reporter.reports[0])
        test_module.report('goodbye')
        self.assertEqual('goodbye',test_reporter.last_report)
        self.assertEqual(2,len(test_reporter.reports))
        self.assertEqual('hello',test_reporter.reports[0])
        self.assertEqual('goodbye',test_reporter.reports[1])
        test_reporter.clear_reports()
        self.assertEqual(0,len(test_reporter.reports))
        self.assertEqual(None,test_reporter.last_report)

    def test_module(self):

        self.check_namespace(test_module,'Module Documentation', function_s='Short Function Test', function_i='Int Function Test', function_l='Long Function Test', function_ll='Long Long Function Test', function_us='Unsigned Short Function Test', function_ui='Unsigned Int Function Test', function_ul='Unsigned Long Function Test', function_ull='Unsigned Long Long Function Test', function_u='Unsigned Function Test', function_b='Bool Function Test', function_d='Double Function Test', function_f='Float Function Test', function_stdstr1='stdstr1 Function Test', function_stdstr2='stdstr2 Function Test',function_cstr="cstr Function Test", Reporter="Reporter Class Documentation", TestClass1='TestClass1 Dokmuentation', TestClass2='TestClass2 Dokmuentation', TestClass3='TestClass3 Dokmuentation')
        self.check_namespace(test_module.Reporter,'Reporter Class Documentation',report='Report Function')
        self.check_namespace(test_module.TestClass1,'TestClass1 Dokmuentation',__str__=None,__repr__=None,__hash__=None,__eq__=None,__lt__=None, function_s='Short Function Test', function_i='Int Function Test', function_l='Long Function Test', function_ll='Long Long Function Test', function_us='Unsigned Short Function Test', function_ui='Unsigned Int Function Test', function_ul='Unsigned Long Function Test', function_ull='Unsigned Long Long Function Test', function_u='Unsigned Function Test', function_b='Bool Function Test', function_d='Double Function Test', function_f='Float Function Test', function_stdstr1='stdstr1 Function Test', function_stdstr2='stdstr2 Function Test',function_cstr="cstr Function Test")
        self.check_namespace(test_module.TestClass2,'TestClass2 Dokmuentation',__str__=None,__repr__=None,__hash__=None,__eq__=None,__lt__=None, function_s='Short Function Test', function_i='Int Function Test', function_l='Long Function Test', function_ll='Long Long Function Test', function_us='Unsigned Short Function Test', function_ui='Unsigned Int Function Test', function_ul='Unsigned Long Function Test', function_ull='Unsigned Long Long Function Test', function_u='Unsigned Function Test', function_b='Bool Function Test', function_d='Double Function Test', function_f='Float Function Test', function_stdstr1='stdstr1 Function Test', function_stdstr2='stdstr2 Function Test',function_cstr="cstr Function Test")

        self.assertTrue(hasattr(test_module,'pip_Reporter_dispatch'))
        self.assertTrue(hasattr(test_module,'pip_TestClass1_dispatch'))
        self.assertTrue(hasattr(test_module,'pip_TestClass2_dispatch'))

    def test_simple_functions(self):
        self.check_simple_set(test_module)
        self.check_simple_set(test_module.TestClass1(0))

    def test_virtual_functions(self):

        class TestClass2d(test_module.TestClass2):
                def __init__(self):
                    test_module.TestClass2.__init__(self,0)
                def vfunction_s(self,arg):
                    test_reporter.report(arg)
                    return arg
                def vfunction_i(self,arg):
                    test_reporter.report(arg)
                    return arg
                def vfunction_l(self,arg):
                    test_reporter.report(arg)
                    return arg
                def vfunction_ll(self,arg):
                    test_reporter.report(arg)
                    return arg
                def vfunction_us(self,arg):
                    test_reporter.report(arg)
                    return arg
                def vfunction_ui(self,arg):
                    test_reporter.report(arg)
                    return arg
                def vfunction_ul(self,arg):
                    test_reporter.report(arg)
                    return arg
                def vfunction_ull(self,arg):
                    test_reporter.report(arg)
                    return arg
                def vfunction_u(self,arg):
                    test_reporter.report(arg)
                    return arg
                def vfunction_b(self,arg):
                    test_reporter.report(arg)
                    return arg
                def vfunction_d(self,arg):
                    test_reporter.report(arg)
                    return arg
                def vfunction_f(self,arg):
                    test_reporter.report(arg)
                    return arg

        self.check_simple_set(test_module.TestClass2(0))
        self.check_simple_set(TestClass2d(),conv=None)

    def test_repr_str(self):
        m1 = test_module.TestClass1(1)
        m2 = test_module.TestClass2(2)
        self.assertEqual('TestClass1 repr',repr(m1))
        self.assertEqual('TestClass1 str',str(m1))
        self.assertEqual('TestClass2 repr',repr(m2))
        self.assertEqual('TestClass2 str',str(m2))

    def test_call(self):
        m1 = test_module.TestClass1(1)
        m2 = test_module.TestClass2(2)
        self.assertEqual(101,m1(100))
        self.assertAlmostEqual(4.5,m2(1.25,3.25),4)

    def test_cmp_hash(self):

        m11 = test_module.TestClass1(1)
        m12 = test_module.TestClass1(2)
        m13 = test_module.TestClass1(3)

        self.assertTrue(m11<m12)
        self.assertTrue(m11<m13)
        self.assertTrue(m12>m11)
        self.assertTrue(m12<m13)
        self.assertTrue(m13>m11)
        self.assertTrue(m13>m12)
        self.assertEqual(1,hash(m11))
        self.assertEqual(2,hash(m12))
        self.assertEqual(3,hash(m13))

        m21 = test_module.TestClass2(1)
        m22 = test_module.TestClass2(2)
        m23 = test_module.TestClass2(3)

        self.assertTrue(m21<m22)
        self.assertTrue(m21<m23)
        self.assertTrue(m22>m21)
        self.assertTrue(m22<m23)
        self.assertTrue(m23>m21)
        self.assertTrue(m23>m22)
        self.assertEqual(1,hash(m21))
        self.assertEqual(2,hash(m22))
        self.assertEqual(3,hash(m23))

        for (one,same,other) in ((m11,test_module.TestClass1(1),m12),(m21,test_module.TestClass2(1),m22)):
            self.assertTrue(one==same)
            self.assertFalse(one!=same)
            self.assertTrue(one<=same)
            self.assertTrue(one>=same)
            self.assertTrue(one!=other)
            self.assertEqual(1,len(set((one,same))))
            self.assertEqual(2,len(set((one,other))))

            for stranger in (None,1,'hello'):
                self.assertFalse(one==stranger)
                self.assertTrue(one!=stranger)
                self.assertRaises(TypeError,lambda: one<stranger)

        # -1 is reserved for errors in the python api
        self.assertEqual(-2,hash(test_module.TestClass1(-1)))

    def test_virtual_inheritance(self):
        TestClass3 = test_module.TestClass3
        TestClass4 = test_module.TestClass4
        TestClass5 = test_module.TestClass5

        class TestClass3d1(TestClass3):
            "TestClass3d1 Dokmuentation"
            def __init__(self):
                TestClass3.__init__(self)

        class TestClass3d2(TestClass3):
            "TestClass3d2 Dokmuentation"
            def __init__(self):
                TestClass3.__init__(self)
            def func(self):
                """ TestClass3d2::func """
                return "TestClass3d2::func"
            def vfunc(self):
                """ TestClass3d2::vfunc """
                return "TestClass3d2::vfunc"
            def pvfunc(self):
                """ TestClass3d2::pvfunc """
                return "TestClass3d2::pvfunc"

        class TestClass4d1(TestClass4):
            "TestClass4d1 Dokmuentation"
            def __init__(self):
                TestClass4.__init__(self)

        class TestClass4d2(TestClass4):
            "TestClass4d2 Dokmuentation"
            def __init__(self):
                TestClass4.__init__(self)
            def func(self):
                """ TestClass4d2::func """
                return "TestClass4d2::func"
            def vfunc(self):
                """ TestClass4d2::vfunc """
                return "TestClass4d2::vfunc"
            def pvfunc(self):
                """ TestClass4d2::pvfunc """
                return "TestClass4d2::pvfunc"

        class TestClass5d1(TestClass5):
            "TestClass5d1 Dokmuentation"
            def __init__(self):
                TestClass5.__init__(self)

        class TestClass5d2(TestClass5):
            "TestClass5d2 Dokmuentation"
            def __init__(self):
                TestClass5.__init__(self)
            def func(self):
                """ TestClass5d2::func """
                return "TestClass5d2::func"
            def vfunc(self):
                """ TestClass5d2::vfunc """
                return "TestClass5d2::vfunc"
            def pvfunc(self):
                """ TestClass5d2::pvfunc """
                return "TestClass5d2::pvfunc"

        self.check_namespace(TestClass3,"TestClass3 Dokmuentation", func='TestClass3::func', vfunc='TestClass3::vfunc', pvfunc='TestClass3::pvfunc')
        self.check_namespace(TestClass3d1,"TestClass3d1 Dokmuentation", func='TestClass3::func', vfunc='TestClass3::vfunc', pvfunc='TestClass3::pvfunc')
        self.check_namespace(TestClass3d2,"TestClass3d2 Dokmuentation", func='TestClass3d2::func', vfunc='TestClass3d2::vfunc', pvfunc='TestClass3d2::pvfunc')
        self.check_namespace(TestClass4,"TestClass4 Dokmuentation", func='TestClass3::func', vfunc='TestClass3::vfunc', pvfunc='TestClass3::pvfunc')
        self.check_namespace(TestClass5,"TestClass5 Dokmuentation", func='TestClass5::func', vfunc='TestClass5::vfunc', pvfunc='TestClass5::pvfunc')
        self.check_namespace(TestClass4d1,"TestClass4d1 Dokmuentation", func='TestClass3::func', vfunc='TestClass3::vfunc', pvfunc='TestClass3::pvfunc')
        self.check_namespace(TestClass4d2,"TestClass4d2 Dokmuentation", func='TestClass4d2::func', vfunc='TestClass4d2::vfunc', pvfunc='TestClass4d2::pvfunc')

        self.check_namespace(TestClass5d1,"TestClass5d1 Dokmuentation", func='TestClass5::func', vfunc='TestClass5::vfunc', pvfunc='TestClass5::pvfunc')
        self.check_namespace(TestClass5d2,"TestClass5d2 Dokmuentation", func='TestClass5d2::func', vfunc='TestClass5d2::vfunc', pvfunc='TestClass5d2::pvfunc')

        test3 = TestClass3()
        test3d1 = TestClass3d1()
        test3d2 = TestClass3d2()
        test4 = TestClass4()
        test4d1 = TestClass4d1()
        test4d2 = TestClass4d2()
        test5 = TestClass5()
        test5d1 = TestClass5d1()
        test5d2 = TestClass5d2()

        self.assertEqual("TestClass3::func",test3.func())
        self.assertEqual("TestClass3::vfunc",test3.vfunc())
        self.assertEqual("TestClass3::func",test3.call_func())
        self.assertEqual("TestClass3::vfunc",test3.call_vfunc())
        self.assertRaises(RuntimeError,test3.call_pvfunc)

        self.assertEqual("TestClass3::func",test3d1.func())
        self.assertEqual("TestClass3::vfunc",test3d1.vfunc())
        self.assertEqual("TestClass3::func",test3d1.call_func())
        self.assertEqual("TestClass3::vfunc",test3d1.call_vfunc())
        self.assertEqual("TestClass3::func",TestClass3.func(test3d1))
        self.assertEqual("TestClass3::vfunc",TestClass3.vfunc(test3d1))
        self.assertRaises(RuntimeError,test3d1.call_pvfunc)

        self.assertEqual("TestClass3::func",test4.func())
        self.assertEqual("TestClass3::vfunc",test4.vfunc())
        self.assertEqual("TestClass3::func",test4.call_func())
        self.assertEqual("TestClass3::vfunc",test4.call_vfunc())
        self.assertEqual("TestClass3::func",TestClass3.func(test4))
        self.assertEqual("TestClass3::vfunc",TestClass3.vfunc(test4))
        self.assertRaises(RuntimeError,test4.call_pvfunc)

        self.assertEqual("TestClass3::func",test4d1.func())
        self.assertEqual("TestClass3::vfunc",test4d1.vfunc())
        self.assertEqual("TestClass3::func",test4d1.call_func())
        self.assertEqual("TestClass3::vfunc",test4d1.call_vfunc())
        self.assertEqual("TestClass3::func",TestClass3.func(test4d1))
        self.assertEqual("TestClass3::vfunc",TestClass3.vfunc(test4d1))
        self.assertEqual("TestClass3::func",TestClass4.func(test4d1))
        self.assertEqual("TestClass3::vfunc",TestClass4.vfunc(test4d1))
        self.assertRaises(RuntimeError,test4d1.call_pvfunc)

        self.assertEqual("TestClass4d2::func",test4d2.func())
        self.assertEqual("TestClass4d2::vfunc",test4d2.vfunc())
        self.assertEqual("TestClass3::func",test4d2.call_func())
        self.assertEqual("TestClass4d2::vfunc",test4d2.call_vfunc())
        self.assertEqual("TestClass3::func",TestClass3.func(test4d2))
        self.assertEqual("TestClass3::vfunc",TestClass3.vfunc(test4d2))
        self.assertEqual("TestClass3::func",TestClass4.func(test4d2))
        self.assertEqual("TestClass3::vfunc",TestClass4.vfunc(test4d2))
        self.assertEqual("TestClass4d2::pvfunc",test4d2.call_pvfunc())

        self.assertEqual("TestClass5::func",test5.func())
        self.assertEqual("TestClass5::vfunc",test5.vfunc())
        self.assertEqual("TestClass5::pvfunc",test5.pvfunc())
        self.assertEqual("TestClass3::func",test5.call_func())
        self.assertEqual("TestClass5::vfunc",test5.call_vfunc())
        self.assertEqual("TestClass5::pvfunc",test5.call_pvfunc())
        self.assertEqual("TestClass3::func",TestClass3.func(test5))
        self.assertEqual("TestClass3::vfunc",TestClass3.vfunc(test5))

        self.assertEqual("TestClass3d2::func",test3d2.func())
        self.assertEqual("TestClass3d2::vfunc",test3d2.vfunc())
        self.assertEqual("TestClass3d2::pvfunc",test3d2.pvfunc())
        self.assertEqual("TestClass3::func",test3d2.call_func())
        self.assertEqual("TestClass3d2::vfunc",test3d2.call_vfunc())
        self.assertEqual("TestClass3d2::pvfunc",test3d2.call_pvfunc())
        self.assertEqual("TestClass3::func",TestClass3.func(test3d2))
        self.assertEqual("TestClass3::vfunc",TestClass3.vfunc(test3d2))

        self.assertEqual("TestClass5::func",test5d1.func())
        self.assertEqual("TestClass5::vfunc",test5d1.vfunc())
        self.assertEqual("TestClass5::pvfunc",test5d1.pvfunc())
        self.assertEqual("TestClass3::func",test5d1.call_func())
        self.assertEqual("TestClass5::vfunc",test5d1.call_vfunc())
        self.assertEqual("TestClass5::pvfunc",test5d1.call_pvfunc())
        self.assertEqual("TestClass3::func",TestClass3.func(test5d1))
        self.assertEqual("TestClass3::vfunc",TestClass3.vfunc(test5d1))
        self.assertEqual("TestClass5::func",TestClass5.func(test5d1))
        self.assertEqual("TestClass5::vfunc",TestClass5.vfunc(test5d1))

        self.assertEqual("TestClass5d2::func",test5d2.func())
        self.assertEqual("TestClass5d2::vfunc",test5d2.vfunc())
        self.assertEqual("TestClass5d2::pvfunc",test5d2.pvfunc())
        self.assertEqual("TestClass3::func",test5d2.call_func())
        self.assertEqual("TestClass5d2::vfunc",test5d2.call_vfunc())
        self.assertEqual("TestClass5d2::pvfunc",test5d2.call_pvfunc())
        self.assertEqual("TestClass3::func",TestClass3.func(test5d2))
        self.assertEqual("TestClass3::vfunc",TestClass3.vfunc(test5d2))
        self.assertEqual("TestClass5::func",TestClass5.func(test5d2))
        self.assertEqual("TestClass5::vfunc",TestClass5.vfunc(test5d2))

    def test_own(self):
        tf = test_module.TestFactory()
        t3 = tf.create()
        self.assertEqual("TestClass5::pvfunc", t3.pvfunc())
        t3 = test_module.TestClass3()
        self.assertRaises(RuntimeError,t3.call_pvfunc)


class pip_thread_test(unittest.TestCase):
    """
    Calls from c++ threads into python, while python is busy.
    """

    THREADS = 8
    CALLS = 500

    def run_busy(self,caller,threads=THREADS,calls=CALLS):
        stop = threading.Event()

        def churn():
            while not stop.is_set():
                cycle = [caller]
                cycle.append(cycle)
                gc.collect()
                time.sleep(0.0005)

        churner = threading.Thread(target=churn)
        churner.start()

        try:
            return caller.run_threads(threads,calls)
        finally:
            stop.set()
            churner.join()

    def test_threads(self):
        class Caller(thread_module.Caller):
            def __init__(self):
                thread_module.Caller.__init__(self)
                self.seen = {}
            def called(self,arg):
                ident = threading.get_ident()
                self.seen[ident] = self.seen.get(ident,0)+1
                return [arg][0]+1

        c = Caller()
        self.assertEqual(self.THREADS*self.CALLS,self.run_busy(c))
        self.assertEqual(self.THREADS*self.CALLS,sum(c.seen.values()))
        self.assertNotIn(threading.get_ident(),c.seen)

    def test_nested(self):
        class Caller(thread_module.Caller):
            def called(self,arg):
                if arg%4:
                    return self.call(arg-1)+1
                return arg+1

        c = Caller()
        self.assertEqual(4,c.call(3))
        self.assertEqual(self.THREADS*self.CALLS,self.run_busy(c))

    def test_exceptions(self):
        class Caller(thread_module.Caller):
            def called(self,arg):
                if arg%10==0:
                    raise ValueError('expected')
                return arg+1

        with contextlib.redirect_stderr(io.StringIO()) as output:
            good = self.run_busy(Caller(),calls=100)

        self.assertEqual(self.THREADS*90,good)
        self.assertEqual(self.THREADS*10,output.getvalue().count('ValueError: expected'))

    def test_wrong_result(self):
        class Caller(thread_module.Caller):
            def called(self,arg):
                return 'hello'

        with contextlib.redirect_stderr(io.StringIO()) as output:
            self.assertRaises(RuntimeError,Caller().call,1)

        self.assertIn('TypeError',output.getvalue())

    def test_pending_exception(self):
        calls = []

        class Caller(thread_module.Caller):
            def called(self,arg):
                calls.append(arg)
                return arg+1

        c = Caller()

        # the guard calls python from its c++ destructor, which
        # runs with the exception pending
        def fail():
            guard = thread_module.Guard(c)
            raise KeyError('kept')

        with self.assertRaises(KeyError) as caught:
            fail()

        caught.exception.__traceback__ = None
        self.assertEqual([99],calls)

    def test_other_interpreter(self):
        class Caller(thread_module.Caller):
            count = 0
            def called(self,arg):
                assert 'only_in_other' not in sys.modules
                self.count += 1
                return arg+1

        c = Caller()
        thread_module.set_shared(c)

        try:
            self.assertEqual(0,thread_module.run_other_interpreter(other_script % dict(path=thread_module.__file__)))
        finally:
            thread_module.set_shared(None)

        self.assertEqual(1+4*500,c.count)
        self.assertEqual(self.THREADS*10,c.run_threads(self.THREADS,10))


if __name__ == '__main__':
    unittest.main()
