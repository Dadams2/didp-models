#!/usr/bin/env python3

import argparse
import csv
import glob
from multiprocessing import Pool
import os
import subprocess
import time
from pathlib import Path

import matplotlib.pyplot as plt
import psutil


def run_instance(
    instance_path,
    didp_path,
    config_path,
    time_limit,
    memory_limit,
    epsilon,
    blind,
    working_dir,
    log_dir,
):
    """Run mdkp_to_didp.py for a single instance and track memory usage."""
    instance_name = Path(instance_path).stem
    log_file_path = os.path.join(log_dir, f"{instance_name}.log")

    cmd = ["python3", "mdkp_to_didp.py", instance_path]

    if didp_path:
        cmd.extend(["--didp-path", didp_path])
    if config_path:
        cmd.extend(["--config-path", config_path])
    if time_limit is not None:
        cmd.extend(["--time-limit", str(time_limit)])
    if memory_limit is not None:
        cmd.extend(["--memory-limit", str(memory_limit)])
    if epsilon is not None:
        cmd.extend(["--epsilon", str(epsilon)])
    if blind:
        cmd.append("--blind")

    # Write header to log file
    with open(log_file_path, 'w') as log_file:
        log_file.write(f"{'=' * 80}\n")
        log_file.write(f"Instance: {instance_name}\n")
        log_file.write(f"Command: {' '.join(cmd)}\n")
        log_file.write(f"{'=' * 80}\n\n")

    start_time = time.perf_counter()
    max_memory = 0
    success = False
    cost = None
    execution_time = None

    try:
        # Start the process
        with open(log_file_path, 'a') as log_file:
            process = subprocess.Popen(
                cmd,
                cwd=working_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,  # Redirect stderr to stdout
                text=True,
                bufsize=1,  # Line buffered
            )

            # Monitor memory usage and capture output in real-time
            stdout_lines = []
            try:
                ps_process = psutil.Process(process.pid)
                while process.poll() is None:
                    try:
                        # Get memory info for the process and its children
                        memory_info = ps_process.memory_info()
                        current_memory = memory_info.rss / (1024 * 1024)  # Convert to MB

                        # Include children processes
                        for child in ps_process.children(recursive=True):
                            try:
                                child_memory = child.memory_info().rss / (1024 * 1024)
                                current_memory += child_memory
                            except (psutil.NoSuchProcess, psutil.AccessDenied):
                                pass

                        max_memory = max(max_memory, current_memory)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass

                    # Read and write any available output to log file
                    if process.stdout:
                        line = process.stdout.readline()
                        if line:
                            log_file.write(line)
                            log_file.flush()  # Ensure it's written immediately
                            stdout_lines.append(line)
                    else:
                        time.sleep(0.1)  # Sample every 100ms
            except psutil.NoSuchProcess:
                pass

            # Get any remaining output
            remaining_output = process.stdout.read() if process.stdout else ""
            if remaining_output:
                log_file.write(remaining_output)
                stdout_lines.append(remaining_output)
            
            process.wait()
            end_time = time.perf_counter()
            execution_time = end_time - start_time

            # Combine all output lines for parsing
            stdout = ''.join(stdout_lines)

        # Check if successful
        if process.returncode == 0:
            success = True
            # Try to extract cost from output
            for line in stdout.split("\n"):
                if line.startswith("cost:"):
                    try:
                        cost = int(line.split(":")[1].strip())
                    except ValueError:
                        pass

    except Exception as e:
        with open(log_file_path, 'a') as log_file:
            log_file.write(f"\nError running instance {instance_name}: {e}\n")
        end_time = time.perf_counter()
        execution_time = end_time - start_time

    print(f"Completed: {instance_name} (Memory: {max_memory:.2f} MB, Time: {execution_time:.2f}s, Success: {success})")

    return {
        "instance": instance_name,
        "success": success,
        "memory_mb": max_memory,
        "time_s": execution_time,
        "cost": cost,
    }


