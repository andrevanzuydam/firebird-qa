#coding:utf-8

"""
ID:          issue-9420
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/9420
TITLE:       Expression index keys depend on the session's time zone and DECFLOAT rounding
DESCRIPTION:
    An index key is computed in the session that stores the row and looked up in the session that
    reads it, so an expression or condition that depends on the session (its time zone, its DECFLOAT
    rounding, the current date) stores different keys for the same value and a query through the
    index misses rows. CREATE INDEX now refuses such an expression or condition.
    Test checks four refused shapes - a cast from a type with a time zone, the same cast behind a
    COMPUTED BY column, a DECFLOAT cast that rounds, and CURRENT_DATE in a partial index (issue 9355) -
    and two that stay allowed.
NOTES:
    Before the fix, a second attachment at +02:00 (or rounding DECFLOAT down) made the index return
    1 row where a natural scan returned 2; confirmed on 4.0.7.3271, 5.0.4.1812 and 6.0.0.2550-427c899.
    Checked on 6.0.0.2550: 427c899 with the fix (fix/session-dependent-index-keys 36bcad47) applied.
"""

import pytest
from firebird.qa import *

db = db_factory()

test_script = """
    set list on;
    create table t (id integer, ts timestamp with time zone, v decfloat(16), due date,
        ts_local computed by (cast(ts as timestamp)));
    commit;

    create index t_local on t computed by (cast(ts as timestamp));
    create index t_comp on t computed by (ts_local);
    create index d_int on t computed by (cast(v as integer));
    create index t_due on t (due) where due <= current_date;

    create index t_hour on t computed by (extract(hour from ts));
    create index d_trunc on t computed by (trunc(v));
    commit;

    select trim(rdb$index_name) as created from rdb$indices where rdb$relation_name = 'T' order by 1;
"""

act = isql_act('db', test_script, substitutions = [('[ \t]+', ' ')])

expected_stdout = """
    Statement failed, SQLSTATE = 42000
    unsuccessful metadata update
    -CREATE INDEX "PUBLIC"."T_LOCAL" failed
    -Expression or condition of index "PUBLIC"."T_LOCAL" depends on the session (SET TIME ZONE)
    Statement failed, SQLSTATE = 42000
    unsuccessful metadata update
    -CREATE INDEX "PUBLIC"."T_COMP" failed
    -Expression or condition of index "PUBLIC"."T_COMP" depends on the session (SET TIME ZONE)
    Statement failed, SQLSTATE = 42000
    unsuccessful metadata update
    -CREATE INDEX "PUBLIC"."D_INT" failed
    -Expression or condition of index "PUBLIC"."D_INT" depends on the session (SET DECFLOAT ROUND)
    Statement failed, SQLSTATE = 42000
    unsuccessful metadata update
    -CREATE INDEX "PUBLIC"."T_DUE" failed
    -Expression or condition of index "PUBLIC"."T_DUE" depends on the session (CURRENT_DATE)
    CREATED D_TRUNC
    CREATED T_HOUR
"""

@pytest.mark.version('>=6.0')
def test_1(act: Action):
    act.expected_stdout = expected_stdout
    act.execute(combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
