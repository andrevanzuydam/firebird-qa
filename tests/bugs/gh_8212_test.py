#coding:utf-8

"""
ID:          issue-8212
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/8212
TITLE:       Column update permissions works wrong in regard to object names case
DESCRIPTION:
    Procedures P1 and "p1" each get UPDATE on a different column of one table. When the table's ACL was built,
    the entries for the two grantees were merged by a name comparison that ignored case, so one entry absorbed
    the other and P1 was refused at run time (the access check compares names exactly).
    Test runs both procedures as a user with no privileges of its own on the table: both must update their
    column, and each procedure must still be refused the column granted to the other one.
NOTES:
    Confirmed bug on 6.0.0.2550-427c899, 5.0.4.1812 and 3.0.14.33856: 'execute procedure p1' fails with
    "no permission for UPDATE access to TABLE" and N1 is not changed.
    Checked on 6.0.0.2550-427c899 with the fix.
"""

import pytest
from firebird.qa import *

db = db_factory()
tmp_user = user_factory('db', name='tmp$8212', password='123')

# 5.x and 6.x name the object differently; only the kind of failure matters here.
act = isql_act('db', substitutions = [('[ \t]+', ' '), ('no permission for UPDATE access to .*', 'no permission for UPDATE access'),
                                      ('-Effective user is .*', '')])

@pytest.mark.version('>=3.0')
def test_1(act: Action, tmp_user: User):

    test_script = f"""
        set bail on;
        set list on;
        create table t1 (n1 integer, n2 integer);
        insert into t1 values (1, 1);
        set term ^;
        create procedure p1 as begin update t1 set n1 = 0; end^
        create procedure "p1" as begin update t1 set n2 = 0; end^
        create procedure p1_other as begin update t1 set n2 = 2; end^
        create procedure "p1_other" as begin update t1 set n1 = 2; end^
        set term ;^
        grant update (n1) on t1 to procedure p1;
        grant update (n2) on t1 to procedure "p1";
        grant update (n1) on t1 to procedure p1_other;
        grant update (n2) on t1 to procedure "p1_other";
        grant execute on procedure p1 to public;
        grant execute on procedure "p1" to public;
        grant execute on procedure p1_other to public;
        grant execute on procedure "p1_other" to public;
        commit;

        connect '{act.db.dsn}' user '{tmp_user.name}' password '{tmp_user.password}';
        set bail off;
        set echo on;
        execute procedure p1;
        execute procedure "p1";
        commit;
        execute procedure p1_other;
        execute procedure "p1_other";
        set echo off;
        commit;

        connect '{act.db.dsn}' user '{act.db.user}' password '{act.db.password}';
        select n1, n2 from t1;
    """

    act.expected_stdout = """
        execute procedure p1;
        execute procedure "p1";
        commit;
        execute procedure p1_other;
        Statement failed, SQLSTATE = 28000
        no permission for UPDATE access
        execute procedure "p1_other";
        Statement failed, SQLSTATE = 28000
        no permission for UPDATE access
        set echo off;
        N1 0
        N2 0
    """
    act.isql(switches = ['-q'], input = test_script, combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