def plot_results(results, output_dir):
    """Create plots for the benchmark results."""
    instances = [r["instance"] for r in results]
    memory_usage = [r["memory_mb"] for r in results]
    execution_times = [r["time_s"] for r in results]
    costs = [r["cost"] for r in results]
    success = [r["success"] for r in results]

    # Create figure with subplots
    fig, axes = plt.subplots(2, 2, figsize=(16, 12))
    fig.suptitle("MDKP Benchmark Results", fontsize=16, fontweight="bold")

    # Sort instances by number for better visualization
    sorted_indices = sorted(range(len(instances)), key=lambda i: instances[i])

    sorted_instances = [instances[i] for i in sorted_indices]
    sorted_memory = [memory_usage[i] for i in sorted_indices]
    sorted_times = [execution_times[i] for i in sorted_indices]
    sorted_costs = [costs[i] for i in sorted_indices]
    sorted_success = [success[i] for i in sorted_indices]

    # Color code by success
    colors = ["green" if s else "red" for s in sorted_success]

    # Plot 1: Memory Usage
    axes[0, 0].bar(range(len(sorted_instances)), sorted_memory, color=colors, alpha=0.7)
    axes[0, 0].set_xlabel("Instance", fontweight="bold")
    axes[0, 0].set_ylabel("Memory Usage (MB)", fontweight="bold")
    axes[0, 0].set_title("Memory Usage by Instance")
    axes[0, 0].set_xticks(range(len(sorted_instances)))
    axes[0, 0].set_xticklabels(sorted_instances, rotation=90, ha="right", fontsize=8)
    axes[0, 0].grid(axis="y", alpha=0.3)

    # Plot 2: Execution Time
    axes[0, 1].bar(range(len(sorted_instances)), sorted_times, color=colors, alpha=0.7)
    axes[0, 1].set_xlabel("Instance", fontweight="bold")
    axes[0, 1].set_ylabel("Execution Time (s)", fontweight="bold")
    axes[0, 1].set_title("Execution Time by Instance")
    axes[0, 1].set_xticks(range(len(sorted_instances)))
    axes[0, 1].set_xticklabels(sorted_instances, rotation=90, ha="right", fontsize=8)
    axes[0, 1].grid(axis="y", alpha=0.3)

    # Plot 3: Cost (Objective Value) - only for instances with valid costs
    cost_instances = []
    cost_values = []
    cost_colors = []
    cost_positions = []
    for i, cost in enumerate(sorted_costs):
        if cost is not None:
            cost_instances.append(sorted_instances[i])
            cost_values.append(cost)
            cost_colors.append(colors[i])
            cost_positions.append(i)
    
    if cost_values:
        axes[1, 0].bar(cost_positions, cost_values, color=cost_colors, alpha=0.7)
        axes[1, 0].set_xlabel("Instance", fontweight="bold")
        axes[1, 0].set_ylabel("Cost (Objective Value)", fontweight="bold")
        axes[1, 0].set_title(f"Solution Cost by Instance ({len(cost_values)}/{len(sorted_instances)} with valid costs)")
        axes[1, 0].set_xticks(cost_positions)
        axes[1, 0].set_xticklabels(cost_instances, rotation=90, ha="right", fontsize=8)
        axes[1, 0].grid(axis="y", alpha=0.3)
    else:
        axes[1, 0].text(0.5, 0.5, "No instances with valid cost values\n(Solver may not have been run)", 
                       ha='center', va='center', transform=axes[1, 0].transAxes, fontsize=12)
        axes[1, 0].set_xlabel("Instance", fontweight="bold")
        axes[1, 0].set_ylabel("Cost (Objective Value)", fontweight="bold")
        axes[1, 0].set_title("Solution Cost by Instance")

    # Plot 4: Memory vs Time scatter
    axes[1, 1].scatter(sorted_memory, sorted_times, c=colors, alpha=0.7, s=100)
    axes[1, 1].set_xlabel("Memory Usage (MB)", fontweight="bold")
    axes[1, 1].set_ylabel("Execution Time (s)", fontweight="bold")
    axes[1, 1].set_title("Memory Usage vs Execution Time")
    axes[1, 1].grid(alpha=0.3)

    # Add legend
    from matplotlib.patches import Patch

    legend_elements = [
        Patch(facecolor="green", alpha=0.7, label="Success"),
        Patch(facecolor="red", alpha=0.7, label="Failed"),
    ]
    axes[1, 1].legend(handles=legend_elements)

    plt.tight_layout()

    # Save plot
    plot_path = os.path.join(output_dir, "benchmark_results.png")
    plt.savefig(plot_path, dpi=300, bbox_inches="tight")
    print(f"\nPlot saved to: {plot_path}")

    # Also create a memory-focused plot
    plt.figure(figsize=(14, 6))
    plt.bar(range(len(sorted_instances)), sorted_memory, color=colors, alpha=0.7)
    plt.xlabel("Instance", fontweight="bold", fontsize=12)
    plt.ylabel("Memory Usage (MB)", fontweight="bold", fontsize=12)
    plt.title("Memory Usage Across MDKP Instances", fontsize=14, fontweight="bold")
    plt.xticks(range(len(sorted_instances)), sorted_instances, rotation=90, ha="right")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()

    memory_plot_path = os.path.join(output_dir, "memory_usage.png")
    plt.savefig(memory_plot_path, dpi=300, bbox_inches="tight")
    print(f"Memory plot saved to: {memory_plot_path}")


