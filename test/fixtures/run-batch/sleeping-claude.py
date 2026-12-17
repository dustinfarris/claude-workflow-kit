#!/usr/bin/env python3
"""Stands in for claude in test/run_batch_test.py: a stage that never answers,
as a -p session waiting on a permission prompt would look from outside. When
RUN_BATCH_TEST_PIDFILE is set it writes its pid there, so a test can tell
whether the driver stopped it."""
import os
import time

pidfile = os.environ.get("RUN_BATCH_TEST_PIDFILE")
if pidfile:
    with open(pidfile, "w") as f:
        f.write(str(os.getpid()))
time.sleep(60)
