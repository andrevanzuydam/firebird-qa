#coding:utf-8

"""
ID:          issue-3352
ISSUE:       https://github.com/FirebirdSQL/firebird/issues/3352
JIRA:        CORE-2970
TITLE:       Argument for ACOS must be in the range [-1, 1]
DESCRIPTION:
    Double expressions that are mathematically within [-1, 1] - a great-circle distance from a point to itself,
    say - can overshoot by one unit in the last place, and ACOS / ASIN refused them. Test passes values one ULP
    beyond 1 and -1, which must be treated as the limit, and a value clearly out of range, which must still fail.
NOTES:
    The literals are 1 + 2^-52 and -(1 + 2^-52); exact on every IEEE-754 platform, so the result doesn't depend
    on how a platform rounds a longer expression.
    Confirmed problem on 6.0.0.2550-427c899: each of the first three statements fails.
    Checked with PR #9412 applied to 6.0.0.2550-427c899.
"""

import pytest
from firebird.qa import *

db = db_factory()

test_script = """
    set list on;
    select acos(1e0 + 2.220446049250313e-16) as acos_over_1 from rdb$database;
    select acos(-1e0 - 2.220446049250313e-16) - pi() as acos_under_minus_1_minus_pi from rdb$database;
    select asin(1e0 + 2.220446049250313e-16) - pi() / 2 as asin_over_1_minus_half_pi from rdb$database;
    select acos(1.0001e0) as acos_out_of_range from rdb$database;
"""

act = isql_act('db', test_script, substitutions = [('[ \t]+', ' ')])

expected_stdout = """
    ACOS_OVER_1 0.000000000000000
    ACOS_UNDER_MINUS_1_MINUS_PI 0.000000000000000
    ASIN_OVER_1_MINUS_HALF_PI 0.000000000000000
    Statement failed, SQLSTATE = 42000
    expression evaluation not supported
    -Argument for ACOS must be in the range [-1, 1]
"""

@pytest.mark.version('>=6.0')
def test_1(act: Action):
    act.expected_stdout = expected_stdout
    act.execute(combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout
