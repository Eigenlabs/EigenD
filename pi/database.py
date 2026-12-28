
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

import piw
import sys
import time
import pibelcanto

from pi import compat,const,logic,paths,proxy,action,utils,index,defer,constraints,rpc
from pi.logic.shortcuts import *

rules_database = """
    db_relation(connect,cnc(FROMID),[role(to,[instance(TOID)])]) :- @ssmaster(TOID,FROMID).

    connect_contains(A,A).
    connect_contains(A,B) :- @partof(B,A), @not(@protocol(explicit,B)).
    connect_contains(A,B) :- @assocwith_direct(B,A), @not(@protocol(explicit,B)).

    connect_isinput(O) :- @name(input,O).
    connect_isinput(O) :- @protocol(input,O).
    connect_isoutput(O) :- @name(output,O).
    connect_isoutput(O) :- @protocol(output,O).

    connect_inputs(W,OL)  :- @is(OL,$alluniq(O,connect_contains(W,O),connect_isinput(O))).
    connect_outputs(W,OL) :- @is(OL,$alluniq(O,connect_contains(W,O),connect_isoutput(O))).

    connect_revoutputs(T,OL) :- @is(OL, $alluniq(O,connect_contains(T,O),connect_isoutput(O),@protocol(revconnect,O))).
    connect_revinputs(F,OL) :- @is(OL, $alluniq(O,connect_contains(F,O),connect_isinput(O),@protocol(revconnect,O))).

    connect_tosplit(T,OOUT,OIN) :- connect_inputs(T,OIN), connect_revoutputs(T,OOUT).
    connect_fromsplit(F,OOUT,OIN) :- connect_outputs(F,OOUT), connect_revinputs(F,OIN).

    find_connections(F,T,TL) :- @is(TL,$alluniq(O,connect_contains(T,O),@master(O,OM),connect_contains(F,OM))).

    dump_contains(O,P) :- @assocwith_extended(PP,O), @partof(P,PP).
    dump_connections0(P,T,P) :- @master(P,T).
    dump_connections0(P,P,T) :- @master(T,P).
    dump_connections(O,F,T) :- dump_contains(O,P),dump_connections0(P,F,T).
    dump_connections(O,F,T) :- dump_connections0(O,F,T).

    unconnect_candidate(T,[O,OM]) :- connect_contains(T,O),connect_isinput(O),@master(O,OM).
    unconnect_candidate(T,[OM,O]) :- connect_contains(T,O),connect_isoutput(O),@protocol(revconnect,O),@master(OM,O).
    unconnect_list(T,L) :- @is(L,$alluniq(O,unconnect_candidate(T,O))).

    input_list_candidate(T,O) :- connect_contains(T,O),connect_isinput(O).
    input_list_candidate(T,O) :- connect_contains(T,O),connect_isoutput(O),@protocol(revconnect,O).
    input_list(T,L) :- @is(L,$alluniq([O,None],input_list_candidate(T,O))).

    unconnect_from_candidate(T,F,[O,OM]) :- connect_contains(T,O),connect_isinput(O),@master(O,OM), connect_contains(F,OM).
    unconnect_from_candidate(T,F,[OM,O]) :- connect_contains(T,O),connect_isoutput(O),@protocol(revconnect,O),@master(OM,O), connect_contains(F,OM).
    unconnect_from_list(T,F,L) :- @is(L,$alluniq(O,unconnect_from_candidate(T,F,O))).
    """

def popset(s):
    if s:
        return compat.ordered(s)[0]
    return None

def filter_term(filt,term):
    if isinstance(term,str) and term.startswith('<'):
        return filt(term)

    if isinstance(term,tuple):
        return tuple([filter_term(filt,t) for t in term])

    if isinstance(term,list):
        return [filter_term(filt,t) for t in term]

    if not logic.is_term(term):
        return term

    return logic.make_term(term.pred,*filter_term(filt,term.args))

class VerbProxy(compat.Ordered):
    def __init__(self,db,namespace,database_id,schema):
        self.__database = db
        self.__database_id = database_id
        self.__usable_id = db.to_usable_id(database_id)
        self.__index = schema.args[0]
        self.__namespace = namespace

        schema = schema.args[1]

        if not logic.is_term(schema) or not logic.is_list(schema.args[0]):
            raise RuntimeError("invalid verb schema")

        self.__mods = set(schema.args[0])
        self.__options = None 
        self.__fixed = None
        self.__verbname = schema.pred
        self.__constraints = dict()
        self.__order = []

        if schema.args[1]:
            self.__dis = self.to_database(schema.args[1])
        else:
            self.__dis = database_id

        if self.__dis.startswith('global_'):
            self.__subject = None
        else:
            self.__subject = paths.id2server(database_id)

        for r in schema.args[2:]:
            if logic.is_pred(r,'role'):
                role = r.args[0]
                if self.__fixed is None:
                    self.__fixed = set()
                self.__fixed.add(role)
                self.__constraints[role] = self.convert_result(r.args[1])
                self.__order.append(role)
            if logic.is_pred(r,'option'):
                role = r.args[0]
                if self.__options is None:
                    self.__options = set()
                self.__options.add(role)
                self.__constraints[role] = self.convert_result(r.args[1])
                self.__order.append(role)

    def to_database(self,cid):
        if not isinstance(cid,str): return cid
        return self.__database.to_database_id(cid,scope=self.__namespace)

    def to_relative(self,did):
        if not isinstance(did,str): return did
        return paths.to_relative(did,scope=self.__namespace)

    def name(self):
        return self.__verbname

    def namespace(self):
        return self.__namespace

    def fullname(self):
        if self.__mods:
            return '%s %s' % (' '.join(self.__mods),self.__verbname)
        else:
            return self.__verbname

    def order(self):
        return self.__order

    def disambiguator(self):
        return self.__dis

    def constraints(self):
        return self.__constraints

    def mods(self):
        return self.__mods

    def fixed_roles(self):
        return self.__fixed

    def option_roles(self):
        return self.__options

    def subject(self):
        return self.__subject

    def __hash__(self):
        return hash((self.__database_id,self.__index))

    def compare_to(self,other):
        if self is other: return 0
        if not isinstance(other,VerbProxy): return 1
        return compat.compare((self.__database_id,self.__index),(other.__database_id,other.__index))

    def convert_args(self,term):
        t2 = filter_term(self.to_relative,term)
        return t2

    def convert_result(self,term):
        t2 = filter_term(self.to_database,term)
        return t2

    @defer.coroutine('internal error')
    def invoke(self, interp, *args):
        interpid = str(id(interp))

        verb_args = action.marshal((interpid,self.__index)+self.convert_args(args))
        r = rpc.invoke_rpc(self.__usable_id,'vinvoke',verb_args)

        yield r
        rv = r.args()[0]

        if not r.status():
            yield defer.Coroutine.failure(rv or 'rpc error')

        rv = self.convert_result(action.unmarshal(rv))
        print('verb returns',rv)
        yield defer.Coroutine.success(*rv)

    @defer.coroutine('internal error')
    def find(self, interp, *args):
        verb_args = action.marshal((self.__index,)+self.convert_args(args))
        r = rpc.invoke_rpc(self.__usable_id,'vfind',verb_args)

        yield r
        rv = r.args()[0]

        if not r.status():
            yield defer.Coroutine.failure(rv or 'rpc error')

        rv = self.convert_result(action.unmarshal(rv))
        print('verb defer returns',rv)
        yield defer.Coroutine.success(rv)

    @defer.coroutine('internal error')
    def cancel(self,interp,*args):
        verb_args = action.marshal((self.__index,)+self.convert_args(args))
        r = rpc.invoke_rpc(self.__usable_id,'vcancel',verb_args)

        yield r
        rv = r.args()[0]

        if not r.status():
            yield defer.Coroutine.failure(rv or 'rpc error')

        rv = self.convert_result(action.unmarshal(rv))
        print('verb defer returns',rv)
        yield defer.Coroutine.success(rv)

    def __str__(self):
        return "<verb %s:%s>" % (self.__database_id,self.__index)

    def __repr__(self):
        return "<verb %s:%s>" % (self.__database_id,self.__index)

    def id(self):
        return self.__database_id

    # this name hides the defer module for the rest of the class, so keep it last
    @defer.coroutine('internal error')
    def defer(self, interp, *args):
        verb_args = action.marshal((self.__index,)+self.convert_args(args))
        r = rpc.invoke_rpc(self.__usable_id,'vdefer',verb_args)

        yield r
        rv = r.args()[0]

        if not r.status():
            yield defer.Coroutine.failure(rv or 'rpc error')

        rv = self.convert_result(action.unmarshal(rv))
        print('verb defer returns',rv)
        yield defer.Coroutine.success(rv)

