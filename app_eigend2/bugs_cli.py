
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

from pi import resource,utils
from app_eigend2 import version

import zipfile
import glob
import os.path
import base64
import http.client
import mimetypes
import os
import datetime
import optparse
import sys

class HttpError(RuntimeError):
    pass

def file_bug(user,email,subj,desc):
    try:
        zf = resource.get_bugfile()
        zip = zipfile.ZipFile(zf, 'w')

        zip.writestr('description',desc)
        zip.writestr('user',user)
        zip.writestr('email',email)
        zip.writestr('subject',subj)

        zip.writestr('bugreport.txt', "From: %s <%s>\n\nSubject: %s\n\n%s\n" % (user,email,subj,desc))

        def_state_file = resource.user_resource_file(resource.global_dir,resource.current_setup)
        for statefile in resource.glob_glob(def_state_file+'*'):
            zip.write(statefile,os.path.join('Setup',os.path.basename(statefile)),compress_type=zipfile.ZIP_DEFLATED)

        # add the crash reports of today to the bug report
        if resource.is_macosx():
            diag = os.path.expanduser("~/Library/Logs/DiagnosticReports")
            today = datetime.date.today().strftime("_%Y-%m-%d-")
            if resource.os_path_isdir(diag):
                for crashfile in resource.glob_glob("%s/eigen*%s*.crash" % (diag, today)):
                    zip.write(crashfile,os.path.join("Crash",os.path.basename(crashfile)),compress_type=zipfile.ZIP_DEFLATED)
                for crashfile in resource.glob_glob("%s/Workbench*%s*.crash" % (diag, today)):
                    zip.write(crashfile,os.path.join("Crash",os.path.basename(crashfile)),compress_type=zipfile.ZIP_DEFLATED)
        
        #core_files = resource.glob_glob('/cores/*')
        #if core_files:
        #    zip.write( core_files[0],compress_type=zipfile.ZIP_DEFLATED)

        log_folder = resource.user_resource_dir(resource.log_dir)
        for file in resource.glob_glob(os.path.join(log_folder,"*")):
            path,filename = os.path.split(file)
            full_path = os.path.join('Log',filename)
            zip.write(file,full_path,compress_type=zipfile.ZIP_DEFLATED )    
        
        zip.close()
    except:
        utils.log_exception()


def post_multipart(host, selector, fields, files):
    """
    Post fields and files to an http host as multipart/form-data.
    fields is a sequence of (name, value) elements for regular form fields.
    files is a sequence of (name, filename, value) elements for data to be uploaded as files
    Return the server's response page.
    """
    content_type, body = encode_multipart_formdata(fields, files)
    h = http.client.HTTPConnection(host)
    try:
        h.request('POST', selector, body, {'content-type': content_type})
        reply = h.getresponse()
        if reply.status!=200:
            raise HttpError('%s (%d)' % (reply.reason,reply.status))
    finally:
        h.close()

def encode_multipart_formdata(fields, files):
    """
    fields is a sequence of (name, value) elements for regular form fields.
    files is a sequence of (name, filename, value) elements for data to be uploaded as files
    The values are bytes, and so is the body
    Return (content_type, body) ready for an http.client.HTTPConnection
    """
    BOUNDARY = '----------ThIs_Is_tHe_bouNdaRY_$'
    CRLF = b'\r\n'
    L = []
    for (key, value) in fields:
        L.append(('--' + BOUNDARY).encode())
        L.append(('Content-Disposition: form-data; name="%s"' % key).encode())
        L.append(b'')
        L.append(value)
    for (key, filename, value) in files:
        L.append(('--' + BOUNDARY).encode())
        L.append(('Content-Disposition: form-data; name="%s"; filename="%s"' % (key, filename)).encode())
        L.append(('Content-Type: %s' % get_content_type(filename)).encode())
        L.append(b'Content-Transfer-Encoding: base64')
        L.append(b'')
        L.append(base64.encodebytes(value))
    L.append(('--' + BOUNDARY + '--').encode())
    L.append(b'')
    body = CRLF.join(L)
    content_type = 'multipart/form-data; boundary=%s' % BOUNDARY
    return content_type, body

def get_content_type(filename):
    return mimetypes.guess_type(filename)[0] or 'application/octet-stream'

def get_bug():
    dir = resource.user_resource_dir(resource.bugs_dir,version='')
    print('checking '+dir)
    bugs = resource.glob_glob(os.path.join(dir,'*.zip'))
    return bugs[0] if bugs else None

def send_bug(bug):
    zip = zipfile.ZipFile(bug, 'r')
    subject = zip.read('subject')
    user = zip.read('user')
    email = zip.read('email')
    description = zip.read('description')

    fields = (('subject',subject),('from',email),('description',description))
    files = (('report','report.zip',resource.file_open(bug,'rb').read()),)

    post_multipart('www.eigenlabs.com','/bugfiler/', fields, files)

def send_one_bug():
    bug = get_bug()

    if not bug:
        return 0

    try:
        print('sending '+bug)
        send_bug(bug)
        resource.os_unlink(bug)
        print('sent '+bug)
        return 1
    except:
        print('failed to send '+bug)
        return -1

class BugsLogger(object):
    def __init__(self,name):
        self.name = name
        self.logfile = resource.open_logfile(name)

    def write(self,msg):
        if self.logfile:
            self.logfile.write(msg)
            self.logfile.flush()
        else:
            print(self.name,msg, end=' ', file=sys.__stdout__)

    def flush(self):
        # Python flushes sys.stdout when it exits
        pass

def cli():
    parser = optparse.OptionParser()
    parser.add_option('--stdout',action='store_true',dest='stdout',default=False,help='log to stdout')

    x = [ a for a in sys.argv if not a.startswith('-psn') ]
    (opts,args) = parser.parse_args(x)

    name = 'eigenbugreporter1'

    lock = resource.LockFile(name)
    if not lock.lock():
        print('cannot get lock: aborting')
        sys.exit(-1)

    if not opts.stdout:
        sys.stdout = BugsLogger(name)

    print('starting bugfiler')
    try:
        print('bugfiler running')
        while send_one_bug()>0:
            print('more bugs to send')
            continue
        print('bugfiler done')
    except:
        import traceback
        print('exception raised') 
        print('start traceback:')
        exeinfo = traceback.format_exc(limit=None)
        print(exeinfo)
        picross.exit(0)

    print('bugfiler exiting')
