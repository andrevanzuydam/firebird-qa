#coding:utf-8

"""
ID:          issue-4263
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/4263
JIRA:        CORE-3928
TITLE:       ci_ai_field collate unicode = 'c' is case-insensitive
DESCRIPTION:
    In a UTF8 connection a string literal gets the default collation of UTF8. When that default is
    case-insensitive (UNICODE_CI_AI here), it used to win over the collation of the other operand,
    so <column collate unicode> = 'c' found both 'c' and 'C', while an index on a UNICODE column
    found only 'c' - the same query gave two answers. A literal now takes the collation of the
    string it's compared with, for every comparison, IN, CASE and the pattern-matching operators.
NOTES:
    The database's UTF8 default collation is set to UNICODE_CI_AI first; the connection is UTF8.
    Controls: a UNICODE_CI_AI column and a literal with an explicit COLLATE keep their own collation
    (2 rows), and the counts are the same with and without an index on the UNICODE column.
    Confirmed bug on 3.0.14, 5.0.4 and 6.0.0.2550-427c899: 2 rows without an index, 1 with one.
    Checked on 6.0.0.2550-427c899 with the proposed fix (6b19e43, andrevanzuydam/tina4-phoenix fix/literal-collation).
"""

import pytest
from firebird.qa import *

db = db_factory(charset = 'utf8')

test_script = """
    alter character set utf8 set default collation unicode_ci_ai;
    commit;
    set list on;

    create table tab (
        ci_ai_field varchar(5) character set utf8 collate unicode_ci_ai
       ,u_field varchar(5) character set utf8 collate unicode
    );
    insert into tab values ('c', 'c');
    insert into tab values ('C', 'C');
    commit;

    -- The report: the explicit COLLATE UNICODE must win over the literal's default collation
    select count(*) eq_collate_unicode from tab where ci_ai_field collate unicode = 'c';
    select count(*) eq_collate_unicode_rev from tab where 'c' = ci_ai_field collate unicode;
    select count(*) like_collate_unicode from tab where ci_ai_field collate unicode like 'c';

    -- The same without any COLLATE: a column declared COLLATE UNICODE
    select count(*) eq_unicode from tab where u_field = 'c';
    select count(*) eq_unicode_rev from tab where 'c' = u_field;
    select count(*) neq_unicode from tab where u_field <> 'c';
    select count(*) not_distinct_unicode from tab where u_field is not distinct from 'c';
    select count(*) between_unicode from tab where u_field between 'c' and 'c';
    select count(*) in_unicode from tab where u_field in ('c', 'x');
    select count(*) case_unicode from tab where (case u_field when 'c' then 1 end) = 1;
    select count(*) starting_unicode_rev from tab where 'c' starting with u_field;

    -- Controls: these keep their case-insensitive collation
    select count(*) eq_ci_ai from tab where ci_ai_field = 'c';
    select count(*) eq_literal_collate_ci_ai from tab where u_field = 'c' collate unicode_ci_ai;

    -- With an index on the UNICODE column the answer must not change
    create index tab_u on tab(u_field);
    commit;
    set plan on;
    select count(*) eq_unicode_index from tab where u_field = 'c';
    select count(*) in_unicode_index from tab where u_field in ('c', 'x');
"""

act = isql_act('db', test_script, substitutions = [('[ \t]+', ' ')])

expected_stdout = """
    EQ_COLLATE_UNICODE 1
    EQ_COLLATE_UNICODE_REV 1
    LIKE_COLLATE_UNICODE 1
    EQ_UNICODE 1
    EQ_UNICODE_REV 1
    NEQ_UNICODE 1
    NOT_DISTINCT_UNICODE 1
    BETWEEN_UNICODE 1
    IN_UNICODE 1
    CASE_UNICODE 1
    STARTING_UNICODE_REV 1
    EQ_CI_AI 2
    EQ_LITERAL_COLLATE_CI_AI 2
    PLAN ("PUBLIC"."TAB" INDEX ("PUBLIC"."TAB_U"))
    EQ_UNICODE_INDEX 1
    PLAN ("PUBLIC"."TAB" INDEX ("PUBLIC"."TAB_U"))
    IN_UNICODE_INDEX 1
"""

@pytest.mark.version('>=6.0')
def test_1(act: Action):
    act.expected_stdout = expected_stdout
    act.execute(combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