class Relation:
    def __init__(self,r,o,c):
        self.r = r
        self.o = o
        self.c = c
    def __key(self):
        return (self.r.name,self.o,self.c)
    def __eq__(self,other):
        if not isinstance(other,Relation):
            return NotImplemented
        return self.__key() == other.__key()
    def __hash__(self):
        return hash(self.__key())
    def __str__(self):
        return "%s(%s,%s)" % (self.r.name,self.o,self.c)
    def __repr__(self):
        return self.__str__()

class RelationCache:

    def __init__(self,name):
        self.name = name
        self.__rules = dict()
        self.__rights = dict()
        self.__lefts = dict()
        self.__trights = dict()
        self.__tlefts = dict()
        self.__erights = dict()
        self.__elefts = dict()

    @staticmethod
    def __add(d,k,o):
        d[k] = d.get(k,frozenset()).union((o,))

    @staticmethod
    def __discard(d,k,o):
        x = d.get(k,frozenset())
        x = x.difference((o,))

        if x:
            d[k]=x
        else:
            del d[k]

    def iterrules(self, filter=''):
        return iter(self.__rules)

    def assert_relation(self,rel):
        r = self.__rules.get(rel)
        if r is not None:
            r[0] = r[0]+1
            return rel

        self.__rules[rel] = [1]
        self.__add(self.__lefts,rel.c,rel.o)
        self.__add(self.__rights,rel.o,rel.c)

        dirty = set()
        dirty.update(self.__tlefts.get(rel.o,set()))
        dirty.update(self.__trights.get(rel.c,set()))
        dirty.add(rel.o)
        dirty.add(rel.c)
        self.__rebuild(dirty)

        return rel

    def retract_relation(self,rel):
        r = self.__rules.get(rel)
        r[0] = r[0]-1
        if r[0] > 0:
            return

        del self.__rules[rel]
        self.__discard(self.__rights,rel.o,rel.c)
        self.__discard(self.__lefts,rel.c,rel.o)

        dirty=set()
        dirty.update(self.__tlefts.get(rel.o,set()))
        dirty.update(self.__trights.get(rel.c,set()))
        dirty.add(rel.o)
        dirty.add(rel.c)
        self.__rebuild(dirty)

    def __rebuild(self,dirty):
        for o in dirty:
            self.__trights[o] = self.__rebuild1(self.__rights,o)
            self.__tlefts[o] = self.__rebuild1(self.__lefts,o)
            self.__erights[o] = self.__trights[o].union((o,))
            self.__elefts[o] = self.__tlefts[o].union((o,))

    def __rebuild1(self,rel,o):
        x = set()
        p = set((o,))

        while p:
            p1 = p.pop()
            n = rel.get(p1,set()).difference(x)
            x.update(n)
            p.update(n)

        return frozenset(x)

    def extended_relation(self,o,c):
        return c in self.__erights.get(o,frozenset([o]))

    def extended_rights(self,o):
        return self.__erights.get(o,frozenset([o]))

    def extended_lefts(self,c):
        return self.__elefts.get(c,frozenset([c]))

    def direct_relation(self,o,c):
        return c in self.__rights.get(o,frozenset())

    def direct_rights(self,o):
        return self.__rights.get(o,frozenset())

    def direct_lefts(self,c):
        return self.__lefts.get(c,frozenset())

    def relation(self,o,c):
        return c in self.__trights.get(o,frozenset())

    def rights(self,o):
        return self.__trights.get(o,frozenset())

    def lefts(self,c):
        return self.__tlefts.get(c,frozenset())

    def pred_relation_extended(self,engine,term,env):
        if term.arity != 2: return False
        term = logic.expand(term,env)
        left = term.args[0]
        right = term.args[1]

        if logic.is_bound(left):
            if logic.is_bound(right):
                return self.extended_relation(left,right)

            r = []
            for c in compat.ordered(self.extended_rights(left)):
                env_copy = env.copy()
                if logic.unify(c,env,right,env_copy):
                    r.append(env_copy)
            return r

        if logic.is_bound(right):
            r = []

            for c in compat.ordered(self.extended_lefts(right)):
                env_copy = env.copy()
                if logic.unify(c,env,left,env_copy):
                    r.append(env_copy)
            return r

        return False

    def pred_relation_direct(self,engine,term,env):
        if term.arity != 2: return False
        term = logic.expand(term,env)
        left = term.args[0]
        right = term.args[1]

        if logic.is_bound(left):
            if logic.is_bound(right):
                return self.direct_relation(left,right)

            r = []
            for c in compat.ordered(self.direct_rights(left)):
                env_copy = env.copy()
                if logic.unify(c,env,right,env_copy):
                    r.append(env_copy)
            return r

        if logic.is_bound(right):
            r = []
            for c in compat.ordered(self.direct_lefts(right)):
                env_copy = env.copy()
                if logic.unify(c,env,left,env_copy):
                    r.append(env_copy)
            return r

        return False

    def pred_relation(self,engine,term,env):
        if term.arity != 2: return False
        term = logic.expand(term,env)
        left = term.args[0]
        right = term.args[1]

        if logic.is_bound(left):
            if logic.is_bound(right):
                return self.relation(left,right)

            r = []
            for c in compat.ordered(self.rights(left)):
                env_copy = env.copy()
                if logic.unify(c,env,right,env_copy):
                    r.append(env_copy)
            return r

        if logic.is_bound(right):
            r = []
            for c in compat.ordered(self.lefts(right)):
                env_copy = env.copy()
                if logic.unify(c,env,left,env_copy):
                    r.append(env_copy)
            return r

        return False


