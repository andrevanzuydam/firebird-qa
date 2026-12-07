#coding:utf-8

"""
ID:          issue-9416
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/9416
TITLE:       After backup/restore, computed fields lose their rows in RDB$DEPENDENCIES
DESCRIPTION:
    A table has computed fields that use a stored function, a procedure's output column, another
    table's column and a sequence. The test backs the database up, restores it, and checks that
    RDB$DEPENDENCIES has the same rows for the computed fields before and after. It then drops the
    function on the restored database: that must be refused, because a computed field uses it, and
    the table must still be readable.
    gbak stores RDB$COMPUTED_BLR with a later update, after functions and procedures exist; on the
    bug that update didn't collect the dependencies again, so the restored database had none, the
    function could be dropped and reading the table failed with "function ... is not defined".
NOTES:
    Confirmed bug on 6.0.0.2550-427c899: no dependency rows for the computed fields after restore,
    the drop succeeds and the select fails. Came in with the metacache merge (cbc687dbe7).
    Checked on 3.0.14.33856, 4.0.7.3271 and 5.0.4.1812: same rows after restore, drop refused.
"""

import pytest
from pathlib import Path
from firebird.qa import *

init_script = """
    create table t_ref (id int, v int);
    insert into t_ref values (1, 10);
    create sequence g_seq;
    set term ^;
    create function f_twice(x int) returns int as begin return x * 2; end^
    create procedure p_cnt returns (n int) as begin select count(*) from t_ref into n; suspend; end^
    set term ;^
    create table test (
        id int,
        c_fn computed by (f_twice(id)),
        c_proc computed by ((select n from p_cnt)),
        c_sub computed by ((select max(v) from t_ref)),
        c_seq computed by (gen_id(g_seq, 0))
    );
    insert into test (id) values (1);
    commit;
"""

db = db_factory(init = init_script)

act = python_act('db', substitutions = [('[ \t]+', ' '), ('After line \\d+.*', '')])

deps_script = """
    set list on;
    select rf.rdb$field_name as computed_field, d.rdb$depended_on_name as depends_on,
           d.rdb$depended_on_type as on_type, d.rdb$field_name as on_field
    from rdb$relation_fields rf
    join rdb$dependencies d on d.rdb$dependent_name = rf.rdb$field_source and d.rdb$dependent_type = 3
    where rf.rdb$relation_name = 'TEST'
    order by 1, 2, 4;
"""

expected_deps = """
    COMPUTED_FIELD C_FN
    DEPENDS_ON F_TWICE
    ON_TYPE 15
    ON_FIELD <null>
    COMPUTED_FIELD C_FN
    DEPENDS_ON TEST
    ON_TYPE 0
    ON_FIELD ID
    COMPUTED_FIELD C_PROC
    DEPENDS_ON P_CNT
    ON_TYPE 5
    ON_FIELD <null>
    COMPUTED_FIELD C_PROC
    DEPENDS_ON P_CNT
    ON_TYPE 5
    ON_FIELD N
    COMPUTED_FIELD C_SEQ
    DEPENDS_ON G_SEQ
    ON_TYPE 14
    ON_FIELD <null>
    COMPUTED_FIELD C_SUB
    DEPENDS_ON T_REF
    ON_TYPE 0
    ON_FIELD <null>
    COMPUTED_FIELD C_SUB
    DEPENDS_ON T_REF
    ON_TYPE 0
    ON_FIELD V
"""

drop_script = """
    drop function f_twice;
    commit;
    set list on;
    select id, c_fn from test;
"""

expected_drop_5x = """
    Statement failed, SQLSTATE = 38000
    unsuccessful metadata update
    -cannot delete
    -Function F_TWICE
    -there are 1 dependencies
    ID 1
    C_FN 2
"""

expected_drop_6x = """
    Statement failed, SQLSTATE = 38000
    unsuccessful metadata update
    -cannot delete
    -Function "PUBLIC"."F_TWICE"
    -there are 1 dependencies
    ID 1
    C_FN 2
"""

fbk_file = temp_file('gh_NNNN.fbk')
fdb_file = temp_file('gh_NNNN.fdb')

@pytest.mark.version('>=3.0')
def test_1(act: Action, fbk_file: Path, fdb_file: Path):
    # The source database must have the rows, or the comparison below proves nothing.
    act.expected_stdout = expected_deps
    act.isql(switches = ['-q'], input = deps_script, combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout

    act.reset()
    act.gbak(switches = ['-b', act.db.dsn, str(fbk_file)])
    act.reset()
    act.expected_stdout = ''
    act.gbak(switches = ['-rep', str(fbk_file), act.get_dsn(fdb_file)], combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout

    # The restored database must have the same rows (on the bug it had none).
    act.reset()
    act.expected_stdout = expected_deps
    act.isql(switches = ['-q', act.get_dsn(fdb_file)], connect_db = False, input = deps_script, combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout

    # So the function a computed field uses can't be dropped there (on the bug the drop succeeded
    # and the select failed with 'function "PUBLIC"."F_TWICE" is not defined').
    act.reset()
    act.expected_stdout = expected_drop_5x if act.is_version('<6') else expected_drop_6x
    act.isql(switches = ['-q', act.get_dsn(fdb_file)], connect_db = False, input = drop_script, combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
