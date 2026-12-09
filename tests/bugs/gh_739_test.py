#coding:utf-8

"""
ID:          issue-739
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/739
TITLE:       Stack overflow on large arithmeitcs in select
DESCRIPTION:
    A deep enough expression overflows the stack of the thread that compiles or runs it.
    On Windows an SEH frame turns this into an error (#8255, see gh_8255_test.py); on Linux
    and macOS it killed the whole server process, with every attachment on it.
    Test sends statements deeper than a server thread's stack allows and expects each of them
    to fail with 'Stack overflow', then checks that a shallow statement still works:
    * a sum of 200'000 terms ("1+1+...+1"), the statement from the ticket;
    * 50'000 nested CASE expressions;
    * a WHERE clause with 200'000 conditions joined by OR (see also #6763, #7585);
    * a concatenation of 200'000 strings: it compiles, and overflows while it is evaluated.
NOTES:
    On a build without the fix each deep statement crashes the server. firebird-qa's Linux
    image starts the server through /etc/init.d/firebird, which runs it under fbguard, so it
    comes back for the following tests.
    The last check isn't run on Windows: there it depends on #8255's SEH frame around
    statement execution, which this test wasn't checked against.
"""

import platform
from pathlib import Path

import pytest
from firebird.qa import *

db = db_factory()
act = python_act('db', substitutions=[('[ \t]+', ' '), ('After line \\d+.*', '')])

tmp_sql = temp_file('tmp_gh_739.sql')

STACK_OVERFLOW = """
    Statement failed, SQLSTATE = HY001
    Stack overflow. The resource requirements of the runtime stack have exceeded the memory available to it.
"""

def run_deep(act: Action, tmp_sql: Path, statements):
    shallow = 'select ' + '+'.join(['1'] * 1000) + ' as shallow_sum from rdb$database;'
    tmp_sql.write_bytes('\n'.join(['set list on;'] + statements + [shallow]).encode('utf-8'))
    act.isql(switches=['-q'], input_file=tmp_sql, combine_output=True)
    act.expected_stdout = STACK_OVERFLOW * len(statements) + """
        SHALLOW_SUM 1000
    """
    assert act.clean_stdout == act.clean_expected_stdout
    act.reset()

@pytest.mark.version('>=6.0')
def test_1(act: Action, tmp_sql: Path):
    run_deep(act, tmp_sql, [
        'select ' + '+'.join(['1'] * 200_000) + ' from rdb$database;',
        'select ' + 'case when 1 = 1 then ' * 50_000 + '1' + ' else 0 end' * 50_000 + ' from rdb$database;',
        'select count(*) from rdb$database where ' + ' or '.join(['1 = 0'] * 200_000) + ' or 1 = 1;',
    ])

@pytest.mark.skipif(platform.system() == 'Windows', reason='Not checked on Windows, see NOTES.')
@pytest.mark.version('>=6.0')
def test_2(act: Action, tmp_sql: Path):
    run_deep(act, tmp_sql, [
        'select char_length(' + ' || '.join(["'a'"] * 200_000) + ') from rdb$database;',
    ])
