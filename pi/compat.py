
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

"""
Python 2 behaviour that EigenD relies on and that Python 3 changed.

Python 2 could compare values of any types and wrote floats with 12
significant digits.  Both show up in saved setups, in the terms that agents
send each other and in the order of lists, so they are kept here.
"""

import functools
import urllib.parse

def __rank(value):
    if value is None:
        return (0,'')
    if isinstance(value,(int,float)):
        return (1,'')
    return (2,type(value).__name__)

def compare(a,b):
    """
    Compare two values of any types, returning -1, 0 or 1.

    None sorts before numbers, and numbers before everything else.  Other
    values of different types sort by the name of the type.  An object with
    a compare_to method decides for itself.
    """
    if a is b:
        return 0

    if hasattr(a,'compare_to'):
        return a.compare_to(b)

    if hasattr(b,'compare_to'):
        return -b.compare_to(a)

    ra = __rank(a)
    rb = __rank(b)

    if ra != rb:
        return -1 if ra < rb else 1

    if isinstance(a,(list,tuple)):
        for (ea,eb) in zip(a,b):
            c = compare(ea,eb)
            if c != 0:
                return c
        return (len(a)>len(b))-(len(a)<len(b))

    if a == b:
        return 0

    try:
        return -1 if a < b else 1
    except TypeError:
        return -1 if id(a) < id(b) else 1

# key function for sorting values of any types
sort_key = functools.cmp_to_key(compare)

def ordered(values):
    """
    Return the members of a set in sorted order.

    The order of a set of strings changes each time that Python 3 starts.
    Use this where the order matters or where only one member is used.
    Anything but a set already has an order, and is returned as it is.
    """
    if not isinstance(values,(set,frozenset)):
        return values

    try:
        return sorted(values)
    except TypeError:
        return sorted(values,key=sort_key)

class Ordered:
    """
    Provides the comparison operators for classes with a compare_to method.
    Derived classes have to define __hash__ themselves.
    """
    __slots__ = ()

    def __eq__(self,other): return self.compare_to(other)==0
    def __ne__(self,other): return self.compare_to(other)!=0
    def __lt__(self,other): return self.compare_to(other)<0
    def __le__(self,other): return self.compare_to(other)<=0
    def __gt__(self,other): return self.compare_to(other)>0
    def __ge__(self,other): return self.compare_to(other)>=0

def quote(value,safe='/'):
    """
    Quote text for use in a url.  Python 2 also quoted ~, which separates the
    slot from the tag in the name of a setup.
    """
    return urllib.parse.quote(value,safe).replace('~','%7E')

def text(value):
    """
    Convert a value to text, writing floats the way Python 2 did
    """
    if not isinstance(value,float):
        return str(value)

    s = '%.12g' % value

    if s.lstrip('-').isdigit():
        return s+'.0'

    return s
