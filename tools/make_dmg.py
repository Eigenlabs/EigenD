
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
# Make the EigenD .dmg on a Mac: put the release in one EigenD.app, sign it, put
# it in a disk image and have Apple notarise that.  Run by the build, for
# target-dmg.  See 'Making a .dmg' in README.
#
# EigenD.app/Contents/MacOS/EigenD        the EigenD program
# EigenD.app/Contents/Helpers/*.app       the apps EigenD opens, such as Workbench
# EigenD.app/Contents/Resources/release   everything else: bin, modules, python...
#
# picross/src/pic_resources.cpp finds the release and the helpers from this, and
# the programs find their libraries with the rpaths in darwin_tools.py.
#

import glob
import json
import os
import plistlib
import re
import shutil
import subprocess

from os.path import basename,dirname,join

main_app = 'EigenD'

# the parts of a release that EigenD uses when it runs
release_dirs = ('bin','modules','plugins','python','resources')

# the Mach-O files, for one or for more kinds of processor
macho_magic = (b'\xcf\xfa\xed\xfe',b'\xce\xfa\xed\xfe',b'\xca\xfe\xba\xbe',b'\xca\xfe\xba\xbf')

# What the programs may do under the hardened runtime, which notarising needs
entitlements = {
    # load plugins, which other companies have signed
    'com.apple.security.cs.disable-library-validation': True,
    # plugins may generate code, in the current way and in the older one
    'com.apple.security.cs.allow-jit': True,
    'com.apple.security.cs.allow-unsigned-executable-memory': True,
    # setups may use audio inputs
    'com.apple.security.device.audio-input': True,
}

class DmgError(Exception):
    pass

def run(*cmd):
    print(' '.join(cmd),flush=True)
    if subprocess.run(cmd).returncode:
        raise DmgError('%s failed' % ' '.join(cmd[:2]))

def output(*cmd):
    r = subprocess.run(cmd,stdout=subprocess.PIPE,text=True)
    if r.returncode:
        raise DmgError('%s failed' % ' '.join(cmd[:2]))
    return r.stdout

def write_app(contents,name,program,plist,icon):
    os.makedirs(join(contents,'MacOS'))
    os.makedirs(join(contents,'Resources'),exist_ok=True)

    # not a link to the program, because an app like that can't be signed
    shutil.copy2(program,join(contents,'MacOS',name))

    with open(join(contents,'PkgInfo'),'w') as f:
        f.write('APPL????')

    with open(join(contents,'Info.plist'),'wb') as f:
        plistlib.dump(plist,f)

    if icon:
        shutil.copyfile(icon,join(contents,'Resources',name+'.icns'))

def make_app(release,app,apps,icon):
    contents = join(app,'Contents')
    dest = join(contents,'Resources','release')

    for d in release_dirs:
        shutil.copytree(join(release,d),join(dest,d),symlinks=True)

    for (name,(program,plist)) in sorted(apps.items()):
        place = contents if name==main_app else join(contents,'Helpers',name+'.app','Contents')
        write_app(place,name,join(release,'bin',program),plist,icon)

def macho_files(root):
    found = []

    for (path,dirs,files) in os.walk(root):
        for f in files:
            f = join(path,f)
            if not os.path.islink(f):
                with open(f,'rb') as h:
                    if h.read(4) in macho_magic:
                        found.append(f)

    return sorted(found)

# A library from Homebrew, say, would work on this Mac and on no other
def check_libraries(files):
    bad = []

    for f in files:
        for line in output('otool','-L',f).splitlines():
            if not line.startswith('\t'):
                continue
            lib = line.strip().split(' (compatibility')[0]
            if basename(lib)!=basename(f) and not lib.startswith(('@','/usr/lib/','/System/')):
                bad.append('%s uses %s' % (f,lib))

    if bad:
        raise DmgError('these libraries are not part of EigenD or of macOS:\n'+'\n'.join(bad))

# The identity to sign with, or '-' to sign with none
def find_identity(wanted=None):
    if wanted:
        return wanted

    found = {}

    for line in output('security','find-identity','-v','-p','codesigning').splitlines():
        m = re.match(r'\s*\d+\)\s+([0-9A-F]{40})\s+"(Developer ID Application: .*)"',line)
        if m:
            found[m.group(1)] = m.group(2)

    if len(found)>1:
        raise DmgError('there is more than one certificate: set PI_SIGN_IDENTITY to the code of one of these\n'+
                       '\n'.join('%s %s' % i for i in found.items()))

    for (code,name) in found.items():
        print('signing as',name)
        return code

    return '-'