class Lexicon:
    def __init__(self,callback=None):
        self.__base_forward = pibelcanto.lexicon.lexicon # e-> (m,c)
        self.__base_reverse = pibelcanto.lexicon.reverse_lexicon # m -> (e,c)

        self.__sources = {} # id -> [ { e -> (m,c) }, { m -> (e,c) } ]
        self.__forward = {} # e -> (id,m,c)
        self.__reverse = {} # m -> (id,e,c)

        self.__callback = callback
        self.__timestamp = str(piw.tsd_time())

    def classify(self,w):
        if w.startswith('!'):
            x = self.__base_reverse.get(w[1:])
            if x: return x[1],x[0]
            x = self.__reverse.get(w[1:])
            if x: return x[2],x[1]
        else:
            x = self.__base_forward.get(w)
            if x: return x[1],w
            x = self.__forward.get(w)
            if x: return x[2],w

        return 'noun',w

    def translate_to_english(self,w):
        if not w.startswith('!'):
            return w

        x = self.__base_reverse.get(w[1:])
        if x: return x[0]
        x = self.__reverse.get(w[1:])
        if x: return x[1]

        return None

    def translate_to_music(self,w):
        if w.startswith('!'):
            return w

        x = self.__base_forward.get(w)
        if x: return "!"+x[0]
        x = self.__forward.get(w)
        if x: return "!"+x[1]

        return w

    def is_valid_belcanto(self,e):
        x=self.__base_forward.get(e)
        if x: return x
        x=self.__forward.get(e)
        if x: return x

    def expand_to_music(self,w):
        if w.startswith('!'):
            return [w]

        if not self.__isnumber(w):
            return [ self.translate_to_music(w) ]

        return [ self.translate_to_music(d) for d in w ]

    def __isnumber(self,word):
        for w in word:
            if not w.isdigit() and w!='.':
                return False
        return True

    @utils.nothrow
    def lexicon_changed(self):
        self.__timestamp = str(piw.tsd_time())
        if self.__callback:
            self.__callback()

    def get_timestamp(self):
        return self.__timestamp

    def lexicon_iter(self,base=False):
        if base:
            for i in self.__base_forward.items():
                yield i
        for (e,(sid,m,c)) in self.__forward.items():
            yield (e,(m,c))

    def set_vocab(self,sid,lex):
        self.remove_vocab(sid)

        changed = False
        rlex = {}

        for (e,(m,c)) in lex.items():
            rlex[m] = (e,c)

            if e in self.__base_forward or m in self.__base_reverse:
                continue
            if e in self.__forward or m in self.__reverse:
                continue

            self.__forward[e] = (sid,m,c)
            self.__reverse[m] = (sid,e,c)
            changed = True

        self.__sources[sid] = (lex,rlex)

        if changed:
            self.lexicon_changed()


    def remove_vocab(self,sid):
        s = self.__sources.pop(sid,None)

        if not s:
            return

        echeck = set()
        mcheck = set()

        for (e,(m,c)) in s[0].items():
            f = self.__forward.get(e)
            r = self.__reverse.get(m)

            if f and f[0] == sid:
                del self.__forward[e]
                echeck.add(e)

            if r and r[0] == sid:
                del self.__reverse[m]
                mcheck.add(m)

        if not mcheck and not echeck:
            return

        for (sid,(lex,rlex)) in self.__sources.items():
            for e in echeck.copy():
                if not e in lex:
                    continue

                (m,c) = lex[e]

                if m in self.__reverse:
                    continue

                self.__forward[e] = (sid,m,c)
                self.__reverse[m] = (sid,e,c)

                mcheck.discard(m)
                echeck.discard(e)

            for m in mcheck.copy():
                if not m in rlex:
                    continue

                (e,c) = rlex[m]

                if e in self.__forward:
                    continue
                
                self.__forward[e] = (sid,m,c)
                self.__reverse[m] = (sid,e,c)

                mcheck.discard(m)
                echeck.discard(e)

            if not mcheck and not echeck:
                break

        self.lexicon_changed()