def main():
    parser = argparse.ArgumentParser(
        description="Benchmark MDKP instances and plot memory usage"
    )
    parser.add_argument(
        "--instances-dir",
        type=str,
        default="instances",
        help="Directory containing instance files (default: instances)",
    )
    parser.add_argument(
        "--pattern",
        type=str,
        default="*.txt",
        help="File pattern for instances (default: *.txt)",
    )
    parser.add_argument(
        "--didp-path",
        "-d",
        type=str,
        default=None,
        help="Path to DIDPpy solver executable",
    )
    parser.add_argument(
        "--config-path",
        "-c",
        type=str,
        default=None,
        help="Path to solver configuration file",
    )
    parser.add_argument(
        "--time-limit", type=int, default=None, help="Time limit in seconds"
    )
    parser.add_argument(
        "--memory-limit", type=int, default=None, help="Memory limit in MB"
    )
    parser.add_argument(
        "--epsilon", type=float, default=1e-6, help="Epsilon value (default: 1e-6)"
    )
    parser.add_argument(
        "--blind", action="store_true", help="Use blind search (no heuristics)"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=".",
        help="Output directory for results (default: current directory)",
    )
    parser.add_argument(
        "--csv-output",
        type=str,
        default="benchmark_results.csv",
        help="CSV file for results (default: benchmark_results.csv)",
    )
    parser.add_argument(
        "--parallel",
        "-j",
        type=int,
        default=1,
        help="Number of instances to run in parallel (default: 1)",
    )
    parser.add_argument(
        "--log-dir",
        type=str,
        default="logs",
        help="Directory for log files (default: logs)",
    )

    args = parser.parse_args()

    # Get the directory of this script
    script_dir = Path(__file__).parent.absolute()

    # Find all instance files
    instances_path = os.path.join(script_dir, args.instances_dir)
    pattern = os.path.join(instances_path, args.pattern)
    instance_files = sorted(glob.glob(pattern))

    if not instance_files:
        print(f"No instance files found matching: {pattern}")
        return

    print(f"Found {len(instance_files)} instances to process")
    
    # Create log directory
    log_dir = os.path.join(script_dir, args.log_dir)
    os.makedirs(log_dir, exist_ok=True)
    print(f"Logs will be written to: {log_dir}")
    
    if args.parallel > 1:
        print(f"Running with {args.parallel} parallel processes\n")
    else:
        print("Running sequentially\n")

    # Prepare arguments for each instance
    run_args = [
        (
            instance_file,
            args.didp_path,
            args.config_path,
            args.time_limit,
            args.memory_limit,
            args.epsilon,
            args.blind,
            script_dir,
            log_dir,
        )
        for instance_file in instance_files
    ]

    # Run benchmarks
    results = []
    if args.parallel > 1:
        # Use multiprocessing pool
        with Pool(processes=args.parallel) as pool:
            results = pool.starmap(run_instance, run_args)
    else:
        # Run sequentially
        for run_arg in run_args:
            result = run_instance(*run_arg)
            results.append(result)

    # Save results to CSV
    output_dir = os.path.join(script_dir, args.output_dir)
    os.makedirs(output_dir, exist_ok=True)

    csv_path = os.path.join(output_dir, args.csv_output)
    with open(csv_path, "w", newline="") as csvfile:
        fieldnames = ["instance", "success", "memory_mb", "time_s", "cost"]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    print(f"\nResults saved to: {csv_path}")

    # Print summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    successful = sum(1 for r in results if r["success"])
    total_memory = sum(r["memory_mb"] for r in results)
    total_time = sum(r["time_s"] for r in results)
    avg_memory = total_memory / len(results) if results else 0
    max_memory_result = max(results, key=lambda r: r["memory_mb"])

    print(f"Total instances: {len(results)}")
    print(f"Successful: {successful}")
    print(f"Failed: {len(results) - successful}")
    print(f"Average memory usage: {avg_memory:.2f} MB")
    print(
        f"Max memory usage: {max_memory_result['memory_mb']:.2f} MB ({max_memory_result['instance']})"
    )
    print(f"Total execution time: {total_time:.2f} s")
    print("=" * 80)

    # Create plots
    try:
        plot_results(results, output_dir)
    except Exception as e:
        print(f"Error creating plots: {e}")
        print("Results are still saved in CSV format.")


if __name__ == "__main__":
    main()
