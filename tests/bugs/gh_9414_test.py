#coding:utf-8

"""
ID:          issue-9414
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/9414
TITLE:       Foreign key type check is skipped when the master table was created in the same transaction
DESCRIPTION:
    A foreign key must have the same type as the key it references: INTEGER referencing VARCHAR(10) is refused
    with "partner index segment no 1 has incompatible data type". Test creates the master table and the detail
    table in one transaction (autoddl off) and expects that error, then checks no foreign key was created.
    A second case commits the master table first, which was always checked. Each failed commit is rolled back,
    so the cases don't share a transaction.
NOTES:
    Confirmed problem on 6.0.0.2550-427c899: the first case is accepted. Bisected to e19bbc7846.
    Refused (as expected) on 3.0.14, 4.0.7, 5.0.4 and on 6.0 before e19bbc7846 (b2833be6f4).
"""

import pytest
from firebird.qa import *

db = db_factory()

test_script = """
    set list on;
    set autoddl off;

    -- 1. master and detail in one transaction
    create table m1 (id varchar(10) primary key);
    create table d1 (id integer references m1(id));
    commit;
    rollback;
    select count(*) as d1_fk_count from rdb$relation_constraints where rdb$relation_name = 'D1' and rdb$constraint_type = 'FOREIGN KEY';
    commit;

    -- 2. master committed first (always checked)
    create table m2 (id varchar(10) primary key);
    commit;
    create table d2 (id integer references m2(id));
    commit;
    rollback;
    select count(*) as d2_fk_count from rdb$relation_constraints where rdb$relation_name = 'D2' and rdb$constraint_type = 'FOREIGN KEY';
"""

act = isql_act('db', test_script, substitutions = [('[ \t]+', ' ')])

expected_stdout_5x = """
    Statement failed, SQLSTATE = 42000
    unsuccessful metadata update
    -partner index segment no 1 has incompatible data type
    D1_FK_COUNT 0
    Statement failed, SQLSTATE = 42000
    unsuccessful metadata update
    -partner index segment no 1 has incompatible data type
    D2_FK_COUNT 0
"""

expected_stdout_6x = """
    Statement failed, SQLSTATE = 42000
    unsuccessful metadata update
    -CREATE TABLE "PUBLIC"."D1" failed
    -partner index segment no 1 has incompatible data type
    D1_FK_COUNT 0
    Statement failed, SQLSTATE = 42000
    unsuccessful metadata update
    -CREATE TABLE "PUBLIC"."D2" failed
    -partner index segment no 1 has incompatible data type
    D2_FK_COUNT 0
"""

@pytest.mark.version('>=3.0')
def test_1(act: Action):
    act.expected_stdout = expected_stdout_5x if act.is_version('<6') else expected_stdout_6x
    act.execute(combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