class ConnectionCache:
    def __init__(self,db):
        self.__master = {} # [os,obs,slaves,rules]
        self.__db = db
        self.__cn = {}
        self.__mss = {} # { mss -> { sss -> [ mid,sid] } }
        self.__sss = {} # { sss -> { mss -> [ mid,sid] } }
        self.__inputs = {} # { sid -> { mid -> [(using,channel)..] } }

    def __rebuild(self,mid,m):
        rules = m[3]
        for r in rules:
            self.__db.retract_relation(r)

        rules = []
        midss = paths.id2server(mid)

        if m[0]:
            for s in m[2]:
                sidss = paths.id2server(s)
                rules.append(Relation(self.__db,sidss,midss))

        if m[1]:
            for s in m[2]:
                sidss = paths.id2server(s)
                rules.append(Relation(self.__db,midss,sidss))

        m[3] = rules
        for r in rules:
            self.__db.assert_relation(r)

    def get_masters(self,sid):
        ml = self.__cn.get(sid)
        if ml is None:
            return ()
        return tuple(ml)

    def get_slaves(self,mid):
        m = self.__master.get(mid)
        if m is None:
            return set()
        return m[2]

    def add_master(self,mid,os,obs):
        m = self.__master.get(mid)

        if m is None:
            m = [os,obs,set(),[]]
            self.__master[mid]=m
            return

        m[0]=os
        m[1]=obs

        self.__rebuild(mid,m)

    def remove_master(self,mid):
        m = self.__master.get(mid)
        if m is not None:
            m[0]=False
            m[1]=False
            self.__rebuild(mid,m)
            if not m[2]:
                del self.__master[mid]

    def get_inputs_channels(self,sid,mid):
        ssd = self.__inputs.get(sid)
        if ssd:
            msd = ssd.get(mid)
            if msd:
                return msd
        return set()

    def get_inputs(self,sid,mid):
        ssd = self.__inputs.get(sid)
        if ssd:
            msd = ssd.get(mid)
            if msd:
                return set([m[0] for m in msd])
        return set()

    def connect(self,sid,sss,mids):
        wanted_mids = set([id for (id,ss,inp,chn) in mids])
        old_mids = self.__cn.get(sid,set())
        self.__cn[sid] = wanted_mids
        unwanted_mids = old_mids.difference(wanted_mids)
        new_mids = wanted_mids.difference(old_mids)

        if sid in self.__inputs:
            del self.__inputs[sid]

        if mids:
            self.__inputs[sid] = {}
            for (id,ss,inp,chn) in mids:
                self.__inputs[sid].setdefault(id,set()).add((inp,chn))

        for mid in unwanted_mids:
            m = self.__master.get(mid)
            m[2].discard(sid)
            self.__rebuild(mid,m)
            if not m[2] and not m[0] and not m[1]:
                del self.__master[mid]

        for mid in new_mids:
            m = self.__master.get(mid)
            if m is None:
                m = [False,False,set(),[]]
                self.__master[mid]=m
                m[2].add(sid)
            else:
                m[2].add(sid)
                self.__rebuild(mid,m)

        sssdict1 = self.__sss.setdefault(sss,dict())

        for mid in old_mids:
            mss = paths.id2server(mid)
            mssdict1 = self.__mss.setdefault(mss,dict())
            mssdict2 = mssdict1.setdefault(sss,dict())
            sssdict2 = sssdict1.setdefault(mss,dict())
            try: del mssdict2[sid]
            except KeyError: pass
            try: del sssdict2[sid]
            except KeyError: pass

        for (mid,mss,inp,chn) in mids:
            mssdict1 = self.__mss.setdefault(mss,dict())
            mssdict2 = mssdict1.setdefault(sss,dict())
            sssdict2 = sssdict1.setdefault(mss,dict())
            mssdict2[sid] = wanted_mids
            sssdict2[sid] = wanted_mids


    def dump_subsys(self,id):
        for (sss,ssd) in list(self.__sss.items()):
            if not id or id==sss:
                print('slave',sss)
                for (mss,cd) in list(ssd.items()):
                    print('-master',mss)
                    for (sid,mids) in list(cd.items()):
                        for mid in mids:
                            print('--',sid,'<-',mid)

        for (mss,msd) in list(self.__mss.items()):
            if not id or id==mss:
                print('master',mss)
                for (sss,cd) in list(msd.items()):
                    print('-slave',sss)
                    for (sid,mids) in list(cd.items()):
                        for mid in mids:
                            print('--',sid,'<-',mid)

    def get_subsys_masters(self,ss):
        msd = self.__mss.get(ss)

        if not msd:
            return {}

        cn={}

        for (sss,d) in msd.items():
            for (sid,mids) in d.items():
                cn.setdefault(sss,[]).extend([(mid,sid) for mid in mids])

        return cn

    def get_subsys_slaves(self,ss):
        ssd = self.__sss.get(ss)

        if not ssd:
            return {}

        cn={}

        for (mss,d) in ssd.items():
            for (sid,mids) in d.items():
                cn.setdefault(mss,[]).extend([(mid,sid) for mid in mids])

        return cn

    def pred_ssmaster(self,engine,term,env):
        if term.arity != 2: return False
        term = logic.expand(term,env)

        slave = term.args[0]
        master = term.args[1]

        if logic.is_bound(slave):
            m = self.__sss.get(slave,{})
            if logic.is_bound(master):
                return master in m

            r = []
            for mm in compat.ordered(m):
                env_copy = env.copy()
                if logic.unify(mm,env,master,env_copy):
                    r.append(env_copy)

            return r

        if logic.is_bound(master):
            m = self.__mss.get(master,{})
            if m is None:
                return False

            r = []
            for s in m:
                env_copy = env.copy()
                if logic.unify(s,env,slave,env_copy):
                    r.append(env_copy)
            return r

        return False

    def pred_master(self,engine,term,env):
        if term.arity != 2: return False
        term = logic.expand(term,env)

        slave = term.args[0]
        master = term.args[1]

        if logic.is_bound(slave):
            m = self.__cn.get(slave)
            if logic.is_bound(master):
                return master in m

            r = []
            for mm in compat.ordered(m):
                env_copy = env.copy()
                if logic.unify(mm,env,master,env_copy):
                    r.append(env_copy)

            return r

        if logic.is_bound(master):
            m = self.__master.get(master)
            if m is None:
                return False

            r = []
            for s in compat.ordered(m[2]):
                env_copy = env.copy()
                if logic.unify(s,env,slave,env_copy):
                    r.append(env_copy)
            return r

        return False

class PropertyCache:
 
    def __init__(self):
        self.__id2value = dict() # id -> frozenset(values)
        self.__value2id = dict() # value -> frozenset(ids)

    def iterrules(self,pred):
        for (id,props) in self.__id2value.items():
            if isinstance(props,frozenset):
                yield "%s(%s,[%s])" % (pred,id,','.join(props))
            else:
                yield "%s(%s,[%s])" % (pred,id,props)
        for (prop,ids) in self.__value2id.items():
            yield "%s_reverse(%s,[%s])" % (pred,prop,','.join(ids))

    def set_id(self,id,values):
        t = self.__id2value.get(id)

        if t is not None:
            self.remove_id(id)

        if values:
            if 1 == len(values):
                self.__id2value[id]=next(iter(values))
            else:
                self.__id2value[id]=frozenset(values)
            vs = frozenset((id,))

            for v in values:
                self.__value2id[v] = self.__value2id.get(v,frozenset()).union(vs)

    def remove_id(self,id):
        t = self.__id2value.get(id)

        if t is None:
            return

        del self.__id2value[id]

        if not isinstance(t,frozenset):
            t = frozenset((t,))

        vs = frozenset((id,))
        for v in t:
            np = self.__value2id.get(v,frozenset()).difference(vs)
            if np:
                self.__value2id[v] = np
            else:
                del self.__value2id[v]

    def change_id(self,id,add,remove):
        add = frozenset(add)
        remove = frozenset(remove)
        vs = frozenset((id,))

        t = self.__id2value.get(id)

        if t is None:
            if not add:
                return
            t = frozenset()

        if not isinstance(t,frozenset):
            t = frozenset((t,))

        n = t.union(add).difference(remove)

        for v in n.difference(t):
            self.__value2id[v] = self.__value2id.get(v,frozenset()).union(vs)

        for v in t.difference(n):
            np = self.__value2id.get(v,frozenset()).difference(vs)
            if np:
                self.__value2id[v] = np
            else:
                del self.__value2id[v]

        if n:
            if 1 == len(n):
                self.__id2value[id]=next(iter(n))
            else:
                self.__id2value[id]=n
        else:
            try: del self.__id2value[id]
            except: pass

    def get_valueset(self,id):
        vs = self.__id2value.get(id,frozenset())
        if isinstance(vs,frozenset):
            return vs
        else:
            return frozenset((vs,))

    def get_idset(self,value):
        return self.__value2id.get(value,frozenset())

    def pred_property(self,engine,term,env):
        if term.arity != 2: return False
        term = logic.expand(term,env)

        value = term.args[0]
        id = term.args[1]

        if logic.is_bound(id):
            vs = self.__id2value.get(id,frozenset())
            if logic.is_bound(value):
                return (isinstance(vs,frozenset) and value in vs) or value == vs

            r = []
            for v in compat.ordered(vs):
                env_copy = env.copy()
                if logic.unify(v,env,value,env_copy):
                    r.append(env_copy)

            return r

        if logic.is_bound(value):
            ids = self.__value2id.get(value,frozenset())

            r = []
            for i in compat.ordered(ids):
                env_copy = env.copy()
                if logic.unify(i,env,id,env_copy):
                    r.append(env_copy)

            return r

        return False
        
    def pred_filter(self,engine,term,env):
        if term.arity != 3: return False
        list_in = term.args[0]
        filter = term.args[1]
        list_out = term.args[2]

        if not logic.is_bound(list_in) or not logic.is_bound(filter): return False
        if type(list_in) != frozenset: return False

        fs = self.__value2id.get(filter,frozenset()).intersection(list_in)

        if logic.is_bound(list_out):
            return list_in==list_out

        return logic.unify(fs,{},list_out,env)

    def pred_fetch(self,engine,term,env):
        if term.arity != 2: return False
        filter = term.args[0]
        list_out = term.args[1]

        if not logic.is_bound(filter): return False

        fs = self.__value2id.get(filter,frozenset())

        if logic.is_bound(list_out):
            return list_in==list_out

        return logic.unify(fs,{},list_out,env)

    def pred_fetchid(self,engine,term,env):
        if term.arity != 2: return False
        filter = term.args[0]
        list_out = term.args[1]

        if not logic.is_bound(filter): return False

        fs = self.__id2value.get(filter,frozenset())

        if logic.is_bound(list_out):
            return list_in==list_out

        if not isinstance(fs,frozenset):
            fs = frozenset((fs,))

        return logic.unify(fs,{},list_out,env)

