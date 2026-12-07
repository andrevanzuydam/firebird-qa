#coding:utf-8

"""
ID:          issue-9280
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/9280
TITLE:       Parallel index creation with non-default session settings causes wrong SELECT, UPDATE and DELETE results
DESCRIPTION:
    The extra workers of a parallel index build use attachments from a pool, each with its own session settings.
    They built their share of the keys of an expression or partial index in that session's time zone and DECFLOAT
    rounding instead of the creator's, so a lookup through the index missed rows.
    Test sets a non-default time zone and DECFLOAT rounding, then creates two expression indices and a partial
    index. Each row must be found through the index as through a natural scan. A second connection on default
    settings then creates one more index, to check that the workers gave the pooled attachments their own settings
    back.
NOTES:
    Table must occupy more than one pointer page, and ParallelWorkers (firebird.conf) must be 2 or greater.
    Confirmed bug on 6.0.0.2548-36fcb9c: each index finds 11424 rows of 30000 with ParallelWorkers = 4.
    Checked on 6.0.0.2548 with the fix.
"""

import pytest
from firebird.qa import *

INIT_ROWS_COUNT = 30000

db = db_factory(page_size = 4096)

test_script = f"""
    set bail on;
    set list on;
    create exception exc_parallel_workers_required q'[Config parameter ParallelWorkers = @1 must be set to 2 or greater.]';
    create exception exc_not_enough_data_for_test q'[At least 2 PP must be allocated for data of 'T' table. Currently only @1 PP are used.]';
    create table t (id int, z timestamp with time zone, d decfloat(16), pad varchar(1000) character set octets);
    commit;

    set term ^;
    execute block as
        declare n int;
    begin
        select rdb$config_value from rdb$config where rdb$config_name = 'ParallelWorkers' into n;
        if (n < 2) then
            exception exc_parallel_workers_required using (n);

        n = 0;
        while (n < {INIT_ROWS_COUNT}) do
        begin
            insert into t values (:n, timestamp '2024-01-01 00:00:00 +00:00', 2.5,
                cast(rpad(hex_encode(gen_uuid()), 1000, hex_encode(gen_uuid())) as varchar(1000) character set octets));
            n = n + 1;
        end

        select count(*) from rdb$pages p join rdb$relations r on r.rdb$relation_id = p.rdb$relation_id
        where r.rdb$relation_name = 'T' and p.rdb$page_type = 4
        into n;
        if (n < 2) then
            exception exc_not_enough_data_for_test using (n);
    end
    ^
    set term ;^
    commit;

    set time zone '+12:00';
    set decfloat round down;
    create index iz on t computed by (cast(z as timestamp));
    create index idf on t computed by (cast(d as integer));
    create index ip on t (id) where cast(d as integer) = 2;
    commit;

    select count(*) as tz_natural from t where cast(z as timestamp) = timestamp '2024-01-01 12:00:00' plan (t natural);
    select count(*) as tz_indexed from t where cast(z as timestamp) = timestamp '2024-01-01 12:00:00' plan (t index (iz));
    select count(*) as round_natural from t where cast(d as integer) = 2 plan (t natural);
    select count(*) as round_indexed from t where cast(d as integer) = 2 plan (t index (idf));
    select count(*) as partial_natural from t where cast(d as integer) = 2 and id >= 0 plan (t natural);
    select count(*) as partial_indexed from t where cast(d as integer) = 2 and id >= 0 plan (t index (ip));
    commit;

    connect '$(DSN)' user sysdba password 'masterkey';
    create index iz2 on t computed by (cast(z as timestamp) + 0);
    commit;
    select count(*) as default_natural from t
    where cast(z as timestamp) + 0 = cast(timestamp '2024-01-01 00:00:00 +00:00' as timestamp) plan (t natural);
    select count(*) as default_indexed from t
    where cast(z as timestamp) + 0 = cast(timestamp '2024-01-01 00:00:00 +00:00' as timestamp) plan (t index (iz2));
"""

act = isql_act('db', test_script, substitutions = [('[ \t]+', ' ')])

expected_stdout = f"""
    TZ_NATURAL {INIT_ROWS_COUNT}
    TZ_INDEXED {INIT_ROWS_COUNT}
    ROUND_NATURAL {INIT_ROWS_COUNT}
    ROUND_INDEXED {INIT_ROWS_COUNT}
    PARTIAL_NATURAL {INIT_ROWS_COUNT}
    PARTIAL_INDEXED {INIT_ROWS_COUNT}
    DEFAULT_NATURAL {INIT_ROWS_COUNT}
    DEFAULT_INDEXED {INIT_ROWS_COUNT}
"""

@pytest.mark.version('>=6.0')
def test_1(act: Action):
    act.expected_stdout = expected_stdout
    act.execute(combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
