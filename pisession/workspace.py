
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

from pi import atom,agent,action,errors,node,utils,defer,index,guid,logic,files,resource,state,rpc,defer,timeout,version,container,database
from pisession import registry,upgrade
from pi.logic.shortcuts import *
from pi.logic.terms import *

import picross
import piw
import sys
import random
import time
import os
import re
import glob
import traceback
import gc

rpc_chunksize = 1200
global_registry = None

def all_agents(snap):
    agents = []

    for i in range(0,snap.agent_count()):
        a = snap.get_agent_index(i)
        if a.get_checkpoint():
            agents.append(a.get_address())

    return agents

class Controller(state.Manager):

    def add_sync(self):
        r = defer.Deferred()
        if not self.__syncers and self.open():
            self.sync()
        self.__syncers.append(r)
        return r

    def __init__(self, workspace, address):
        self.address = address
        self.__workspace = workspace
        self.__volatile = 1
        self.__syncers = []
        self.__first_sync = True
        self.__saving = False

        (self.__agent,self.__created) = workspace.create_sink(address)

        sink = self.__agent.get_root()
        state.Manager.__init__(self,sink)

    def enable_save(self,e=True):
        self.__saving = e

    def client_sync(self):
        if self.get_data().is_dict() and not self.get_data().as_dict_lookup('volatile').is_null():
            self.__volatile = 1
        else:
            self.__volatile = 0

        state.Manager.client_sync(self)

        while self.__syncers:
            syncers = self.__syncers
            self.__syncers = []

            for s in syncers:
                s.succeeded()

        if self.__first_sync:
            self.__first_sync = False
            self.__workspace.agent_connected(self)

    def client_opened(self):
        state.Manager.client_opened(self)

    def close_client(self):
        print('controller closing',self.address)
        if not self.__first_sync:
            self.__workspace.agent_disconnected(self)

        # turn off saving, and checkpoint the setup
        # as of right now to avoid tracking the
        # tear down of the agent

        if self.__saving:
            self.__saving = False
            version = self.__agent.set_checkpoint()
            print('saved final state of',self.address,'as',version)
            checkpoint = self.__agent.checkpoint()
            checkpoint.set_type(self.__volatile)
            self.__workspace.set_agent(checkpoint)

        if not self.__volatile or (self.__created and self.__first_sync):
            print('erasing agent',self.address)
            self.__workspace.erase_agent(self.__agent)

        state.Manager.close_client(self)

    def manager_checkpoint(self):
        if self.__saving:
            if self.__agent.isdirty() or not self.__agent.get_checkpoint():
                self.__agent.set_type(self.__volatile)
                self.__agent.set_checkpoint()
                self.__workspace.set_agent(self.__agent)

    @defer.coroutine('internal error')
    def reload(self,snap,filename):
        t = time.time()
        yield self.add_sync()

        myid = self.servername_fq().as_string()

        version=snap.get_checkpoint()

        if not version:
            print(self.address,'nothing to load')
            yield defer.Coroutine.success([])

        diff = self.get_diff(snap.get_root(),state.Mapping()).render()

        spl = []
        while diff:
            s = diff[:rpc_chunksize]
            diff = diff[len(s):]
            spl.append(s)

        rve = []

        for (i,s) in enumerate(spl):
            r = rpc.invoke_rpc(myid,'loadstate','%d:%d:%s' % (i,len(spl),s))
            yield r
            if r.status() and len(r.args())>0:
                v = logic.parse_clause(r.args()[0])
                rve.extend(v)

        r = rpc.invoke_rpc(myid,'loadstate','%d:%d:%s' % (len(spl),len(spl),filename))
        yield r
        if r.status() and len(r.args())>0:
            v = logic.parse_clause(r.args()[0])
            rve.extend(v)

        yield defer.Coroutine.success(rve)

