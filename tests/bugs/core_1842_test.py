#coding:utf-8

"""
ID:          issue-2271
ISSUE:       2271
TITLE:       DEFAULT values are unnecessary evaluated
DESCRIPTION:
JIRA:        CORE-1842
FBTEST:      bugs.core_1842
"""

import pytest
from firebird.qa import *

db = db_factory()

# 6.0 refuses a DEFAULT its column can't store when it's defined (#1497), so the table isn't
# created there and the inserts have nothing to go into. Older versions accept it, and the
# default must not be evaluated when a value is given.
test_script = """create table tb_date (
    tb_date_id integer not null primary key,
    f_date date default 0);
commit;
INSERT INTO TB_DATE (
    TB_DATE_ID, F_DATE)
  VALUES (
    1, '09-MAY-1945');
insert into tb_date (
    tb_date_id, f_date)
  values (
    2, null);
commit;
SELECT TB_DATE_ID, F_DATE FROM TB_DATE;
"""

act = isql_act('db', test_script)

expected_stdout_5x = """
  TB_DATE_ID      F_DATE
============ ===========
           1 1945-05-09
           2      <null>

"""

expected_stdout_6x = """
    Statement failed, SQLSTATE = 22018
    unsuccessful metadata update
    -CREATE TABLE "PUBLIC"."TB_DATE" failed
    -conversion error from string "0"
    Statement failed, SQLSTATE = 42S02
    Dynamic SQL Error
    -SQL error code = -204
    -Table unknown
    -"TB_DATE"
    -At line 1, column 13
    Statement failed, SQLSTATE = 42S02
    Dynamic SQL Error
    -SQL error code = -204
    -Table unknown
    -"TB_DATE"
    -At line 1, column 13
    Statement failed, SQLSTATE = 42S02
    Dynamic SQL Error
    -SQL error code = -204
    -Table unknown
    -"TB_DATE"
    -At line 1, column 32
"""

@pytest.mark.version('>=3')
def test_1(act: Action):
    act.expected_stdout = expected_stdout_5x if act.is_version('<6') else expected_stdout_6x
    act.execute(combine_output = True)
    assert act.clean_stdout == act.clean_expected_stdout

