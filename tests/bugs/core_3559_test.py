#coding:utf-8

"""
ID:          issue-1361
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/1361
JIRA:        CORE-3559
TITLE:       Firebird returns truncation error for valid LIKE / SIMILAR TO patterns that are longer than the field length
DESCRIPTION:
    A pattern for LIKE, SIMILAR TO, STARTING WITH and CONTAINING may be longer than the column it's
    compared with - '%abc%xxxxxxxxxxx' against a VARCHAR(10), or a SIMILAR TO expression. Passed as a
    parameter, such a pattern got the column's length and failed with "string right truncation".
    Test runs the reporter's case: EXECUTE STATEMENT with the pattern as a parameter, on a single-byte
    character set (with UTF8 the parameter is described as 40 bytes and a 16-character pattern fits).
    Every statement must return the same count as the pattern written as a literal (which works) - one long
    pattern matches a row, so a fix that silently returned 0 couldn't pass.
NOTES:
    Confirmed problem on 3.0.14.33856, 4.0.7.3271, 5.0.4.1812 and 6.0.0.2550-427c899: each statement fails with
    "string right truncation / -expected length 10, actual <n>".
"""

import pytest
from firebird.qa import *

db = db_factory(charset = 'WIN1252')

test_script = """
    set list on;
    create table test (field1 varchar(10));
    insert into test values ('abcdefghij');
    insert into test values ('a_c_e_g_ij');
    commit;

    set term ^;
    execute block returns (
        like_long int,
        like_long_match int,
        like_escape int,
        similar_long int,
        starting_long int,
        containing_long int
    ) as
    begin
        execute statement ('select count(*) from test where field1 like ?') ('%abc%xxxxxxxxxxx') into like_long;
        execute statement ('select count(*) from test where field1 like ?') ('%a%b%c%d%e%f%g%h%') into like_long_match;
        execute statement ('select count(*) from test where field1 like ? escape ''#''') ('a#_c#_e#_g#_ij') into like_escape;
        execute statement ('select count(*) from test where field1 similar to ?') ('%(abc|defghijklmnop)%') into similar_long;
        execute statement ('select count(*) from test where field1 starting with ?') ('abcdefghijklmnop') into starting_long;
        execute statement ('select count(*) from test where field1 containing ?') ('cdefghijklmnop') into containing_long;
        suspend;
    end
    ^
    set term ;^
"""

act = isql_act('db', test_script, substitutions = [('[ \t]+', ' ')])

expected_stdout = """
    LIKE_LONG 0
    LIKE_LONG_MATCH 1
    LIKE_ESCAPE 1
    SIMILAR_LONG 1
    STARTING_LONG 0
    CONTAINING_LONG 0
"""

@pytest.mark.version('>=3.0')
def test_1(act: Action):
    act.expected_stdout = expected_stdout
    act.execute(combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
