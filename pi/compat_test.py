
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

import unittest

from pi import compat,logic

class CompatTest(unittest.TestCase):

    # the expected values are the results from Python 2.7

    def test_mixed_sort(self):
        values = ['b',2,None,('a',1),'a',1.5,[3],True,(None,)]
        self.assertEqual([None,True,1.5,2,[3],'a','b',(None,),('a',1)],
                         sorted(values,key=compat.sort_key))

    def test_compare(self):
        self.assertEqual(0,compat.compare(1,1.0))
        self.assertEqual(-1,compat.compare(None,-1))
        self.assertEqual(-1,compat.compare(10,'1'))
        self.assertEqual(1,compat.compare((1,2),(1,None)))
        self.assertEqual(-1,compat.compare((1,),(1,None)))

    def test_ordered(self):
        self.assertEqual(['a','b','c'],compat.ordered(set(['c','a','b'])))
        self.assertEqual([3,1,2],compat.ordered([3,1,2]))

    def test_text(self):
        self.assertEqual('0.1',compat.text(0.1))
        self.assertEqual('1.0',compat.text(1.0))
        self.assertEqual('0.333333333333',compat.text(1.0/3))
        self.assertEqual('1e+16',compat.text(1e16))
        self.assertEqual('-2.0',compat.text(-2.0))
        self.assertEqual('7',compat.text(7))

    def test_quote(self):
        self.assertEqual('a%7Eb%20c',compat.quote('a~b c'))

    def test_terms(self):
        term = logic.make_term('f',0.1+0.2,None,'x y')
        self.assertEqual("f(0.3,None,'x y')",logic.render_term(term))

if __name__ == '__main__':
    unittest.main()
