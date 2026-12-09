#coding:utf-8

"""
ID:          issue-567
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/567
TITLE:       Precision and scale are not checked in domain definition
DESCRIPTION:
    Comparing two exact numerics of different scales rescaled both to the smaller scale in 64 bits,
    so a large value with few decimal places overflowed: the reporter's domain CHECK rejected every
    insert, even 1.00, with "numeric value is out of range". Runs the reporter's script, the same
    comparison in a table CHECK, between columns through a nested loop and against a string, the
    edges of the 64-bit range once rescaled, and the reporter's domain as NUMERIC(38,5).
    Subtracting and storing a value that doesn't fit must still raise.
JIRA:        CORE-236
NOTES:
    Equality joins compared through a hash table cast both keys to one common type first, so they
    are not checked here: that's a separate change.
    Confirmed bug on 6.0.0.2561-cfe5b4e429: every checked statement failed with
    "numeric value is out of range", as do the last two.
    Checked on 6.0.0.2561 with the fix.
"""

import pytest
from firebird.qa import *

db = db_factory()

test_script = """
    set list on;
    create domain invalid_domain as numeric(16,5) default 0
        check (value between -99999999999999.99 and +99999999999999.99);
    create table test_table (test_col invalid_domain);
    commit;

    -- the reporter's statement
    insert into test_table values (1.00) returning test_col as inserted;

    create table chk (n numeric(16,5) check (n < 99999999999999.99));
    create table a (n numeric(18,5));
    create table b (m numeric(18,2));
    create table e (b bigint, n numeric(18,1));
    commit;
    insert into chk values (2) returning n as inserted_chk;
    insert into a values (1);
    insert into a values (1.5);
    insert into b values (99999999999999.99);
    insert into b values (1);
    insert into b values (1.50);
    -- the edges of the 64-bit range once rescaled
    insert into e values (922337203685477580, 922337203685477580.0);
    insert into e values (922337203685477581, 922337203685477580.7);
    insert into e values (-922337203685477580, -922337203685477580.8);
    insert into e values (-922337203685477581, -922337203685477580.8);
    commit;

    select count(*) as cnt_less from a join b on a.n < b.m;
    select count(*) as edge_equal from e where b = n;
    select count(*) as edge_greater from e where b > n;
    select count(*) as edge_less from e where b < n;
    select iif(cast(1 as numeric(18,5)) < '99999999999999.99', 1, 0) as cmp_string from rdb$database;
    select iif(cast(-1 as numeric(18,5)) > -99999999999999.99, 1, 0) as cmp_negative from rdb$database;

    -- the same with INT128
    create domain d38 as numeric(38,5)
        check (value between -99999999999999999999999999999999999.99 and 99999999999999999999999999999999999.99);
    create table t38 (c d38);
    commit;
    insert into t38 values (1.00) returning c as inserted_38;
    select iif(cast(9223372036854775807 as bigint) > cast(0.5 as numeric(18,18)) * cast(0.5 as numeric(18,18)), 1, 0)
        as cmp_product from rdb$database;

    -- here the result doesn't fit, so these must still raise
    select cast(99999999999999.99 as numeric(18,2)) - cast(1 as numeric(18,5)) as diff from rdb$database;
    insert into test_table values (99999999999999.99);
"""

act = isql_act('db', test_script, substitutions = [('[ \t]+', ' ')])

expected_stdout = """
    INSERTED 1.00000
    INSERTED_CHK 2.00000
    CNT_LESS 3
    EDGE_EQUAL 1
    EDGE_GREATER 2
    EDGE_LESS 1
    CMP_STRING 1
    CMP_NEGATIVE 1
    INSERTED_38 1.00000
    CMP_PRODUCT 1
    Statement failed, SQLSTATE = 22003
    arithmetic exception, numeric overflow, or string truncation
    -numeric value is out of range
    Statement failed, SQLSTATE = 22003
    arithmetic exception, numeric overflow, or string truncation
    -numeric value is out of range
"""

@pytest.mark.version('>=6.0')
def test_1(act: Action):
    act.expected_stdout = expected_stdout
    act.execute(combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
