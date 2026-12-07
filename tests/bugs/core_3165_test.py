#coding:utf-8

"""
ID:          issue-3540
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/3540
TITLE:       Incorrect record size when using computed fields
DESCRIPTION:
    A table has 35 computed fields of varchar(32000), which together are bigger than the maximal
    record size (64 KB before 6.0, 1 MB since), plus a stored column and a computed field that
    reads it. Such a table can be created, because computed fields aren't stored, but its backup
    couldn't be restored: gbak restored computed fields as plain columns first and made them
    computed only at the end, so the first table format failed with "new record size of ... bytes
    is too big". The restore must finish without errors and the restored table must return
    the row and the computed values.
JIRA:        CORE-3165
NOTES:
    Confirmed bug on 6.0.0.2550-427c899 (also 5.0.4, 4.0.7 and 3.0.14): restore fails with
    "new record size of 1120082 bytes is too big".
    Checked on 6.0.0.2550-427c899 with the fix (gbak stores a placeholder computed BLR in the first
    phase of the restore).
"""

import pytest
from pathlib import Path
from firebird.qa import *

N_COMPUTED = 35

init_script = f"""
    create table test (
        id integer,
        s varchar(10),
        c_val computed by (s || '!'),
        {', '.join(f"c{i} computed by (cast('' as varchar(32000) character set none))" for i in range(1, N_COMPUTED + 1))}
    );
    insert into test (id, s) values (1, 'abc');
    commit;
"""

db = db_factory(init = init_script)

act = python_act('db')

check_script = f"""
    set list on;
    select id, s, c_val, char_length(c{N_COMPUTED}) c_len from test;
    select count(*) computed_fields
    from rdb$relation_fields rf
    join rdb$fields f on f.rdb$field_name = rf.rdb$field_source
    where rf.rdb$relation_name = 'TEST' and f.rdb$computed_blr is not null;
"""

expected_stdout = f"""
    ID                              1
    S                               abc
    C_VAL                           abc!
    C_LEN                           0
    COMPUTED_FIELDS                 {N_COMPUTED + 1}
"""

fbk_file = temp_file('core_3165.fbk')
fdb_file = temp_file('core_3165.fdb')

@pytest.mark.version('>=3.0')
def test_1(act: Action, fbk_file: Path, fdb_file: Path):
    act.gbak(switches = ['-b', act.db.dsn, str(fbk_file)])

    # Restore must not print anything (on the bug it fails with "new record size ... is too big").
    act.reset()
    act.expected_stdout = ''
    act.gbak(switches = ['-rep', str(fbk_file), act.get_dsn(fdb_file)], combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout

    act.reset()
    act.expected_stdout = expected_stdout
    act.isql(switches = ['-q', act.get_dsn(fdb_file)], connect_db = False, input = check_script, combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