class DatabaseProxy(proxy.AtomProxy):

    __slots__ = ('database','parent','__rules','__changed','__timestamp')

    def __init__(self,database,parent = None):
        proxy.AtomProxy.__init__(self)
        self.database = database
        self.parent = parent

        self.__rules = None
        self.__changed = False
        self.__timestamp = 0

    def database_id(self):
        return self.database.to_database_id(self.id())
        
    def set_timestamp(self,ts):
        self.__timestamp = ts

    def get_timestamp(self):
        return self.__timestamp

    def parent_id(self):
        return self.parent.database_id() if self.parent else None

    def root(self):
        return self.parent.root() if self.parent else self

    def client_sync(self):
        proxy.AtomProxy.client_sync(self)
        if self.__changed:
            self.__changed = False
            utils.safe(self.database.subsys_sync,self)

    def node_added(self,index):
        return self.__class__(self.database,parent=self)

    def node_ready(self):
        self.root().__changed = True

        self.__rules,props,verbs,vocab = self.database.make_rules(self,True,self.monitor)

        if 0 == len(self.__rules):
            self.__rules = None

        myid = self.database_id()

        if vocab:
            self.database.get_lexicon().set_vocab(myid,vocab)

        if verbs:
            self.database.get_verbcache().set_verbs(myid,verbs)

        if self.__rules is not None:
            for v in self.__rules.values():
                self.database.assert_rules(v)

        for c,(a,r) in props.items():
            self.database.get_propcache(c).set_id(myid,a);

        utils.safe(self.database.object_added,self)

        #print 'node_ready',self.id(),'protocols=',self.database.get_propcache('protocol').get_valueset(self.id())
        if 'nostage' not in self.database.get_propcache('protocol').get_valueset(self.database_id()):
            self.root().__timestamp = piw.tsd_time()
            self.database.set_timestamp(self.root().__timestamp)



    def node_changed(self,parts):
        self.root().__changed = True
        
        #print 'node_changed protocols=',self.database.get_propcache('protocol').get_valueset(self.database_id())
        if 'nostage' not in self.database.get_propcache('protocol').get_valueset(self.database_id()):
            self.root().__timestamp = piw.tsd_time()
            self.database.set_timestamp(self.root().__timestamp)
        
        newrules,newprops,newverbs,newvocab = self.database.make_rules(self,False,parts)

        myid = self.database_id()
        
        if newvocab is not None:
            self.database.get_lexicon().set_vocab(myid,newvocab)

        if newverbs is not None:
            self.database.get_verbcache().set_verbs(myid,newverbs)

        oldrules = self.__rules
        if oldrules is None:
            oldrules = {}
        for (k,v) in newrules.items():
            o = oldrules.get(k)
            if o is not None:
                self.database.retract_rules(o)
            self.database.assert_rules(v)

        if 0 == len(newrules):
            newrules = None

        if self.__rules is None:
            self.__rules = newrules
        elif newrules is not None:
            self.__rules.update(newrules)

        for c,(a,r) in newprops.items():
            if r is None:
                self.database.get_propcache(c).set_id(myid,a);
            else:
                self.database.get_propcache(c).change_id(myid,a,r);

        utils.safe(self.database.object_changed,self,parts)

    def node_removed(self):
        self.root().__changed = True

        #print 'node_removed protocols=',self.database.get_propcache('protocol').get_valueset(self.id())
        if 'nostage' not in self.database.get_propcache('protocol').get_valueset(self.database_id()):
            self.root().__timestamp = piw.tsd_time()
            self.database.set_timestamp(self.root().__timestamp)
        
        #if self.root()==self:
        #    print 'node_removed ',self.id()

        myid = self.database_id()

        self.database.get_verbcache().retract_verbs(myid)
        self.database.get_lexicon().remove_vocab(myid)

        if self.__rules is not None:
            for v in self.__rules.values():
                self.database.retract_rules(v)

        for c in self.database.get_propcaches():
            self.database.get_propcache(c).remove_id(myid)

        utils.safe(self.database.object_removed,self)

class VerbCache:

    def __init__(self):
        self.__id2verbs = dict() # id -> list of VerbProxy objects
        self.__subject2verbs = dict() # id -> set of VerbProxy objects
        self.__name2verbs = dict() # name -> set of VerbProxy objects

    def find_verbs_by_name(self,verbname):
        return self.__name2verbs.get(verbname,frozenset())

    def find_verbs_by_subject(self,id):
        return self.__subject2verbs.get(id,frozenset())

    def set_verbs(self,id,verbs):
        self.retract_verbs(id)

        if verbs:
            self.__id2verbs[id] = verbs

            for v in verbs:
                self.__name2verbs.setdefault(v.name(),set()).add(v)
                self.__subject2verbs.setdefault(v.subject(),set()).add(v)


    def retract_verbs(self,id):
        verbs = self.__id2verbs.get(id)

        if verbs is not None:
            del self.__id2verbs[id]

            for v in verbs:
                vs = self.__name2verbs[v.name()]
                vs.discard(v)
                if not vs: del self.__name2verbs[v.name()]

                vs = self.__subject2verbs[v.subject()]
                vs.discard(v)
                if not vs: del self.__subject2verbs[v.subject()]


