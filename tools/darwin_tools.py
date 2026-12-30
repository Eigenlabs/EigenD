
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

#
# This is all completely barking mad
#

import os
import os.path
import sys
import SCons.Environment
import unix_tools
import make_dmg
import plistlib
import shutil
import glob
from posix import uname

from os.path import join,basename
from SCons.Util import Split
from SCons.Defaults import Copy

def svn_filter(src,names):
    if '.svn' in names:
        return ['.svn']
    return []

def mycopytree(src, dst, symlinks=False, ignore=None):
    """Recursively copy a directory tree using copy2().

    The destination directory must not already exist.
    If exception(s) occur, an Error is raised with a list of reasons.

    If the optional symlinks flag is true, symbolic links in the
    source tree result in symbolic links in the destination tree; if
    it is false, the contents of the files pointed to by symbolic
    links are copied.

    The optional ignore argument is a callable. If given, it
    is called with the `src` parameter, which is the directory
    being visited by copytree(), and `names` which is the list of
    `src` contents, as returned by os.listdir():

        callable(src, names) -> ignored_names

    Since copytree() is called recursively, the callable will be
    called once for each directory that is copied. It returns a
    list of names relative to the `src` directory that should
    not be copied.

    XXX Consider this example code rather than the ultimate tool.

    """
    names = os.listdir(src)
    if ignore is not None:
        ignored_names = ignore(src, names)
    else:
        ignored_names = set()

    os.makedirs(dst)
    errors = []
    for name in names:
        if name in ignored_names:
            continue
        srcname = os.path.join(src, name)
        dstname = os.path.join(dst, name)
        try:
            if symlinks and os.path.islink(srcname):
                linkto = os.readlink(srcname)
                os.symlink(linkto, dstname)
            elif os.path.isdir(srcname):
                mycopytree(srcname, dstname, symlinks, ignore)
            else:
                os.link(srcname, dstname)
            # XXX What about devices, sockets etc.?
        except OSError as why:
            errors.append((srcname, dstname, str(why)))
        # catch the Error from the recursive copytree so that we can
        # continue with other files
        except shutil.Error as err:
            errors.extend(err.args[0])
    try:
        shutil.copystat(src, dst)
    except OSError as why:
        errors.append((src, dst, str(why)))
    if errors:
        raise shutil.Error(errors)

# where the libraries are for the programs in the EigenD.app that make_dmg.py
# makes, from EigenD itself and from the apps in Contents/Helpers
dmg_rpaths = [ '-Wl,-rpath,@executable_path/%s/Resources/release/%s' % (up,lib) for up in ('..','../../../..') for lib in ('bin','python/lib') ]

