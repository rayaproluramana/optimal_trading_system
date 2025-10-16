#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations
import sys, re, json

blob = sys.stdin.read()
# Find the first complete JSON object (handle multiple objects)
lines = blob.strip().split('\n')
json_lines = []
in_json = False
brace_count = 0

for line in lines:
    if line.strip().startswith('{'):
        in_json = True
        brace_count = 0
    
    if in_json:
        json_lines.append(line)
        brace_count += line.count('{') - line.count('}')
        if brace_count == 0 and line.strip().endswith('}'):
            break

if not json_lines:
    sys.stderr.write("No JSON object found on stdin.\n")
    sys.exit(1)

json_str = '\n'.join(json_lines)
obj = json.loads(json_str)
sys.stdout.write(json.dumps(obj))