class Database(logic.Engine):
    def __init__(self,lexicon_changed=None):
        logic.Engine.__init__(self)
        self.__partof = RelationCache('partof')
        self.__assocwith = RelationCache('assocwith')
        self.__jointo = RelationCache('jointo')
        self.__jointo_testc = logic.parse_clause('join(cnc(A),role(to,[instance(B)]))')
        self.__jointo_testv = logic.parse_clause('join(virtual(A),role(to,[instance(B)]))')
        self.__ccache = ConnectionCache(self.__assocwith)
        self.__propcache = PropertyCache()
        self.__helpcache = PropertyCache()
        self.__namecache = PropertyCache()
        self.__ordcache = PropertyCache()
        self.__procache = PropertyCache()
        self.__protocache = PropertyCache()
        self.__idealcache = PropertyCache()
        self.__bindcache = PropertyCache()
        self.__desccache = PropertyCache()
        self.__canonical = PropertyCache()
        self.__verbcache = VerbCache()
        self.__lexicon = Lexicon(callback=lexicon_changed)
        self.__data_listener=None
        self.__monitors={}

        #print 'database timestamp = 1'
        self.__timestamp = 1

        self.parse_rules(rules_database)
        self.add_module(constraints)

        self.__properties = { 'props': self.__propcache,
                              'name': self.__namecache,
                              'ordinal': self.__ordcache,
                              'pronoun': self.__procache,
                              'protocol': self.__protocache,
                              'ideal': self.__idealcache,
                              'bind': self.__bindcache,
                              'desc': self.__desccache,
                              'canonical': self.__canonical,
                              'help': self.__helpcache
                            }

    def set_timestamp(self,ts):
        if ts > self.__timestamp:
            self.__timestamp = ts
            #print 'database timestamp updated to',ts
            
            
    def get_timestamp(self):
        return self.__timestamp

    def set_data_monitor(self,aid,callback):
        p = self.find_item(aid)
        if p:
            p.set_data_monitor(callback)

    def clear_data_monitor(self,aid):
        p = self.find_item(aid)
        if p:
            p.clear_data_monitor()

    def update_all_agents(self):
        new_timstamp = piw.tsd_time()
        self.__timestamp = new_timstamp
        for ap in self.get_all_agents():
            ap.set_timestamp(new_timstamp)
        
    def changed_agents(self,since_time):
        if since_time<self.__timestamp and self.__index is not None:
            agents = []
            for ap in self.get_all_agents():
                ats = ap.get_timestamp()
                if ats > since_time:
                    agents += [ap.database_id()]
                else:
                    agent_slaves = self.find_joined_slaves(ap.database_id())
                    # if any subsystem has updated then add the agent to the change list
                    for slave in agent_slaves:
                        item = self.find_item(slave)
                        if item is not None:
                            sts = item.get_timestamp()
                            #print slave,sts,since_time
                            if sts > since_time:
                                agents += [ap.database_id()]
                                break
            return agents
        else:
            return []
                
                    
    def get_lexicon(self):
        return self.__lexicon

    def get_propcaches(self):
        return iter(self.__properties.keys())

    def get_propcache(self,name):
        return self.__properties[name]

    def get_partcache(self):
        return self.__partof

    def get_joincache(self):
        return self.__jointo

    def get_assoccache(self):
        return self.__assocwith

    def get_verbcache(self):
        return self.__verbcache

    def dump_connections(self,id=None):
        self.__ccache.dump_subsys(id)

    def get_subsys_slaves(self,ss):
        return self.__ccache.get_subsys_slaves(ss)

    def get_subsys_masters(self,ss):
        return self.__ccache.get_subsys_masters(ss)

    def iterrules(self,filter=''):
        for r in logic.Engine.iterrules(self,filter):
            yield r

        for r in self.__partof.iterrules(filter):
            yield r

        for r in self.__jointo.iterrules(filter):
            yield r

        for r in self.__assocwith.iterrules(filter):
            yield r

        for n in self.get_propcaches():
            c = self.get_propcache(n)
            for r in c.iterrules('@'+n):
                yield r

    def assert_rule(self, rule):
        if isinstance(rule,Relation):
            rule.r.assert_relation(rule)
            return
        logic.Engine.assert_rule(self,rule)

    def retract_rule(self, rule):
        if isinstance(rule,Relation):
            rule.r.retract_relation(rule)
            return
        logic.Engine.retract_rule(self,rule)

    def pred_jointo_extended(self,engine,term,env):
        return self.__jointo.pred_relation_extended(engine,term,env)

    def pred_jointo_direct(self,engine,term,env):
        return self.__jointo.pred_relation_direct(engine,term,env)

    def pred_jointo(self,engine,term,env):
        return self.__jointo.pred_relation(engine,term,env)

    def pred_assocwith_extended(self,engine,term,env):
        return self.__assocwith.pred_relation_extended(engine,term,env)

    def pred_assocwith_direct(self,engine,term,env):
        return self.__assocwith.pred_relation_direct(engine,term,env)

    def pred_assocwith(self,engine,term,env):
        return self.__assocwith.pred_relation(engine,term,env)

    def pred_partof_extended(self,engine,term,env):
        return self.__partof.pred_relation_extended(engine,term,env)

    def pred_partof_direct(self,engine,term,env):
        return self.__partof.pred_relation_direct(engine,term,env)

    def pred_partof(self,engine,term,env):
        return self.__partof.pred_relation(engine,term,env)

    def pred_ssmaster(self,engine,term,env):
        return self.__ccache.pred_ssmaster(engine,term,env)

    def pred_master(self,engine,term,env):
        return self.__ccache.pred_master(engine,term,env)

    def pred_name_filter(self,engine,term,env): return self.__namecache.pred_property_filter(engine,term,env)
    def pred_pronoun_filter(self,engine,term,env): return self.__procache.pred_property_filter(engine,term,env)
    def pred_ordinal_filter(self,engine,term,env): return self.__ordcache.pred_property_filter(engine,term,env)
    def pred_protocol_filter(self,engine,term,env): return self.__protocache.pred_property_filter(engine,term,env)
    def pred_bind_filter(self,engine,term,env): return self.__bindcache.pred_property_filter(engine,term,env)
    def pred_ideal_filter(self,engine,term,env): return self.__idealcache.pred_property_filter(engine,term,env)
    def pred_property_filter(self,engine,term,env): return self.__propcache.pred_property_filter(engine,term,env)

    def pred_name_fetch(self,engine,term,env): return self.__namecache.pred_property_fetch(engine,term,env)
    def pred_pronoun_fetch(self,engine,term,env): return self.__procache.pred_property_fetch(engine,term,env)
    def pred_ordinal_fetch(self,engine,term,env): return self.__ordcache.pred_property_fetch(engine,term,env)
    def pred_protocol_fetch(self,engine,term,env): return self.__protocache.pred_property_fetch(engine,term,env)
    def pred_bind_fetch(self,engine,term,env): return self.__bindcache.pred_property_fetch(engine,term,env)
    def pred_ideal_fetch(self,engine,term,env): return self.__idealcache.pred_property_fetch(engine,term,env)
    def pred_property_fetch(self,engine,term,env): return self.__propcache.pred_property_fetch(engine,term,env)

    def pred_name(self,engine,term,env): return self.__namecache.pred_property(engine,term,env)
    def pred_pronoun(self,engine,term,env): return self.__procache.pred_property(engine,term,env)
    def pred_ordinal(self,engine,term,env): return self.__ordcache.pred_property(engine,term,env)
    def pred_protocol(self,engine,term,env): return self.__protocache.pred_property(engine,term,env)
    def pred_bind(self,engine,term,env): return self.__bindcache.pred_property(engine,term,env)
    def pred_ideal(self,engine,term,env): return self.__idealcache.pred_property(engine,term,env)
    def pred_property(self,engine,term,env): return self.__propcache.pred_property(engine,term,env)

    def pred_subsystem(self,engine,term,env):
        if term.arity != 2: return False
        term = logic.expand(term,env)

        id = term.args[0]
        ss = term.args[1]

        if not logic.is_bound(id):
            return False

        ssid = paths.id2server(id)
        if logic.is_bound(ss):
            return ss==ssid

        return logic.unify(ssid,env,ss,env)

    def make_relation_rule(self,id,rlist):
        rules = []

        for rel in rlist:
            e={}
            if logic.match(rel,self.__jointo_testc,e) or logic.match(rel,self.__jointo_testv,e):
                rules.append(Relation(self.__assocwith,e['A'],e['B']))
                rules.append(Relation(self.__jointo,e['A'],e['B']))
            else:
                verb = rel.pred
                subject = rel.args[0]
                objects = rel.args[1:]
                rules.append(R(T('db_relation',verb,subject,objects)))

        return rules

    def make_verb_proxy(self,dbid,schema):
        try:
            (n,a,p) = paths.splitid(self.to_absolute_id(dbid))
            return VerbProxy(self,n,dbid,schema)
        except:
            utils.log_exception()
            print('malformed verb',dbid,schema)
            return None

    @staticmethod
    def __master2id(terms):
        ids = []

        for t in terms:
            if logic.is_pred_arity(t,'conn',5,5):
                ids.append((t.args[2],t.args[0],t.args[3]))

        return ids

    def make_vocab(self,vocab):
        v = {}

        for w in vocab:
            if logic.is_term(w) and w.arity==2:
                v[w.pred] = w.args

        return v

    def make_rules(self,ap,init,parts):
        rules = {}
        props = {}
        vocab = None
        verbs = None

        did = ap.database_id()
        pid = ap.parent_id()
        ns = paths.id2scope(did)
        desc = False
        cdesc = False
        ss = paths.id2server(did)

        prop_add = []
        prop_del = []

        if init:
            r=[]

            r.append(R(T('db_item',did,ap)))

            if pid:
                r.append(Relation(self.__partof,did,pid))

            rules['init']=r

        if 'vocab' in parts:
            vocab = self.make_vocab(ap.vocab())

        if 'verbs' in parts:
            verbs = []
            for s in ap.verbs():
                p = self.make_verb_proxy(did,s)
                if p is not None:
                    verbs.append(p)

        if 'master' in parts:
            r=[]
            master = self.to_database_term(logic.parse_termlist(ap.get_master() or ''),scope=ns)
            if master:
                mids = self.__master2id(master)
                midmap = []
                for mid,inp,chn in mids:
                    p=ap.protocols()
                    mss = paths.id2server(mid)
                    midmap.append((mid,mss,inp,chn))
                    if 'obm' in p:
                        r.append(Relation(self.__assocwith,ss,mss))
                    if 'om' in p:
                        r.append(Relation(self.__assocwith,mss,ss))
                self.__ccache.connect(did,ss,midmap)
            else:
                self.__ccache.connect(did,ss,[])

            rules['master'] = r

        if 'name' in parts or 'protocols' in parts:
            names = ap.names()
            p=ap.protocols()

            if not pid and 'notagent' not in p:
                names = names+['agent']
                prop_add.append('agent')
            else:
                prop_del.append('agent')

            if names:
                if 'virtual' in p:
                    prop_add.append('virtual')
                    prop_del.append('concrete')
                else:
                    prop_del.append('virtual')
                    prop_add.append('concrete')

                prop_del.append('anon')
            else:
                prop_add.append('anon')
                prop_del.append('virtual')
                prop_del.append('concrete')

            props['name'] = (names,None)
            props['protocol'] = (p,None)

            if 'bind' in p:
                props['bind'] = ((ss,),None)
            else:
                props['bind'] = ((),None)

            desc = True

        if 'cname' in parts or 'cordinal' in parts:
            cdesc = True

        if 'ideals' in parts:
            props['ideal'] = (ap.ideals(),None)

        if  'domain' in parts:
            r=[]
            control = ap.domain().hint('control')
            if control is not None:
                r.append(R(T('db_control',control[0],did)))
            rules['domain'] = r

        if 'ordinal' in parts:
            ordinal = ap.ordinal()
            if ordinal:
                props['ordinal'] = ((str(ordinal),),None)
            else:
                props['ordinal'] = ((),None)
            desc = True

        if 'pronoun' in parts:
            pronoun = ap.pronoun()
            if pronoun:
                props['pronoun'] = ((pronoun,),None)
            else:
                props['pronoun'] = ((),None)
            desc = True

        if 'frelation' in parts:
            r=[]
            frelations = self.to_database_term(ap.frelations(),scope=ns)
            if frelations:
                r.extend(self.make_relation_rule(did,frelations))
            rules['frelation'] = r

        if 'relation' in parts:
            r=[]
            relations = self.to_database_term(ap.relations(),scope=ns)
            if relations:
                r.extend(self.make_relation_rule(did,relations))
            rules['relation'] = r

        if cdesc:
            d=[]
            d.extend(ap.cnames())
            ordinal = ap.cordinal()
            if ordinal: d.append(str(ordinal))
            if d:
                props['canonical'] = ((' '.join(d),),None)
            else:
                props['canonical'] = (('',),None)

        if desc:
            d=[]
            d.extend(ap.names())
            ordinal = ap.ordinal()
            if ordinal: d.append(str(ordinal))
            if d:
                props['desc'] = ((' '.join(d),),None)
            else:
                props['desc'] = (('',),None)

        if 'help' in parts:
            r=[]
            hlp = ap.help_text()
            if hlp:
                props['help'] = ((hlp,),None)
            else:
                props['help'] = ((),None)

        props['props'] = (prop_add,prop_del)

        return rules,props,verbs,vocab

    def classify(self,word):
        return self.__lexicon.classify(word)

    def find_joined_master(self,item):
        return self.__jointo.direct_rights(item)

    def find_joined_slaves(self,item):
        return self.__jointo.direct_lefts(item)

    def find_masters(self,item):
        return self.__ccache.get_masters(item)

    def get_inputs_channels(self,slave_id,master_id):
        return self.__ccache.get_inputs_channels(slave_id,master_id)

    def get_inputs(self,slave_id,master_id):
        return self.__ccache.get_inputs(slave_id,master_id)

    def find_slaves(self,item):
        return self.__ccache.get_slaves(item)

    def find_descendants(self,item):
        return self.__partof.lefts(item)

    def find_children(self,item):
        return self.__partof.direct_lefts(item)

    def find_parents(self,item):
        return self.__partof.direct_rights(item)

    def find_item(self, item):
        proxy = self.search_any_key('P',T('db_item',item,V('P')))
        return proxy

    def find_help(self, pid):
        return ' '.join(compat.ordered(self.__helpcache.get_valueset(pid)))

    def find_full_canonical(self, pid, as_string=True):
        aid = paths.id2server(pid)
        if aid==pid:
            adesc = self.find_canonical(pid)
            sdesc = []
            pdesc = []
        else:
            adesc = self.find_canonical(aid)
            sdesc = []
            pdesc = self.find_canonical_path(pid,aid)

        if 'agent' not in self.__propcache.get_valueset(aid):
            mid = self.find_joined_master(aid)
            if mid:
                sdesc = adesc
                adesc = self.find_full_canonical(popset(mid),False)

        full = adesc
        full.extend(sdesc)
        full.extend(pdesc)

        if as_string:
            return ' '.join(full)
        else:
            return full

    def find_canonical_path(self, pid, aid):
        path = []

        while pid is not None and pid != aid:
            path = self.find_canonical(pid) + path
            pid = popset(self.find_parents(pid))

        return path

    def find_canonical(self, id):
        desc = popset(self.__canonical.get_valueset(id))
        return [desc] if desc else []

    def find_full_desc(self, id):
        aid = paths.id2server(id)
        if aid==id:
            adesc = self.find_desc(id) or id
            sdesc = ''
            pdesc = ''
        else:
            adesc = self.find_desc(aid) or aid
            sdesc = ''
            pdesc = self.find_desc(id) or id

        if 'agent' not in self.__propcache.get_valueset(aid):
            mid = self.find_joined_master(aid)
            if mid:
                sdesc = adesc
                adesc = self.find_full_desc(popset(mid))

        return ' '.join((adesc,sdesc,pdesc)).replace('  ',' ')

    def find_full_display_desc(self, id):
        aid = paths.id2server(id)
        if aid==id:
            adesc = self.find_desc(id) or 'unnamed port' 
            sdesc = ''
            pdesc = ''
        else:
            adesc = self.find_desc(aid) or 'unnamed port'
            sdesc = ''
            pdesc = self.find_desc(id) or 'unnamed port'

        if 'agent' not in self.__propcache.get_valueset(aid):
            mid = self.find_joined_master(aid)
            if mid:
                sdesc = adesc
                adesc = self.find_full_desc(popset(mid))

        return ' '.join((adesc,sdesc,pdesc)).replace('  ',' ')


    def find_desc(self, id):
        desc = ' '.join(compat.ordered(self.__desccache.get_valueset(id)))
        return desc or ''

    def translate_to_english(self,word):
        return self.__lexicon.translate_to_english(word)

    def expand_to_music(self,word):
        return self.__lexicon.expand_to_music(word)

    def translate_to_music(self,word):
        return self.__lexicon.translate_to_music(word)

    def subsys_sync(self,proxy):
        pass

    def object_added(self,proxy):
        p = proxy.protocols()
        obsflag = 'obs' in p
        osflag = 'os' in p
        if obsflag or osflag:
            self.__ccache.add_master(proxy.database_id(),osflag,obsflag)

    def object_removed(self,proxy):
        id=proxy.database_id()
        self.__ccache.remove_master(id)
        self.__ccache.connect(id,paths.id2server(id),[])

    def object_changed(self,proxy,parts):
        pass

    def get_connections(self,id):
        rv = []

        for e in self.search(T('dump_connections',id,V('F'),V('T'))):
            f = e['F']
            t = e['T']

            fd = self.find_full_desc(f) or f
            td = self.find_full_desc(t) or t

            us = self.get_inputs(t,f)
            for u in compat.ordered(us):
                if u:
                    d = '%s -> %s using %s' % (fd,td,u)
                else:
                    d = '%s -> %s' % (fd,td)
                rv.append(d)

        return rv


    def to_usable_term(self,term):
        return filter_term(self.to_usable_id,term)

    def to_absolute_term(self,term):
        return filter_term(self.to_absolute_id,term)

    def to_database_term(self,term,scope=None):
        return filter_term(lambda i: self.to_database_id(i,scope),term)

    def filter_term(self,filt,term):
        return filter_term(filt,term)

    def set_monitor_listener(self, listener):
        if self.__data_listener:
            self.__data_listener = listener
            if not listener:
                for pid in self.__monitors:
                    self.clear_data_monitor(pid)
        else:
            self.__data_listener = listener
            if listener:
                for pid in self.__monitors:
                    self.set_data_monitor(pid,lambda d,p=pid: listener(p,d))

    def clear_monitor_listener(self):
        self.set_monitor_listener(None)

    def start_monitor(self,pid):
        if pid in self.__monitors:
            self.__monitors[pid] = self.__monitors[pid]+1
            return

        self.__monitors[pid]=1

        if self.__data_listener:
            self.set_data_monitor(pid,lambda d,p=pid: self.__data_listener(p,d))

    def stop_monitor(self,pid):
        if pid in self.__monitors:
            c = self.__monitors[pid]-1
            self.__monitors[pid] = c
            if not c:
                del self.__monitors[pid]
                if self.__data_listener:
                    self.clear_data_monitor(pid)


class SimpleDatabase(Database):
    proxy = DatabaseProxy

    def __init__(self,*args,**kwds):
        self.__index = None
        Database.__init__(self,*args,**kwds)

    def start(self,name):
        if not self.__index:
            self.__index = index.Index(lambda name: self.proxy(self),False)
            piw.tsd_index(name,self.__index)

    def stop(self):
        if self.__index:
            self.__index.close_index()
            self.__index=None

    def sync(self, *args,**kwds):
        if self.__index:
            return self.__index.sync(*args,**kwds)
        return defer.success()

    def to_absolute_id(self,dbid):
        qid = self.__index.to_absolute(dbid)
        return qid

    def to_usable_id(self,dbid):
        qid = self.__index.to_absolute(dbid)
        return qid

    def to_database_id(self,dbid,scope=None):
        uid = self.__index.to_relative(dbid,scope)
        return uid

    def get_all_agents(self):
        if self.__index:
            return [ap for ap in self.__index.members()]
        return []