class PiDarwinEnvironment(unix_tools.PiUnixEnvironment):

    def __init__(self,platform,arch):
        unix_tools.PiUnixEnvironment.__init__(self,platform,'usr/local/pi','Library/Eigenlabs')
        self.Replace(PI_ARCH=arch)
        self.Replace(PI_MACOSX_MIN='11.0')
        os_major=uname()[2].split('.')[0]
        self.Append(LIBS=Split('dl m pthread'))
        self.Append(CCFLAGS=Split('-arch $PI_ARCH -DDEBUG_DATA_ATOMICITY_DISABLED -mmacosx-version-min=$PI_MACOSX_MIN'))
        self.Append(LINKFLAGS=Split('-arch $PI_ARCH -framework Accelerate -Wl,-rpath,@executable_path/ -Wl,-rpath,@loader_path/../python/lib -mmacosx-version-min=$PI_MACOSX_MIN'))

        self.Append(CCFLAGS=Split('-ggdb -Werror -Wall -Wno-empty-body -Wno-deprecated-declarations -Wno-format -Wno-unused-function -Wno-unused-private-field -Wno-mismatched-tags -Wno-deprecated-register -Wno-c++11-extensions -Os -fmessage-length=0'))
        self.Append(CXXFLAGS=Split('-std=gnu++17'))

        self.Replace(PI_DLLENVNAME='DYLD_LIBRARY_PATH')
        self.Replace(IS_MACOSX=os_major)
        self.Replace(PI_MODLINKFLAGS=['$LINKFLAGS','-bundle','-Wl,-rpath,@loader_path/'])
        self.Append(SHLINKFLAGS=['-Wl,-install_name,@rpath/${SHLIBPREFIX}${SHLIBNAME}${SHLIBSUFFIX}','-Wl,-rpath,@loader_path/'])
        self.Replace(PI_PLATFORMTYPE='macosx')

        self.Replace(APPRUNDIR=join('#tmp','app'))
        self.Replace(APPSTAGEDIR=join('$STAGEDIR','Applications','Eigenlabs','$PI_RELEASE'))
        self.Replace(APPINSTALLDIR=join('/','Applications','Eigenlabs','$PI_RELEASE'))
        self.Replace(APPSTAGEDIR_PRIV=join('$RELEASESTAGEDIR','Applications'))
        self.Replace(APPINSTALLDIR_PRIV=join('/','$INSTALLDIR','Applications'))

        self.shared.dmg_apps = {}

        self.Alias('target-default','#tmp/app')

    def without_python(self,uses_python=False):
        unix_tools.PiUnixEnvironment.without_python(self,uses_python)
        if uses_python:
            self.Append(LINKFLAGS=['-undefined','dynamic_lookup'])

    def set_hidden(self,hidden):
        if hidden:
            self.Append(CCFLAGS='-fvisibility=hidden')

    def Initialise(self):
        unix_tools.PiUnixEnvironment.Initialise(self)
        self.safe_mkdir(self.Dir(self.subst('$APPRUNDIR')).abspath)

    def Finalise(self):
        unix_tools.PiUnixEnvironment.Finalise(self)

        pkgs = dict([ (pkg,self.make_package(pkg)) for pkg in self.shared.packages ])

        for c in self.shared.collections:
            mpkg = self.make_mpkg(c,pkgs)

        self.make_dmg('eigend')

    def GetLockMarker(self,tag,locked=False):
        if not locked:
            return []

        marker_name = "%s_fastmark.c" % tag

        def action(target,source,env):
            t = target[0].abspath
            outp = open(t,"w")
            outp.write(source[0].value)
            outp.close()

        marker_node = self.Command(marker_name,self.Value(fastmark_template),action)
        return marker_node

    def PiSharedLibrary(self,target,sources,locked=False,**kwds):
        sources.extend(self.GetLockMarker(target,locked))
        return unix_tools.PiUnixEnvironment.PiSharedLibrary(self,target,sources=sources,**kwds)
        

    def PiPipBinding(self,module,spec,sources=[],locked=False,**kwds):
        sources.extend(self.GetLockMarker(module,locked))
        return unix_tools.PiUnixEnvironment.PiPipBinding(self,module,spec,sources=sources,**kwds)


    def PiPythonwWrapper(self,name,pypackage,module,main,appname=None,bg=False,private=False,usegil=False,di=False,package=None):
        env = self.Clone()
        program = env.PiPythonWrapper(name,pypackage,module,main,package=package)
        bigname = appname or name[0:1].upper()+name[1:].lower()
        runapp = env.make_app_bundle4(env.subst('$APPRUNDIR'),bigname,program[0].abspath,di=di,bg=bg)

        if package:
            env.set_package(package)
            progname = join(env.subst('$BININSTALLDIR'),name)
            env.shared.dmg_apps[bigname] = (name,env.app_plist(bigname,di=di,bg=bg))

            if not private:
                instapp = env.make_app_bundle4(env.subst('$APPSTAGEDIR'),bigname,progname,di=di,bg=bg)
            else:
                instapp = env.make_app_bundle4(env.subst('$APPSTAGEDIR_PRIV'),bigname,progname,di=di,bg=bg)

        return runapp

    def PiProgram(self,name,sources,**kwds):
        env = self.Clone()
        env.Append(LINKFLAGS=dmg_rpaths)
        return unix_tools.PiUnixEnvironment.PiProgram(env,name,sources,**kwds)

    def PiGuiProgram(self,target,sources,bg=False,di=False,package=None,appname=None,private=False,libraries=[],hidden=True):
        return self.PiCocoaProgram(target,sources,bg=bg,di=di,package=package,appname=appname,private=private,libraries=libraries)

    def PiCocoaProgram(self,target,sources,resources=(),bg=False,di=False,package=None,appname=None,private=False,libraries=[],hidden=True):
        env = self.Clone()
        program = env.PiProgram(target,sources,package=package,libraries=libraries,hidden=hidden)
        bigname = appname or target[0:1].upper()+target[1:].lower()
        runapp = env.make_app_bundle4(env.subst('$APPRUNDIR'),bigname,program[0].abspath,di=di,bg=bg,resources=resources)

        if package:
            env.set_package(package)
            progname = join(env.subst('$BININSTALLDIR'),target)
            env.shared.dmg_apps[bigname] = (target,env.app_plist(bigname,di=di,bg=bg))

            if not private:
                instapp = env.make_app_bundle4(env.subst('$APPSTAGEDIR'),bigname,progname,di=di,bg=bg,resources=resources)
            else:
                instapp = env.make_app_bundle4(env.subst('$APPSTAGEDIR_PRIV'),bigname,progname,di=di,bg=bg,resources=resources)
        return runapp

    def PiBinaryDLL(self,target,package=None):
        env = self.Clone()

        f1 = env.File('lib'+target+'.dylib')

        run_library1=env.Install(env.subst('$BINRUNDIR'),f1)
        env.Alias('target-runtime',run_library1)

        if package:
            env.set_package(package)
            inst_library_1 = env.Install(env.subst('$BINSTAGEDIR'),f1)

        return env.addlibname(run_library1[0],target)


    def app_plist(self,name,di=False,bg=False):
        plist = {
            'CFBundleDevelopmentRegion': 'English',
            'CFBundleExecutable': name,
            'CFBundleIconFile': name+'.icns',
            'CFBundleIdentifier': name+'.app',
            'CFBundleName': name,
            'CFBundlePackageType': 'APPL',
            'CFBundleSignature': '????',
            'CFBundleInfoDictionaryVersion': '6.0',
            'CFBundleVersion': self.subst('$PI_RELEASE'),
            # without this macOS ends, or gives silence to, a program which opens an audio input
            'NSMicrophoneUsageDescription': 'EigenD uses your audio inputs in setups which play live sound.',
            'LSBackgroundOnly': bg,
            'LSUIElement': di,
        }

        if self.subst('$PI_HIRES'):
            plist['NSHighResolutionCapable'] = True

        return plist

    def make_app_bundle4(self,dir,name,program,di=False,bg=False,resources=()):
        app=name+'.app'
        me=self.Dir('.').srcnode().abspath

        def make_app(target,source,env):
            d = target[0].abspath

            stub = name.replace(' ','_')+'__'
            env.safe_mkdir(join(d,'Contents','MacOS'))
            env.safe_mkdir(join(d,'Contents','Resources'))

            f=open(join(d,'Contents','PkgInfo'),'w')
            f.write("APPL????\n")
            f.close()

            pname=join(d,'Contents','MacOS',name)
            try: os.unlink(pname)
            except: pass
            os.symlink(program,pname)
            
            with open(join(d,'Contents','Info.plist'),'wb') as f:
                plistlib.dump(env.app_plist(name,di=di,bg=bg),f,sort_keys=False)

            ico = self.subst('$PI_ICNLOGO')
            if ico:
                f=open(join(d,'Contents','Resources',name+'.icns'),'wb')
                i=open(env.File(ico).abspath,'rb')
                f.write(i.read())
                f.close()
                i.close()

            res=[]
            for r in resources:
                res.extend(glob.glob(join(me,r)))

            res_dir = join(d,'Contents','Resources')
            for r in res:
                if os.path.isfile(r):
                    print('link',r,'to',res_dir)
                    os.link(r,join(res_dir,basename(r)))
                else:
                    print('copy',r,'to',res_dir)
                    mycopytree(r,join(res_dir,basename(r)))

        return self.Command(self.Dir(app,self.Dir(dir)),[],make_app)

    def make_package(self,name):

        env = self.Clone()
        env.Replace(PI_PACKAGENAME=name)

        def make_info(target,source,env):

            s = source[0].abspath
            d = target[0].abspath

            etc = env.subst('$ETCINSTALLDIR')
            f=open(d,'w')
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
            f.write('<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n')
            f.write('<plist version="1.0">\n')
            f.write('<array>\n')
            f.write('</array>\n')
            f.write('</plist>\n')
            f.close()

        infofile = env.File(name+'.pinfo',env.Dir('cinfo',env.Dir('$PKGDIR')))
        infonode = env.Command(infofile,env.Dir('$STAGEDIR'),make_info)

        def make_script(target,source,env):

            s = source[0].abspath
            d = target[0].abspath

            etc = env.subst('$ETCINSTALLDIR')
            f=open(d,'w')
            f.write('#!/bin/sh\n')
            f.write('export PI_PREFIX=%s\n' % env.subst('$INSTALLDIR'))
            f.write('export PI_ROOT=%s\n' % env.subst('$INSTALLROOTDIR'))
            f.write('export PI_RELEASE=%s\n' % env.subst('$PI_RELEASE'))
            f.write('export USER=`basename $HOME`\n')
            f.write('for script in %s/postflight-*\n' % (etc))
            f.write('do\n')
            f.write('  if test -x "$script"; then sh -c "$script"; fi\n')
            f.write('done\n')
            f.write('exit 0\n')
            f.close()
            os.chmod(d,0o755)

        scriptdir = env.Dir(name,env.Dir('script',env.Dir('$PKGDIR')))
        scriptfile = env.File('postinstall',scriptdir)
        scriptnode = env.Command(scriptfile,env.Dir('$STAGEDIR'),make_script)
        env.Depends(env.Alias('target-stage'),scriptnode)

        meta = env.shared.package_descriptions[name]
        v = meta['version'] or env.subst('$PI_RELEASE')
        pkgname='%s-%s.pkg' % (name.capitalize(),v)
        required = meta['required']

        pkgfile = env.File(pkgname,env.Dir('pkg',env.Dir('$PKGDIR')))

        def make_pkg(target,source,env):
            if not env['PI_BUNDLEPYTHON']:
                print('a package needs its own copy of Python: run python3 tools/get_python.py and build again')
                return 1
            cmd = 'pkgbuild --identifier com.eigenlabs.%s-%s --component-plist %s --scripts %s --version %s --root %s %s' % (name.capitalize(),v,infonode[0].abspath,scriptdir.abspath,v,source[0].abspath,target[0].abspath)
            print(cmd)
            os.system(cmd)
            env.sign(target[0].abspath);

        pkgnode = env.Command(pkgfile,env.Dir(env.subst('$STAGEDIR')),make_pkg)
        env.Depends(pkgnode,scriptnode)
        env.Depends(pkgnode,infonode)
        env.Alias('target-pkg',pkgnode)
        return pkgnode[0]

    def make_mpkg(self,name,pkgs):
        included_pkgnames = self.get_packages(name)
        included_pkgfiles = {}
        included_pkgnodes = {}
        included_pkgvers = {}
        pkg_path = []

        meta = self.shared.collections[name]
        v = self.subst('$PI_RELEASE')
        prereq = meta.get('prereq',[])

        for p in included_pkgnames:
            included_pkgvers[p] = v
            included_pkgnodes[p] = pkgs[p]
            included_pkgfiles[p] = os.path.basename(pkgs[p].abspath)
            d = os.path.dirname(pkgs[p].abspath)
            if d not in pkg_path:
                pkg_path.append(d)

        resdir = self.Dir(name,self.Dir('resources',self.Dir('$PKGDIR')))
        self.safe_mkdir(resdir.abspath)

        background = self.subst('$PI_BACKGROUND')
        if background and os.path.exists(background):
            shutil.copy(background,resdir.abspath)
        else:
            background = None

        license = self.subst('$PI_LICENSE')
        if license and os.path.exists(license):
            shutil.copy(license,resdir.abspath)
        else:
            license = None

        def pkg_info(env,target,source):
            d = target[0].abspath
            f=open(d+'','w')
            f.write('<?xml version="1.0" encoding="utf-8"?>\n')
            f.write('<installer-gui-script minSpecVersion="1">\n')
            f.write('<title>%s %s</title>\n' % (name,v))

            if license:
                f.write('<license file="%s"></license>\n' % os.path.basename(license))

            if background:
                f.write('<background file="%s"></background>\n' % os.path.basename(background))

            for pkg in included_pkgnames:
                f.write('  <pkg-ref id="%s"/>\n' % pkg.capitalize())

            f.write('  <options customize="never" allow-external-scripts="true" require-scripts="false" rootVolumeOnly="true"/>\n')

            if prereq:
                f.write('  <volume-check script="pm_volume_check();"/>\n')
                f.write('  <script>function pm_volume_check() {\n')

                for tf,m in prereq:
                    f.write("   if(!(system.files.fileExistsAtPath(my.target.mountpoint + '%s') == true)) { my.result.title = 'Failure'; my.result.message = '%s'; my.result.type = 'Fatal'; return false; }\n" % (tf,m))

                f.write('  return true;\n')
                f.write('  }\n')
                f.write('  </script>\n')


            f.write('  <choices-outline>\n')
            f.write('    <line choice="default">\n')

            for pkg in included_pkgnames:
                f.write('      <line choice="%s"/>\n' % pkg.capitalize())

            f.write('    </line>\n')
            f.write('  </choices-outline>\n')
            f.write('  <choice id="default"/>')

            for pkg in included_pkgnames:
                f.write('  <choice id="%s" visible="false">\n' % pkg.capitalize())
                f.write('    <pkg-ref id="%s"/>\n' % pkg.capitalize())
                f.write('  </choice>\n')
                f.write('  <pkg-ref id="%s" version="%s" onConclusion="none">%s</pkg-ref>\n' % (pkg.capitalize(),included_pkgvers[pkg],included_pkgfiles[pkg]))

            f.write('</installer-gui-script>\n')
            f.close()

        infoname = '%s-%s.pkgd' % (name,v)
        infonode = self.Command(self.File(infoname,self.Dir('info',self.subst('$PKGDIR'))),list(included_pkgnodes.values()),pkg_info)

        def pkg_file(env,target,source):
            d = target[0].abspath
            s = source[0].abspath
            pp = ''.join([' --package-path %s' % p for p in pkg_path])
            cmd = 'productbuild --resources %s --distribution %s %s %s' % (resdir.abspath,infonode[0].abspath,pp,d)
            print(cmd)
            os.system(cmd)
            env.sign(d);

        mpkgname = '%s-%s.pkg' % (name,v)
        mpkgnode = self.Command(self.File(mpkgname,self.subst('$PKGDIR')),infonode+list(included_pkgnodes.values()),pkg_file)
        self.Alias('target-mpkg',mpkgnode)
        return mpkgnode

    # one .dmg with everything in one app: see make_dmg.py
    def make_dmg(self,package):
        env = self.Clone()
        env.Replace(PI_PACKAGENAME=package)

        release = env.subst('$PI_RELEASE')
        version = release.split('-')[0]
        apps = {}

        for (name,(program,plist)) in env.shared.dmg_apps.items():
            # PostInstall is only for the installer
            if name == 'PostInstall':
                continue
            apps[name] = (program,dict(plist,
                CFBundleIdentifier='com.eigenlabs.'+name.lower(),
                CFBundleVersion=version,
                CFBundleShortVersionString=version,
                LSMinimumSystemVersion=env.subst('$PI_MACOSX_MIN')))

        documents = {
            'Alpha Quick Reference Guide.pdf': 'sys_init/alpha-setup.pdf',
            'Tau Quick Reference Guide.pdf': 'sys_init/tau-setup.pdf',
            'Licence.txt': 'COPYING',
        }

        def action(target,source,env):
            if not env['PI_BUNDLEPYTHON']:
                print('a .dmg needs its own copy of Python: run python3 tools/get_python.py and build again')
                return 1
            try:
                make_dmg.make_dmg(target[0].abspath,
                    release=env.Dir('$RELEASESTAGEDIR').abspath,
                    apps=apps,
                    icon=env.subst('$PI_ICNLOGO'),
                    documents=dict([ (n,env.File('#'+f).abspath) for (n,f) in documents.items() ]),
                    volume='EigenD '+release,
                    work=env.Dir('#tmp/dmg/work').abspath,
                    identity=os.environ.get('PI_SIGN_IDENTITY'),
                    profile=os.environ.get('PI_NOTARY_PROFILE'))
            except make_dmg.DmgError as e:
                print('no .dmg was made:',e)
                return 1

        # not in $PKGDIR, which every build empties
        dmg = env.Command(env.File('#tmp/dmg/EigenD-%s-%s.dmg' % (release,env.subst('$PI_ARCH'))),[],action)
        env.Depends(dmg,env.Alias('target-stage'))
        env.AlwaysBuild(dmg)
        env.Alias('target-dmg',dmg)

    def PiExternalRelease(self,version,compatible,organisation):
        if not self.PiRelease('contrib',compatible,compatible,organisation):
            return

        root = '/usr/local/pi'
        dist = os.path.join(root,'release-%s' % version)
        self.Append(LIBPATH=[os.path.join(dist,'bin')])
        self.Append(CPPPATH=[os.path.join(dist,'include')])

    def sign(self,tgt):
        cert = self.get('PI_CERTFILE')
        if cert:
            cmd = 'codesign -s "Eigenlabs Ltd" "%s"' % (tgt)
            print(cmd)
            os.system(cmd)

fastmark_template = """
static const __attribute((section("__DATA,__fastdata"))) __attribute__((used)) unsigned fastmark__ = 0;
"""
