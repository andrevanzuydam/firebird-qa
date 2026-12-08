#coding:utf-8

"""
ID:          issue-NNNN
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/NNNN
TITLE:       Expression index keys depend on the session's time zone and DECFLOAT rounding
DESCRIPTION:
    An expression index whose expression depends on a session setting stores each key in the
    settings of the attachment that wrote the row. Here one attachment stores a row in UTC and a
    second one stores the same instant at +02:00; an index on CAST(TS AS TIMESTAMP) then holds two
    different keys for it, so a query through the index finds one row where a natural scan finds two.
    The same happens with CAST(V AS INTEGER) when the second attachment rounds DECFLOAT down.
    Test checks that the plan through the index and the natural plan return the same count.
NOTES:
    No parallel workers are involved (ParallelWorkers = 1). Issue 9280 is the same bug inside one
    parallel CREATE INDEX, where the workers use default settings.
    Related: issues 9355 and 9356 (partial indexes on CURRENT_DATE / CURRENT_TIMESTAMP).
    Confirmed bug on 4.0.7.3271, 5.0.4.1812 and 6.0.0.2550-427c899: through the index 1, natural 2.
    If the fix refuses such indexes instead, the expected output has to change with it.
"""

import pytest
from firebird.qa import *

db = db_factory()

act = python_act('db', substitutions = [('[ \t]+', ' ')])

expected_stdout = """
    TZ_INDEX 2
    TZ_NATURAL 2
    DF_INDEX 2
    DF_NATURAL 2
"""

@pytest.mark.version('>=4.0')
def test_1(act: Action):
    conn = f"connect '{act.db.dsn}' user '{act.db.user}' password '{act.db.password}';"
    test_script = f"""
        set list on;
        set time zone 'UTC';
        create table t (id integer, ts timestamp with time zone);
        create index t_local on t computed by (cast(ts as timestamp));
        create table d (id integer, v decfloat(16));
        create index d_int on d computed by (cast(v as integer));
        commit;
        insert into t values (1, timestamp '2026-01-01 12:00:00 UTC');
        insert into d values (1, 2.5);
        commit;

        {conn}
        set time zone '+02:00';
        set decfloat round floor;
        insert into t values (2, timestamp '2026-01-01 12:00:00 UTC');
        insert into d values (2, 2.5);
        commit;

        {conn}
        set time zone 'UTC';
        select count(*) as tz_index from t where cast(ts as timestamp) = timestamp '2026-01-01 12:00:00' plan (t index (t_local));
        select count(*) as tz_natural from t where cast(ts as timestamp) = timestamp '2026-01-01 12:00:00' plan (t natural);
        select count(*) as df_index from d where cast(v as integer) = 3 plan (d index (d_int));
        select count(*) as df_natural from d where cast(v as integer) = 3 plan (d natural);
    """
    act.expected_stdout = expected_stdout
    act.isql(switches = ['-q'], input = test_script, combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