class AgentLoader:
    def __init__(self):
        self.module = None
        self.agent = None
        self.context = None
        self.address = None

    def __run(self,ctx,func,*args,**kwds):
        current_context = piw.tsd_snapshot()

        try:
            ctx.install()
            piw.tsd_lock()
            try:
                return func(*args,**kwds)
            finally:
                piw.tsd_unlock()
        finally:
            current_context.install()

    @utils.nothrow
    def __load(self,module,context,name,ordinal,enclosure,mordinal):
        a = module.main(context.getenv(),name,ordinal,enclosure,mordinal)
        return a

    @utils.nothrow
    def __quit(self):
        if self.agent:
            self.module.on_quit(self.agent)

    @utils.nothrow
    def __unload(self,destroy):
        if self.agent:
            self.module.unload(self.context.getenv(),self.agent,destroy)
            self.context.kill()
            self.context.clear()

    @utils.nothrow_ret(False)
    def load(self,module_name,scope,name,ordinal,enclosure=None,mordinal=None):
        self.unload(False)
        m = registry.import_module(module_name)
        c = piw.tsd_subcontext(m.isgui,scope,name)
        a = self.__run(c,self.__load,m,c,name,ordinal,enclosure,mordinal)

        if a:
            self.module = m
            self.agent = a
            self.context = c
            self.address = name
            return True

        c.kill()
        c.clear()
        return False

    def unload(self,destroy):
        if self.context is not None and self.agent is not None:
            self.__run(self.context,self.__unload,destroy)
            self.context = None
            self.agent = None
            self.module = None
            self.address = None

    def on_quit(self):
        if self.context is not None and self.agent is not None:
            self.__run(self.context,self.__quit)

class AgentFactory:
    def __init__(self,name,version,cversion,module):
        self.name=name
        self.version=version
        self.cversion=cversion
        self.module=module

    def dump(self):
        return self.module

class WorkspaceBackend:
    def start_gc(self):
        pass

    def stop_gc(self):
        pass

    def load_started(self,setup):
        pass

    def load_status(self,message,progress):
        pass

    def load_ended(self,errors=[]):
        pass


