#coding:utf-8

"""
ID:          issue-1833
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/1833
TITLE:       Problem With Update trigger
DESCRIPTION:
    CREATE TRIGGER of an AFTER trigger that assigns NEW.F01 fails ("attempted update of read-only column")
    and is rolled back. After that, every INSERT and UPDATE of the table in the same attachment was refused
    with the same error, as if the failed trigger were still there.
JIRA:        CORE-1415
NOTES:
    Confirmed on 3.0.14, 4.0.7 and 5.0.4: INSERT and UPDATE fail after the rollback.
    Fixed in 6.0 by the shared metadata cache, commit cbc687dbe7 (merge of branch 'metacache'):
    6.0.0.1450 at its parent 5a65d481da still fails, at cbc687dbe7 the INSERT and UPDATE work.
"""

import pytest
from firebird.qa import *

db = db_factory()

test_script = """
    set list on;
    create table test(id int constraint test_pk primary key, f01 int);
    commit;
    set term ^;
    create trigger trg_test for test after insert or update as
    begin
        new.f01 = 7;
    end
    ^
    set term ;^
    rollback;
    select count(*) as triggers from rdb$triggers where rdb$trigger_name = upper('trg_test');
    insert into test values (1, 1);
    update test set f01 = 2;
    select id, f01 from test;
"""

act = isql_act('db', test_script, substitutions = [('[ \t]+', ' '), ('(-)?At line .*', '')])

expected_stdout = """
    Statement failed, SQLSTATE = 42000
    attempted update of read-only column "PUBLIC"."TEST"."F01"
    TRIGGERS 0
    ID 1
    F01 2
"""

@pytest.mark.version('>=6.0')
def test_1(act: Action):
    act.expected_stdout = expected_stdout
    act.execute(combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
