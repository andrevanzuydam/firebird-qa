#coding:utf-8

"""
ID:          issue-9505
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/9505
TITLE:       No hash join for a derived table with a window function that has PARTITION BY
DESCRIPTION:
    Two derived tables with ROW_NUMBER() OVER (PARTITION BY K ORDER BY ID), joined on ID, must be
    joined with HASH, as the same query without PARTITION BY is. A LATERAL derived table whose only
    reference to the outer row is in PARTITION BY must still be evaluated for each outer row.
NOTES:
    Confirmed on 6.0.0.2660-e93472a054: PLAN JOIN, and the window is computed again for every outer
    row. Since 11d79a7459 (fix for #9333), which also checks the window's remapped partition list
    (on the window's own stream) in WindowSourceNode::computable(); its parent and 5.0.4 give HASH.
"""

import pytest
from firebird.qa import *

db = db_factory()

act = isql_act('db', substitutions = [('[ \t]+', ' ')])

expected_stdout = """
    PLAN HASH (SORT ("A" "PUBLIC"."T" NATURAL), SORT ("B" "PUBLIC"."T" NATURAL))
    C1 1000
    PLAN HASH (SORT ("A" "PUBLIC"."T" NATURAL), SORT ("B" "PUBLIC"."T" NATURAL))
    C2 1000
    C3 100000
    S3 60050000
"""

@pytest.mark.version('>=6.0')
def test_1(act: Action):
    test_sql = """
        set list on;
        create table t (id integer, k integer);
        commit;
        set term ^;
        execute block as
            declare i integer = 1;
        begin
            while (i <= 1000) do
            begin
                insert into t values (:i, mod(:i, 10));
                i = i + 1;
            end
        end^
        set term ;^
        commit;

        set plan on;
        select count(*) as c1
        from (select id, row_number() over (partition by k order by id) r from t) a
        join (select id, row_number() over (partition by k order by id) r from t) b on b.id = a.id;

        select count(*) as c2
        from (select id, row_number() over (order by id) r from t) a
        join (select id, row_number() over (order by id) r from t) b on b.id = a.id;
        set plan off;

        select count(*) as c3, sum(x.r) as s3
        from t o
        cross join lateral (
            select count(*) over (partition by i.k + o.k) + o.id as r from t i where i.k = o.k
        ) x;
    """
    act.expected_stdout = expected_stdout
    act.isql(switches = ['-q'], input = test_sql, combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
