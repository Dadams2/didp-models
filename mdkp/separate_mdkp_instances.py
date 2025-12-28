#!/usr/bin/env python3
"""
Script to separate multiple MDMKP instances from a single file into individual files.

The input file format is:
- Line 1: number of instances
- For each instance:
  - Line 1: n (number of items) and m (number of dimensions)
  - Line 2: profits for each item
  - Lines 3 to 2+m: weights for each dimension
  - Line 3+m: capacities for each dimension

Usage:
    python3 separate_mdkp_instances.py input_file.txt output_prefix
"""

import sys
import os


def separate_mdkp_instances(input_file, output_prefix):
    """Separate MDMKP instances from a single file into individual files."""
    with open(input_file) as f:
        lines = f.readlines()
    
    # First line contains the number of instances
    num_instances = int(lines[0].strip())
    print(f"Number of instances: {num_instances}")
    
    line_idx = 1
    for instance_num in range(1, num_instances + 1):
        # Read n and m
        first_line = lines[line_idx].strip().split()
        n = int(first_line[0])
        m = int(first_line[1])
        instance_lines = 4 + 3 * m
        basic_instance_lines = 2 + m
        instance_data = lines[line_idx:line_idx + basic_instance_lines]
        output_file = f"{output_prefix}_{instance_num}.txt"
        with open(output_file, 'w') as f:
            f.writelines(instance_data)
        print(f"Instance {instance_num}: n={n}, m={m} -> {output_file}")
        line_idx += instance_lines


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python3 separate_mdkp_instances.py input_file.txt output_prefix")
        print("Example: python3 separate_mdkp_instances.py ../orlib_files/mdmkp_ct1.txt mdmkp_ct1")
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_prefix = sys.argv[2]
    
    if not os.path.exists(input_file):
        print(f"Error: Input file '{input_file}' not found")
        sys.exit(1)
    
    separate_mdkp_instances(input_file, output_prefix)
    print("Done!")
