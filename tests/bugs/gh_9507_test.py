#coding:utf-8

"""
ID:          issue-9507
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/9507
TITLE:       SET STATISTICS ignores the rows of a temporary table with ON COMMIT PRESERVE ROWS
DESCRIPTION:
    A GTT with ON COMMIT PRESERVE ROWS gets 10,000 rows with a unique column B, then
    SET STATISTICS INDEX on its index is committed. The index must get the selectivity of those
    rows, 1/10000, as the same index on a permanent table does. A GTT with ON COMMIT DELETE ROWS
    and a PRESERVE ROWS GTT without rows in this attachment keep -1, as before.
NOTES:
    Confirmed on 6.0.0.2626-1e3faa8d16: the PRESERVE ROWS index keeps -1 and the optimizer uses both
    indices of the table. Since the metadata cache merge cbc687dbe7, where SET STATISTICS got its own
    deferred work, which runs on the database page space and so finds only the empty base instance
    of the GTT. 5.0.4 gives 1/10000.
"""

import pytest
from firebird.qa import *

db = db_factory()

act = isql_act('db', substitutions = [('[ \t]+', ' ')])

expected_stdout = """
    IDX DB
    STAT -1.00000000
    IDX EB
    STAT -1.00000000
    IDX IB
    STAT 0.00010000
    IDX PB
    STAT 0.00010000
"""

@pytest.mark.version('>=5.0')
def test_1(act: Action):
    test_sql = """
        set list on;
        create global temporary table t (a integer, b integer) on commit preserve rows;
        create index ia on t (a);
        create index ib on t (b);
        create global temporary table d (b integer) on commit delete rows;
        create index db on d (b);
        create global temporary table e (b integer) on commit preserve rows;
        create index eb on e (b);
        create table p (a integer, b integer);
        create index pa on p (a);
        create index pb on p (b);
        commit;

        set term ^;
        execute block as
            declare i integer = 0;
        begin
            while (i < 10000) do
            begin
                insert into t (a, b) values (mod(:i, 2), :i);
                insert into p (a, b) values (mod(:i, 2), :i);
                i = i + 1;
            end
        end^
        set term ;^
        commit;

        insert into d (b) values (1);
        set statistics index db;
        set statistics index ib;
        set statistics index eb;
        set statistics index pb;
        commit;

        select trim(rdb$index_name) as idx, cast(rdb$statistics as numeric(18, 8)) as stat
        from rdb$indices where rdb$index_name in ('IB', 'DB', 'EB', 'PB') order by 1;
    """
    act.expected_stdout = expected_stdout
    act.isql(switches = ['-q'], input = test_sql, combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