class Workspace(atom.Atom):
    def __init__(self,name,backend,registry,enclosure=None):
        atom.Atom.__init__(self)
        self.__backend = backend
        self.__registry = registry
        self.__meta = container.PersistentMetaData(self,'agents',asserted=self.__asserted,retracted=self.__retracted,canonicalise=self.__canonicalise)
        self.__name = name
        self.__enclosure = enclosure

        self.__load_queue = []
        self.__load_result = None
        self.__load_errors = None
        self.__load_path = None
        self.__busy = None
        self.__abort = False

        self.__owner = "~a"

        self.__dbfile = resource.user_resource_file(resource.global_dir,"%s-%s" % (resource.current_setup,name))

        if resource.os_path_exists(self.__dbfile):
            resource.os_remove(self.__dbfile)

        self.database = state.open_database(self.__dbfile,True)
        self.trunk = self.database.get_trunk()
        upgrade.set_version(self.trunk,version.version)
        self.flush()

        self.index = index.Index(lambda a: Controller(self,a),False)

    def set_enclosure(self,enclosure):
        self.__enclosure = enclosure

        for m in self.index.members():
            ma = m.address
            qa = self.index.to_absolute(ma)
            r = rpc.invoke_async_rpc(qa,'set_enclosure',enclosure)


    def shutdown(self):
        self.close_server()
        self.database.close()
        if resource.os_path_exists(self.__dbfile):
            resource.os_remove(self.__dbfile)

    def listmodules_rpc(self,arg):
        modules = []

        for mslug in self.__registry.modules():
            mname = ' '.join([s.capitalize() for s in mslug.split('_')])
            mordinals = tuple(self.find_all_ordinals(mslug))
            modules.append(logic.make_term('module',mname,'%s Agent' % mname,mordinals))

        return logic.render_termlist(tuple(modules))


    def addmodule_rpc(self,plugin_def):
        plugin_def = logic.parse_term(plugin_def)

        assert(logic.is_pred(plugin_def,'module') and plugin_def.arity>0)

        plugin_name = plugin_def.args[0]
        plugin_slug = '_'.join([w.lower() for w in plugin_name.split()])
        factory = self.__registry.get_module(plugin_slug)

        if not factory:
            return defer.failure('no such agent')

        if plugin_def.arity>1:
            plugin_ordinal = plugin_def.args[1]
        else:
            plugin_ordinal = 0

        class DummyDelegate():
            def __init__(self):
                self.errors = []
            def add_error(self,msg):
                self.errors.append(msg)

        delegate = DummyDelegate()
        plugin_addr = self.create(factory,delegate,ordinal=plugin_ordinal)

        if not plugin_addr:
            return defer.failure(','.join(delegate.errors))

        print('created',plugin_addr,'as',plugin_slug)
        return defer.success(plugin_addr)

    def flush(self,tag=''):
        cp=self.trunk.save(piw.tsd_time(),tag)
        self.database.flush()
        return cp

    def __doload(self):
        while self.__load_queue:
            f = self.__load_queue[0]
            s = self.find_agent(f.address)

            if not s:
                print('skipped',f.address)
                self.__load_queue = self.__load_queue[1:]
                f.enable_save()
                continue

            def ok(*args,**kwds):
                if self.__load_queue and self.__load_queue[0]==f:
                    self.__load_queue = self.__load_queue[1:]

                if self.__load_result:
                    self.__load_result(True,n,f.address)

                if self.__load_errors is not None:
                    self.__load_errors.extend(args[0])

                f.enable_save()
                self.__doload()

            def not_ok(*args,**kwds):
                if self.__load_queue and self.__load_queue[0]==f:
                    self.__load_queue = self.__load_queue[1:]

                if self.__load_result:
                    self.__load_result(False,n,f.address)

                f.enable_save()
                self.__doload()

            n = s.get_name()

            if self.__abort:
                self.__load_result(False,n,f.address)
            else:
                r = f.reload(s,self.__load_path)
                r.setCallback(ok).setErrback(not_ok)
                if self.__load_result:
                    self.__load_result(None,n)

            break

    @defer.coroutine('internal error')
    def post_load(self,path):
        for m in self.index.members():
            ma = m.address
            qa = self.index.to_absolute(ma)
            yield rpc.invoke_rpc(qa,'postload',path)


    def call_load_status(self,*args,**kwds):
        if self.__abort:
            self.__backend.load_status("Aborting load",100)
        else:
            self.__backend.load_status(*args,**kwds)

    @defer.coroutine('internal error')
    def load_file(self,path,upgrade_flag = False,post_load = True):

        while self.__busy is not None:
            print('waiting for current load/save operation to complete')
            r = defer.Deferred()
            self.__busy.append(r)
            self.__abort = True
            self.call_load_status()
            yield r

        self.__busy = []
        self.__abort = False
        label = upgrade.split_setup(os.path.basename(path))[1]

        self.__backend.load_started(label)
        self.__backend.stop_gc()
        self.call_load_status('Preparing',0)

        if self.__abort:
            yield defer.Coroutine.success('aborted')

        snapshot = self.__backend.run_foreground_sync(upgrade.prepare_file,path,version.version)
        print('loading from version',snapshot.version(),'in',path)
        agents = set(all_agents(snapshot))

        for m in self.index.members():
            if self.__abort:
                yield defer.Coroutine.success('aborted')

            ma = m.address
            m.enable_save(False)
            if ma in agents:
                qa = self.index.to_absolute(ma)
                r = rpc.invoke_rpc(qa,'preload',path)
                yield r

        r = self.__load1(snapshot,label,path)
        yield r
        yield self.index.sync()
        e = r.args()[0]

        if post_load:
            self.call_load_status('Final Initialisation',100)
            yield self.post_load(path)

        self.call_load_status('Cleaning up',100)
        yield timeout.Timer(1000)

        self.__backend.start_gc()

        if e:
            self.__backend.load_ended(e)
        else:
            self.__backend.load_ended()

        if self.__busy:
            busy_copy = self.__busy[:]
            self.__busy = None
            for b in busy_copy:
                b.succeeded()
        else:
            self.__busy = None

        yield defer.Coroutine.completion(r.status(),e)

    def __load1(self,snapshot,label,path):
        mapping = state.Mapping()
        self.trunk.copy(snapshot,mapping,True)
        self.__load_path = path

        self.flush(label)

        self.__load_queue = []
        self.__load_errors = []
        pending = set()
        parked = set()
        total = 0

        r = defer.Deferred()
        r2 = defer.Deferred()
        w = timeout.Watchdog(r2,False,'load timeout')

        for i in range(0,self.trunk.agent_count()):
            a = self.trunk.get_agent_index(i)
            addr = a.get_address()
            if a.get_type()==0:
                pending.add(a.get_address())
            if a.get_type()==1:
                parked.add(a.get_address())

        total = len(pending)
        start = time.time()

        def progress(status,n,*args,**kwds):
            if status is not None:
                try: pending.discard(args[0])
                except: pass
                w.enable(5000)
            else:
                w.disable()

            p = len(pending)
            print('loaded:',total-p,total,'in',time.time()-start,'s',n)
            if not p:
                r2.succeeded()
            else:
                self.call_load_status(n,100*(total-p)//total)

        def watchdog(status,*args,**kwds):
            self.__load_result = None

            if status:
                r.succeeded(self.__load_errors)
            else:
                print('watchdog fired; load failed')
                print(pending)
                self.__load_errors.append('These did not finish loading: %s' % ', '.join(sorted(pending)))
                r.failed(self.__load_errors)

            self.__load_errors = None

        w.setCallback(watchdog,True).setErrback(watchdog,False)
        self.__load_result = progress

        for c in self.index.members():
            if c.address in pending or c.address in parked:
                self.__load_queue.append(c)

        self.__doload()
        return r

    def __findversion(self,ver):
        snap = self.database.get_trunk()

        while True:
            p = snap.previous()
            v = snap.version()
            if v==ver: return snap
            if not p: break
            snap = self.database.get_version(p)

        return None


    @defer.coroutine('internal error')
    def save_file(self,filename,description=''):
        if self.__busy is not None:
            yield defer.Coroutine.failure('Another save or load is in progress')

        self.__busy = []

        yield self.index.sync()

        agents = set(all_agents(self.trunk))

        print('presave pass')
        for m in self.index.members():
            ma = m.address
            if ma in agents:
                qa = self.index.to_absolute(ma)
                print('presave',qa)
                r = rpc.invoke_rpc(qa,'presave',filename)
                yield r
                print('presaved',qa)


        print('save syncing')
        yield self.index.sync()
        print('save synced')
        m = [ c.address for c in self.index.members() ]

        print('save parking')
        for i in range(0,self.trunk.agent_count()):
            agent = self.trunk.get_agent_index(i)
            address = agent.get_address()

            if address in m or agent.get_type()!=0:
                continue
            
            self.trunk.erase_agent(agent)
            checkpoint = agent.checkpoint()
            checkpoint.set_type(1)
            self.trunk.set_agent(checkpoint)

        print('save parked')
        cp = self.flush('saved')
        snap = self.database.get_version(cp)

        def save_tweaker(snap,src_snap):
            upgrade.set_upgrade(snap,False)
            upgrade.set_description(snap,description)

        upgrade.copy_snap2file(snap,filename,tweaker=save_tweaker)

        print('save waking busy waiters')
        if self.__busy:
            busy_copy = self.__busy[:]
            self.__busy = None
            for b in busy_copy:
                b.succeeded()
        else:
            self.__busy = None

        print('save woke busy waiters')
        yield defer.Coroutine.success()

    def server_opened(self):
        atom.Atom.server_opened(self)
        piw.tsd_index('<%s:main>'%self.__name,self.index)

    def close_server(self):
        self.index.close_index()
        atom.Atom.close_server(self)

    def find_agent(self,address):
        for i in range(0,self.trunk.agent_count()):
            a = self.trunk.get_agent_index(i)

            if a.get_address() == address and a.get_checkpoint():
                return a.checkpoint()

        return None

    def agent_disconnected(self,controller):
        if controller in self.__load_queue:
            self.__load_queue.remove(controller)

    def agent_connected(self,controller):
        if controller not in self.__load_queue:
            self.__load_queue.append(controller)
            if len(self.__load_queue)==1:
                self.__doload()

    def create_sink(self,address):
        for i in range(0,self.trunk.agent_count()):
            a = self.trunk.get_agent_index(i)

            if a.get_address() == address:
                return (a,False)

        return (self.trunk.get_agent_address(0,address,True),True)


    def __relation(self,address):
        return 'create(cnc("%s"),role(by,[cnc(%s)]))' % (address,self.__owner)

    def erase_agent(self,a):
        self.trunk.erase_agent(a)
        self.flush()

    def set_agent(self,a):
        self.trunk.set_agent(a)
        self.flush()

    def check_address(self,address):
        found = [False]

        def visitor(v,s):
            if v.args[0]==address:
                found[0] = True

        self.__meta.visit(visitor)
        return found[0]

    def check_ordinal(self,name,ordinal):
        ordinals = self.find_all_ordinals(name)
        return ordinal in ordinals

    def find_all_ordinals(self,name):
        ordinals = []

        for i in range(0,self.trunk.agent_count()):
            a = self.trunk.get_agent_index(i)
            r = a.get_root().get_data();
            if(r.is_dict()):
                slug = r.as_dict_lookup("plugin");
                if slug.is_string() and slug.as_string()==name:
                    cordinal = r.as_dict_lookup("cordinal")
                    mordinal = r.as_dict_lookup("ordinal")
                    ordinal = 0
                    if cordinal.is_long(): ordinal=cordinal.as_long();
                    if mordinal.is_long(): ordinal=mordinal.as_long();
                    if ordinal: ordinals.append(ordinal)

        return ordinals

    def find_new_ordinal(self,name):
        ordinals = self.find_all_ordinals(name)

        if ordinals:
            return max(ordinals)+1

        return 1

    def __canonicalise(self,signature):
        (address,plugin,version,cversion,ordinal) = signature.args
        module = self.__registry.get_compatible_module(plugin,cversion)
        new_signature = logic.make_term('a',address,module.name,module.version,module.cversion,ordinal)
        print('canonicalised ',signature,' to ',new_signature)
        return new_signature


    def set_owner(self,owner):
        self.__owner = owner or "~a"
        print("set owner", self.__owner)
        self.clear_frelation();

        def visitor(v,s):
            self.add_frelation(self.__relation(v.address))

        self.__meta.visit(visitor)

    def __asserted(self,signature,delegate,mordinal=None):
        print('loading',signature,'into enclosure',self.__enclosure)
        (address,plugin,version,cversion,cordinal) = signature.args
        factory = self.__registry.get_compatible_module(plugin,cversion)

        if not factory:
            delegate.add_error("No plugin for %s version %s" % (plugin,cversion))
            return None

        print('relation:',self.__relation(address))
        self.add_frelation(self.__relation(address))
        agent = AgentLoader()
        if agent.load(factory.module,self.__name,address,cordinal,self.__enclosure,mordinal):
            return agent

        delegate.add_error("Problems loading plugin %s" % plugin)
        return None

    def __retracted(self,signature,plugin,destroy):
        print('unloading',signature,'destroy=',destroy)
        self.del_frelation(self.__relation(signature.args[0]))
        plugin.unload(destroy)
        return True

    def unload(self,address,destroy=False):
        if self.__meta.retract_state(lambda v,s: v.args[0]==address,destroy):
            return True
        return False

    def unload_all(self,destroy=False):
        self.__meta.clear(destroy)

    def on_quit(self):
        # call on_quit for all plugins
        # there is no plugin for an agent which didn't load
        def visitor(v,s):
            if s is not None:
                s.on_quit()

        self.__meta.visit(visitor)

    def find_cordinal(self,name,preferred_ordinal):
        ordinal = [0,False]

        def visitor(v,s):
            if v.args[1]==name:
                vordinal = v.args[4]
                ordinal[0] = max(vordinal,ordinal[0])
                if vordinal==preferred_ordinal:
                    ordinal[1]=True

        self.__meta.visit(visitor)

        if ordinal[1]:
            return ordinal[0]+1

        return preferred_ordinal


    def create(self,factory,delegate,address=None,ordinal=0):
        if ordinal:
            if self.check_ordinal(factory.name,ordinal):
                delegate.add_error('%s %d already exists' % (factory.name,ordinal))
                return None
        else:
            ordinal = self.find_new_ordinal(factory.name)

        cordinal = self.find_cordinal(factory.name,ordinal)

        if address:
            if self.check_address(address):
                delegate.add_error('%s already exists at given address' % (factory.name))
                return None
        else:
            address = guid.toguid("%s%d" % (factory.name,cordinal))


        print('assigned cordinal',cordinal,'to',factory.name)
        signature = logic.make_term('a',address,factory.name,factory.version,factory.cversion,cordinal)

        plugin_state = self.__asserted(signature,delegate,ordinal)

        if not plugin_state:
            return None

        plugin = self.__meta.assert_state(signature,delegate=delegate, state=plugin_state)

        if not plugin:
            return None

        return address

def get_registry():
    global global_registry
    if global_registry is None:
        global_registry = create_registry()

    return global_registry

def create_registry():
    r=registry.Registry(AgentFactory)
    r.dump(lambda m: m.dump())
    return r
