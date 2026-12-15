#coding:utf-8

"""
ID:          issue-NNNN
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/NNNN
TITLE:       Dropping a column erases every CHECK constraint of its table
DESCRIPTION:
    Dropping a column must remove only the CHECK constraints that read it. Test creates a table
    with a CHECK on FOO, a CHECK on ABC and a column-level CHECK on BAR, drops FOO, then expects
    the other two CHECKs to remain and to refuse a bad row each.
NOTES:
    Confirmed problem on 6.0.0.2575-b84db08: every CHECK of the table is erased and both bad rows
    are accepted. Bisected to 9926ab88b4 (system triggers reimplemented in C++).
    Works as expected on 3.0.14, 4.0.7, 5.0.4 and on 6.0 before 9926ab88b4 (2c48a4ed06).
"""

import pytest
from firebird.qa import *

db = db_factory()

test_script = """
    set list on;
    create table t (abc int not null, foo int, bar int check (bar < 10),
        constraint c_foo check (foo > 0),
        constraint c_abc check (abc > 0));
    commit;
    alter table t drop foo;
    commit;
    select count(*) check_count from rdb$relation_constraints
     where rdb$relation_name = 'T' and rdb$constraint_type = 'CHECK';
    select trim(rdb$constraint_name) named_check from rdb$relation_constraints
     where rdb$relation_name = 'T' and rdb$constraint_type = 'CHECK'
       and rdb$constraint_name not starting with 'INTEG_';
    insert into t (abc) values (-1);
    insert into t (abc, bar) values (1, 20);
    select count(*) bad_rows from t;
"""

substitutions = [('[ \t]+', ' '), ('"', ''), ('-At trigger .*', ''), ('on view or table .*', 'on view or table T'), ('INTEG_[0-9]+', 'INTEG_N')]

act = isql_act('db', test_script, substitutions = substitutions)

expected_stdout = """
    CHECK_COUNT 2
    NAMED_CHECK C_ABC
    Statement failed, SQLSTATE = 23000
    Operation violates CHECK constraint C_ABC on view or table T
    Statement failed, SQLSTATE = 23000
    Operation violates CHECK constraint INTEG_N on view or table T
    BAD_ROWS 0
"""

@pytest.mark.version('>=3.0')
def test_1(act: Action):
    act.expected_stdout = expected_stdout
    act.execute(combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