def sign(target,identity,*options):
    timestamp = '--timestamp=none' if identity=='-' else '--timestamp'
    run('codesign','--force','--sign',identity,timestamp,*options,target)

# From the inside out: a signature covers those of what is inside
def sign_app(app,identity,entitlements_file):
    program = ('--options','runtime','--entitlements',entitlements_file)
    release = join(app,'Contents','Resources','release')
    files = macho_files(release)
    check_libraries(files+macho_files(join(app,'Contents','MacOS'))+macho_files(join(app,'Contents','Helpers')))

    for f in files:
        # the programs are the files in bin which aren't libraries
        is_program = dirname(f)==join(release,'bin') and not f.endswith(('.dylib','.so'))
        sign(f,identity,*(program if is_program else ()))

    for helper in sorted(glob.glob(join(app,'Contents','Helpers','*.app'))):
        sign(helper,identity,*program)

    sign(app,identity,*program)
    run('codesign','--verify','--deep','--strict','--verbose=2',app)

def notarise(dmg,profile):
    print('sending',basename(dmg),'to Apple to be notarised, which can take some minutes',flush=True)

    # it can succeed as a command when Apple has said no
    r = subprocess.run(('xcrun','notarytool','submit',dmg,'--keychain-profile',profile,'--wait','--output-format','json'),
                       stdout=subprocess.PIPE,text=True)
    try:
        result = json.loads(r.stdout)
    except ValueError:
        result = {}

    if r.returncode or result.get('status')!='Accepted':
        print(r.stdout)
        if result.get('id'):
            subprocess.run(('xcrun','notarytool','log',result['id'],'--keychain-profile',profile))
        raise DmgError('%s was not notarised' % basename(dmg))

    run('xcrun','stapler','staple',dmg)
    run('spctl','--assess','--type','open','--context','context:primary-signature','--verbose=2',dmg)

# release    the staged release, with bin, modules and so on in it
# apps       name: (program in bin, Info.plist as a dictionary)
# documents  name in the disk image: file
# work       a directory for this to use
def make_dmg(dmg,release,apps,icon,documents,volume,work,identity=None,profile=None):
    shutil.rmtree(work,ignore_errors=True)
    root = join(work,volume)
    app = join(root,main_app+'.app')
    os.makedirs(root)
    os.makedirs(dirname(dmg),exist_ok=True)

    # so that a build which fails doesn't leave the last one
    if os.path.exists(dmg):
        os.unlink(dmg)

    identity = find_identity(identity)

    if profile and identity=='-':
        raise DmgError('PI_NOTARY_PROFILE is set, but there is no Developer ID Application certificate to sign with')

    make_app(release,app,apps,icon)

    entitlements_file = join(work,'entitlements.plist')
    with open(entitlements_file,'wb') as f:
        plistlib.dump(entitlements,f)

    sign_app(app,identity,entitlements_file)

    for (name,source) in documents.items():
        shutil.copyfile(source,join(root,name))

    os.symlink('/Applications',join(root,'Applications'))

    # finished under another name, so that a file with the right one is complete
    unfinished = join(work,basename(dmg))
    run('hdiutil','create','-volname',volume,'-srcfolder',root,'-fs','HFS+','-format','UDZO','-ov',unfinished)

    if identity!='-':
        sign(unfinished,identity,'--identifier','com.eigenlabs.eigend.dmg')
        if profile:
            notarise(unfinished,profile)

    os.rename(unfinished,dmg)
    shutil.rmtree(work,ignore_errors=True)

    print('made',dmg)

    if identity=='-':
        print('It is not signed, as there is no Developer ID Application certificate on this Mac.')
        print('It is for testing: other Macs will refuse to open it once it is downloaded.')
    elif not profile:
        print('It is signed but not notarised, as PI_NOTARY_PROFILE is not set.')
        print('It is for testing: other Macs will refuse to open it once it is downloaded.')
    else:
        print('It is signed and notarised.')
