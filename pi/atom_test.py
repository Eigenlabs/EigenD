#!/usr/bin/env python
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


from . import agent,atom,defer,domain,logic,rpc
from pisession import test
import unittest

class TestAgent(agent.Agent):

    def __init__(self):
        agent.Agent.__init__(self,names='test agent',ordinal=1)
        self[1] = atom.Atom(domain=domain.BoundedInt(0,10),names='number')
        self[2] = atom.Atom(domain=domain.String(),init='',names='text')
        self[3] = atom.Atom(domain=domain.BoundedFloat(0,1),names='source')

    def rpc_echo(self,arg):
        return defer.success(arg)

    def rpc_refuse(self,arg):
        return defer.failure('refused '+arg)

    def rpc_binary(self,arg):
        return defer.success(bytes(bytearray(range(0,256))))

class AtomTest(test.SessionFixture):

    def test_children(self):
        node = atom.Atom()
        self.assertEqual(0,len(node))

        for k in (3,1,2):
            node[k] = atom.Atom()

        self.assertEqual(3,len(node))
        self.assertEqual([1,2,3],node.keys())
        self.assertEqual([1,2,3],list(node))

        node.clear()
        self.assertEqual([],list(node))

    def start_agent(self):
        self.agent = TestAgent()
        self.run_server('<test1>',self.agent)
        return self.atom_check('<test1>')

    def test_values(self):
        yield self.start_agent()

        self.assertEqual('<test1>#1',self.agent[1].id())

        self.agent[1].set_value(6)
        yield self.int_check('<test1>#1.254',6)

        self.agent[1].set_value(7)
        yield self.int_check('<test1>#1.254',7)

        self.agent[2].set_value('hello')
        yield self.string_check('<test1>#2.254','hello')

        yield self.property_check('<test1>#1','cname','number')
        yield self.property_check('<test1>#1','domain',str(self.agent[1].get_domain()))

    def test_text(self):
        yield self.start_agent()

        self.agent[2].set_value(u'caf\u00e9 \u266b')
        yield self.string_check('<test1>#2.254',u'caf\u00e9 \u266b')

    def test_rpc(self):
        yield self.start_agent()

        for text in ('','hello',u'caf\u00e9 \u266b'):
            result = rpc.invoke_rpc('<test1>','echo',text)
            yield result
            self.assertTrue(result.status())
            self.assertEqual(text,result.args()[0])

        result = rpc.invoke_rpc('<test1>','refuse','this')
        yield result
        self.assertFalse(result.status())
        self.assertEqual('refused this',result.args()[0])

        result = rpc.invoke_rpc('<test1>','binary','',raw=True)
        yield result
        self.assertTrue(result.status())
        self.assertEqual(bytes(bytearray(range(0,256))),result.args()[0])

    def test_connect(self):
        yield self.start_agent()

        self.assertFalse(self.agent[1].is_connected())

        source = logic.render_term(logic.make_term('conn',None,None,'<test1>#3',None,None))
        result = rpc.invoke_rpc('<test1>#1','connect',source)
        yield result
        self.assertTrue(result.status())
        self.assertTrue(self.agent[1].is_connected())
        yield self.property_check('<test1>#1','master',source)
        yield self.wait_for('the source to be told',lambda: self.agent[3].get_property_termlist('slave'))

        result = rpc.invoke_rpc('<test1>#1','clrconnect','')
        yield result
        self.assertFalse(self.agent[1].is_connected())
        yield self.wait_for('the source to be told',lambda: not self.agent[3].get_property_termlist('slave'))

if __name__ == '__main__':
    unittest.main()
